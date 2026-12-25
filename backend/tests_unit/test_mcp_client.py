import os
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import models  # noqa: E402
from core.deps import get_current_user, get_db, get_validated_client_id  # noqa: E402
from database import auto_migrate  # noqa: E402
from main import app  # noqa: E402
from scripts.database.add_mcp_client_tables import run_migration  # noqa: E402
from services.mcp_client_service import (  # noqa: E402
    McpExecutionError,
    coerce_mcp_arguments,
    execute_mapping_mcp_actions,
    is_account_already_exists_error,
    mask_sensitive_data,
    mcp_call_tool,
    mcp_list_tools,
    resolve_mcp_fallback_template,
    validate_mcp_url,
)


def _make_memory_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    models.Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(autocommit=False, autoflush=False, bind=engine)


def test_validate_mcp_url_bloqueia_ssrf_e_aceita_https_publico(monkeypatch):
    monkeypatch.setenv("MCP_ALLOW_PRIVATE_URLS", "false")
    with pytest.raises(ValueError):
        validate_mcp_url("http://169.254.169.254/latest/meta-data")
    with pytest.raises(ValueError):
        validate_mcp_url("http://127.0.0.1:8000/mcp")
    with pytest.raises(ValueError):
        validate_mcp_url("http://10.0.0.5/mcp")
    with pytest.raises(ValueError):
        validate_mcp_url("file:///etc/passwd")

    with patch("services.mcp_client_service.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("104.21.10.10", 443))]):
        assert validate_mcp_url("https://bussola.aryaraj.shop/mcp") == "https://bussola.aryaraj.shop/mcp"


def test_mask_sensitive_data_oculta_senhas_e_tokens():
    raw = {
        "email": "aluna@teste.com",
        "password": "MinhaSenhaForte123!",
        "api_key": "zv_live_abc",
        "nested": {"token": "tok123", "nome": "Marília"},
    }
    masked = mask_sensitive_data(raw)
    assert masked["email"] == "aluna@teste.com"
    assert masked["password"] == "******"
    assert masked["api_key"] == "******"
    assert masked["nested"]["token"] == "******"
    assert masked["nested"]["nome"] == "Marília"


@pytest.mark.asyncio
async def test_mcp_list_tools_suporta_json_e_sse(monkeypatch):
    monkeypatch.setenv("MCP_ALLOW_PRIVATE_URLS", "true")
    srv = models.McpServer(
        id=1,
        client_id=1,
        name="Área de Membros",
        url="https://aulas.exemplo.com/mcp",
        auth_type="api_key",
        auth_header="X-API-Key",
        timeout_seconds=10,
    )

    init_resp = MagicMock(status_code=200, content=b'{"jsonrpc":"2.0","id":1,"result":{}}', headers={"content-type": "application/json", "mcp-session-id": "sess-1"})
    init_resp.json.return_value = {"jsonrpc": "2.0", "id": 1, "result": {}}

    sse_payload = b'event: message\ndata: {"jsonrpc":"2.0","id":2,"result":{"tools":[{"name":"criar_conta","description":"Cria conta","inputSchema":{"type":"object","properties":{"email":{"type":"string"}}}}]}}\n\n'
    list_resp = MagicMock(status_code=200, content=sse_payload, headers={"content-type": "text/event-stream"})

    mock_http = AsyncMock()
    mock_http.__aenter__.return_value.post = AsyncMock(side_effect=[init_resp, list_resp])

    with patch("services.mcp_client_service.httpx.AsyncClient", return_value=mock_http):
        tools = await mcp_list_tools(srv)

    assert len(tools) == 1
    assert tools[0]["name"] == "criar_conta"
    assert "email" in tools[0]["inputSchema"]["properties"]


@pytest.mark.asyncio
async def test_mcp_call_tool_structured_json_e_erro(monkeypatch):
    monkeypatch.setenv("MCP_ALLOW_PRIVATE_URLS", "true")
    srv = models.McpServer(id=1, client_id=1, name="Bússola", url="https://bussola.exemplo.com/mcp", auth_type="none", timeout_seconds=10)

    init_resp = MagicMock(status_code=200, content=b"{}", headers={"content-type": "application/json"})
    init_resp.json.return_value = {"jsonrpc": "2.0", "id": 1, "result": {}}

    ok_resp = MagicMock(status_code=200, content=b"{}", headers={"content-type": "application/json"})
    ok_resp.json.return_value = {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {"content": [{"type": "text", "text": '{"email":"a@b.com","password":"S3nha","login_url":"https://app.com"}'}]},
    }

    err_resp = MagicMock(status_code=200, content=b"{}", headers={"content-type": "application/json"})
    err_resp.json.return_value = {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {"isError": True, "content": [{"type": "text", "text": "Email já cadastrado"}]},
    }

    mock_http_ok = AsyncMock()
    mock_http_ok.__aenter__.return_value.post = AsyncMock(side_effect=[init_resp, ok_resp])
    with patch("services.mcp_client_service.httpx.AsyncClient", return_value=mock_http_ok):
        res = await mcp_call_tool(srv, "criar_conta", {"email": "a@b.com"})
    assert res["password"] == "S3nha"
    assert res["login_url"] == "https://app.com"

    mock_http_err = AsyncMock()
    mock_http_err.__aenter__.return_value.post = AsyncMock(side_effect=[init_resp, err_resp])
    with patch("services.mcp_client_service.httpx.AsyncClient", return_value=mock_http_err):
        with pytest.raises(McpExecutionError, match="Email já cadastrado"):
            await mcp_call_tool(srv, "criar_conta", {"email": "a@b.com"})


@pytest.mark.asyncio
async def test_execute_mapping_mcp_actions_encadeia_e_bloqueia_em_falha():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client = models.Client(name="Cliente Teste")
    db.add(client)
    db.commit()
    db.refresh(client)

    srv1 = models.McpServer(client_id=client.id, name="Comunidade", url="https://aulas.exemplo.com/mcp", auth_type="none", is_active=True)
    srv2 = models.McpServer(client_id=client.id, name="Bússola", url="https://bussola.exemplo.com/mcp", auth_type="none", is_active=True)
    db.add_all([srv1, srv2])
    db.commit()

    mapping = SimpleNamespace(
        mcp_actions=[
            {"enabled": True, "server_id": srv1.id, "tool_name": "criar_conta", "output_prefix": "comunidade", "arguments": {"email": "{{email}}"}},
            {"enabled": True, "server_id": srv2.id, "tool_name": "criar_conta", "output_prefix": "bussola", "arguments": {"email": "{{email}}"}},
        ]
    )
    variables = {"email": "aluna@teste.com", "name": "Marília"}

    with patch(
        "services.mcp_client_service.mcp_call_tool",
        AsyncMock(
            side_effect=[
                {"email": "aluna@teste.com", "password": "P1", "login_url": "https://comunidade.com"},
                {"email": "aluna@teste.com", "password": "P2", "login_url": "https://bussola.com"},
            ]
        ),
    ):
        summary = await execute_mapping_mcp_actions(db, client.id, mapping, variables)

    assert variables["comunidade.password"] == "P1"
    assert variables["bussola.login_url"] == "https://bussola.com"
    assert summary["comunidade"]["password"] == "******"

    with patch("services.mcp_client_service.mcp_call_tool", AsyncMock(side_effect=McpExecutionError("Timeout MCP"))):
        with pytest.raises(McpExecutionError, match="Timeout MCP"):
            await execute_mapping_mcp_actions(db, client.id, mapping, variables)
    db.close()


def test_crud_api_mcp_servers_com_criptografia_e_paginacao(monkeypatch):
    monkeypatch.setenv("MCP_ALLOW_PRIVATE_URLS", "true")
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client = models.Client(name="Tenant 1")
    user = models.User(email="admin@teste.com", hashed_password="x", role="admin", is_active=True)
    db.add_all([client, user])
    db.commit()
    db.refresh(client)
    db.refresh(user)

    def override_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_validated_client_id] = lambda: client.id

    try:
        api_client = TestClient(app)
        create_res = api_client.post(
            "/api/mcp-servers",
            json={
                "name": "Área de Membros",
                "url": "https://aulas.exemplo.com/mcp",
                "auth_type": "api_key",
                "auth_header": "X-API-Key",
                "auth_token": "segredo_super_1234",
                "timeout_seconds": 15,
            },
        )
        assert create_res.status_code == 201
        created = create_res.json()
        assert created["has_auth_token"] is True
        assert created["token_preview"] == "****1234"
        assert "auth_token_encrypted" not in created

        list_res = api_client.get("/api/mcp-servers?page=1&limit=20")
        assert list_res.status_code == 200
        body = list_res.json()
        assert body["total"] == 1
        assert body["items"][0]["name"] == "Área de Membros"

        del_res = api_client.delete(f"/api/mcp-servers/{created['id']}")
        assert del_res.status_code == 200
    finally:
        app.dependency_overrides.clear()
        db.close()


@pytest.mark.asyncio
async def test_execute_mapping_mcp_actions_compartilha_senha_comunidade_para_bussola():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client = models.Client(name="Cliente Senha")
    db.add(client)
    db.commit()
    db.refresh(client)

    srv1 = models.McpServer(client_id=client.id, name="Comunidade", url="https://aulas.exemplo.com/mcp", auth_type="none", is_active=True)
    srv2 = models.McpServer(client_id=client.id, name="Bússola", url="https://bussola.exemplo.com/mcp", auth_type="none", is_active=True)
    db.add_all([srv1, srv2])
    db.commit()

    mapping = SimpleNamespace(
        mcp_actions=[
            {
                "enabled": True,
                "server_id": srv1.id,
                "tool_name": "create_student",
                "output_prefix": "comunidade",
                "arguments": {"email": "{{email}}"},
            },
            {
                "enabled": True,
                "server_id": srv2.id,
                "tool_name": "create_account",
                "output_prefix": "bussola",
                "arguments": {"email": "{{email}}", "password": "{{comunidade.password}}"},
            },
        ]
    )
    variables = {"email": "aluna@teste.com"}

    mock_call = AsyncMock(
        side_effect=[
            {"email": "aluna@teste.com", "generated_password": "SenHa99", "access_url": "https://aulas.com"},
            {"email": "aluna@teste.com", "login_url": "https://bussola.com"},
        ]
    )
    with patch("services.mcp_client_service.mcp_call_tool", mock_call):
        await execute_mapping_mcp_actions(db, client.id, mapping, variables)

    shared_pwd = variables["senha_compartilhada"]
    assert len(shared_pwd) >= 12
    assert any(c.isupper() for c in shared_pwd)
    assert any(c.islower() for c in shared_pwd)
    assert any(c.isdigit() for c in shared_pwd)
    assert "_" in shared_pwd
    assert all(c.isalnum() or c == "_" for c in shared_pwd)
    assert variables["comunidade.password"] == "SenHa99"
    assert variables["comunidade.login_url"] == "https://aulas.com"
    assert variables["mcp_password"] == "SenHa99"
    assert mock_call.await_args_list[1].args[2]["password"] == "SenHa99"
    assert variables["bussola.password"] == "SenHa99"
    db.close()


def test_migracao_sqlite_cria_tabela_mcp_servers_e_coluna_mcp_actions():
    engine, _ = _make_memory_db()
    auto_migrate(engine)
    run_migration(engine)
    insp = inspect(engine)
    assert "mcp_servers" in insp.get_table_names()
    cols = [c["name"] for c in insp.get_columns("webhook_event_mappings")]
    assert "mcp_actions" in cols


def test_coerce_mcp_arguments_tipagem_e_omissao_de_opcionais_vazios():
    schema = {
        "type": "object",
        "required": ["name", "email"],
        "properties": {
            "name": {"type": "string"},
            "email": {"type": "string"},
            "password": {"anyOf": [{"type": "string"}, {"type": "null"}]},
            "ai_tutor_active": {"anyOf": [{"type": "boolean"}, {"type": "null"}]},
            "ai_tutor_duration": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
            "course_ids": {"anyOf": [{"type": "array", "items": {"type": "integer"}}, {"type": "null"}]},
            "course_access": {"anyOf": [{"type": "array", "items": {"type": "object"}}, {"type": "null"}]},
        },
    }
    raw_args = {
        "name": "{{name}}",
        "email": "{{email}}",
        "password": "",
        "ai_tutor_active": "true",
        "ai_tutor_duration": "365",
        "course_ids": "1, 2",
        "course_access": '[{"course_id": 1, "days": 365}]',
    }
    variables = {"name": "Marília", "email": "marilia@teste.com"}

    coerced = coerce_mcp_arguments(raw_args, schema, variables)

    assert "password" not in coerced
    assert coerced["name"] == "Marília"
    assert coerced["email"] == "marilia@teste.com"
    assert coerced["ai_tutor_active"] is True
    assert coerced["ai_tutor_duration"] == 365
    assert coerced["course_ids"] == [1, 2]
    assert coerced["course_access"] == [{"course_id": 1, "days": 365}]


def test_api_mcp_servers_call_tool_executa_list_courses(monkeypatch):
    monkeypatch.setenv("MCP_ALLOW_PRIVATE_URLS", "true")
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client = models.Client(name="Tenant 1")
    user = models.User(email="admin2@teste.com", hashed_password="x", role="admin", is_active=True)
    db.add_all([client, user])
    db.commit()
    db.refresh(client)
    db.refresh(user)

    srv = models.McpServer(
        client_id=client.id,
        name="Área de Membros",
        url="https://aulas.exemplo.com/mcp",
        auth_type="none",
        is_active=True,
    )
    db.add(srv)
    db.commit()
    db.refresh(srv)

    def override_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_validated_client_id] = lambda: client.id

    try:
        api_client = TestClient(app)
        with patch(
            "routers.mcp_servers.mcp_call_tool",
            AsyncMock(return_value={"courses": [{"id": 1, "title": "Bússola Astrológica"}]}),
        ):
            res = api_client.post(
                f"/api/mcp-servers/{srv.id}/call-tool",
                json={"tool_name": "list_courses", "arguments": {}},
            )
        assert res.status_code == 200
        assert res.json()["success"] is True
        assert res.json()["result"]["courses"][0]["title"] == "Bússola Astrológica"
    finally:
        app.dependency_overrides.clear()
        db.close()


@pytest.mark.asyncio
async def test_execute_mapping_mcp_actions_compartilha_senha_comunidade_para_bussola():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client = models.Client(name="Cliente Senha")
    db.add(client)
    db.commit()
    db.refresh(client)

    srv1 = models.McpServer(client_id=client.id, name="Comunidade", url="https://aulas.exemplo.com/mcp", auth_type="none", is_active=True)
    srv2 = models.McpServer(client_id=client.id, name="Bússola", url="https://bussola.exemplo.com/mcp", auth_type="none", is_active=True)
    db.add_all([srv1, srv2])
    db.commit()

    mapping = SimpleNamespace(
        mcp_actions=[
            {
                "enabled": True,
                "server_id": srv1.id,
                "tool_name": "create_student",
                "output_prefix": "comunidade",
                "arguments": {"email": "{{email}}"},
            },
            {
                "enabled": True,
                "server_id": srv2.id,
                "tool_name": "create_account",
                "output_prefix": "bussola",
                "arguments": {"email": "{{email}}", "password": "{{comunidade.password}}"},
            },
        ]
    )
    variables = {"email": "aluna@teste.com"}

    mock_call = AsyncMock(
        side_effect=[
            {"email": "aluna@teste.com", "generated_password": "SenHa99", "access_url": "https://aulas.com"},
            {"email": "aluna@teste.com", "login_url": "https://bussola.com"},
        ]
    )
    with patch("services.mcp_client_service.mcp_call_tool", mock_call):
        await execute_mapping_mcp_actions(db, client.id, mapping, variables)

    shared_pwd = variables["senha_compartilhada"]
    assert len(shared_pwd) >= 12
    assert any(c.isupper() for c in shared_pwd)
    assert any(c.islower() for c in shared_pwd)
    assert any(c.isdigit() for c in shared_pwd)
    assert "_" in shared_pwd
    assert all(c.isalnum() or c == "_" for c in shared_pwd)
    assert variables["comunidade.password"] == "SenHa99"
    assert variables["comunidade.login_url"] == "https://aulas.com"
    assert variables["mcp_password"] == "SenHa99"
    assert mock_call.await_args_list[1].args[2]["password"] == "SenHa99"
    assert variables["bussola.password"] == "SenHa99"
    db.close()


@pytest.mark.asyncio
async def test_execute_mapping_mcp_actions_formata_erro_com_servidor_e_ferramenta():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client = models.Client(name="Tenant Erro MCP")
    db.add(client)
    db.commit()
    db.refresh(client)

    srv = models.McpServer(
        client_id=client.id,
        name="MCP - App Bussola",
        url="https://bussola.exemplo.com/mcp",
        auth_type="none",
        is_active=True,
        cached_tools=[{"name": "criar_usuario", "inputSchema": {"type": "object", "properties": {"email": {"type": "string"}}}}],
    )
    db.add(srv)
    db.commit()
    db.refresh(srv)

    mapping = SimpleNamespace(
        mcp_actions=[
            {
                "enabled": True,
                "server_id": srv.id,
                "tool_name": "criar_usuario",
                "output_prefix": "criar_usuario",
                "arguments": {"email": "{{email}}"},
            }
        ]
    )

    with patch(
        "services.mcp_client_service.mcp_call_tool",
        AsyncMock(side_effect=McpExecutionError('{"error": "Já existe um usuário cadastrado com este e-mail.", "status_code": 400}')),
    ):
        with pytest.raises(McpExecutionError) as exc_info:
            await execute_mapping_mcp_actions(db, client.id, mapping, {"email": "aryarajunity@gmail.com"})

    assert str(exc_info.value) == (
        "Erro na Ação MCP #1 (MCP - App Bussola — Criar Usuário): "
        "Já existe um usuário cadastrado com este e-mail. (HTTP 400)"
    )
    db.close()


@pytest.mark.asyncio
async def test_mcp_fallback_conta_existente_libera_curso_e_seleciona_template_alternativo():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client = models.Client(name="Tenant Fallback MCP")
    db.add(client)
    db.commit()
    db.refresh(client)

    srv_bussola = models.McpServer(
        client_id=client.id,
        name="MCP - App Bussola",
        url="https://bussola.exemplo.com/mcp",
        auth_type="none",
        is_active=True,
        cached_tools=[
            {"name": "criar_usuario", "inputSchema": {"type": "object", "properties": {"email": {"type": "string"}, "password": {"type": "string"}}}},
        ],
    )
    srv_comunidade = models.McpServer(
        client_id=client.id,
        name="MCP - Comunidade",
        url="https://comunidade.exemplo.com/mcp",
        auth_type="none",
        is_active=True,
        cached_tools=[
            {
                "name": "create_student",
                "inputSchema": {
                    "type": "object",
                    "properties": {"email": {"type": "string"}, "password": {"type": "string"}, "course_ids": {"type": "array", "items": {"type": "integer"}}},
                },
            },
            {
                "name": "grant_course_access",
                "inputSchema": {
                    "type": "object",
                    "properties": {"email": {"type": "string"}, "course_ids": {"type": "array", "items": {"type": "integer"}}},
                },
            },
        ],
    )
    tpl_alt = models.WhatsAppTemplateCache(
        id=9901,
        client_id=client.id,
        name="acesso_curso_conta_existente",
        language="pt_BR",
        body="Olá {{1}}, seu novo curso foi liberado na sua conta {{2}}! Senha Bússola: {{3}}",
        components=[{"type": "BODY", "text": "Olá {{1}}, curso liberado {{2}} {{3}}"}],
    )
    db.add_all([srv_bussola, srv_comunidade, tpl_alt])
    db.commit()

    mapping = SimpleNamespace(
        template_id=1001,
        template_name="boas_vindas_conta_nova",
        variables_mapping=[{"key": "1", "value": "first_name", "type": "body"}],
        mcp_fallback_template_id=9901,
        mcp_fallback_template_name="acesso_curso_conta_existente",
        mcp_fallback_variables_mapping=[
            {"key": "1", "value": "first_name", "type": "body"},
            {"key": "2", "value": "email", "type": "body"},
            {"key": "3", "value": "bussola.password", "type": "body"},
        ],
        mcp_actions=[
            {
                "enabled": True,
                "server_id": srv_bussola.id,
                "tool_name": "criar_usuario",
                "output_prefix": "bussola",
                "arguments": {"email": "{{email}}", "password": "{{senha_compartilhada}}"},
            },
            {
                "enabled": True,
                "server_id": srv_comunidade.id,
                "tool_name": "create_student",
                "output_prefix": "comunidade",
                "arguments": {"email": "{{email}}", "password": "{{senha_compartilhada}}", "course_ids": "[15]"},
                "on_already_exists": {
                    "enabled": True,
                    "tool_name": "grant_course_access",
                    "arguments": {"email": "{{email}}", "course_ids": "[15]"},
                },
            },
        ],
    )
    variables = {"email": "lilith.santanna@gmail.com", "first_name": "Lilith"}

    call_mock = AsyncMock(
        side_effect=[
            {"email": "lilith.santanna@gmail.com", "password": "SenhaBussola123_"},
            McpExecutionError("Já existe uma conta cadastrada com o e-mail 'lilith.santanna@gmail.com'."),
            {"granted": True, "course_ids": [15]},
        ]
    )

    with patch("services.mcp_client_service.mcp_call_tool", call_mock):
        summary = await execute_mapping_mcp_actions(db, client.id, mapping, variables)

    assert call_mock.await_count == 3
    # 3ª chamada deve ser grant_course_access com email e course_ids convertidos para lista de inteiros
    assert call_mock.await_args_list[2].args[1] == "grant_course_access"
    assert call_mock.await_args_list[2].args[2] == {"email": "lilith.santanna@gmail.com", "course_ids": [15]}

    assert variables["_mcp_fallback_used"] is True
    assert variables["comunidade.account_already_existed"] == "true"
    assert len(variables["_mcp_fallback_details"]) == 1
    assert variables["_mcp_fallback_details"][0]["fallback_tool"] == "grant_course_access"
    # Senha da Ação #1 (Bússola) permanece intacta e Comunidade NÃO ganhou senha falsa
    assert variables["bussola.password"] == "SenhaBussola123_"
    assert "comunidade.password" not in variables
    assert summary["comunidade"]["_fallback_used"] is True

    eff_name, eff_id, eff_vars, used_alt = resolve_mcp_fallback_template(
        db=db,
        mapping=mapping,
        variables=variables,
        template_name=mapping.template_name,
        template_id=mapping.template_id,
        variables_mapping=mapping.variables_mapping,
    )
    assert used_alt is True
    assert eff_name == "acesso_curso_conta_existente"
    assert eff_id == 9901
    assert len(eff_vars) == 3
    db.close()


@pytest.mark.asyncio
async def test_mcp_fallback_nao_aciona_em_erro_diferente_de_conta_existente():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client = models.Client(name="Tenant Erro Generico")
    db.add(client)
    db.commit()
    db.refresh(client)

    srv = models.McpServer(
        client_id=client.id,
        name="MCP - Comunidade",
        url="https://comunidade.exemplo.com/mcp",
        auth_type="none",
        is_active=True,
        cached_tools=[],
    )
    db.add(srv)
    db.commit()

    mapping = SimpleNamespace(
        mcp_actions=[
            {
                "enabled": True,
                "server_id": srv.id,
                "tool_name": "create_student",
                "output_prefix": "comunidade",
                "arguments": {"email": "{{email}}"},
                "on_already_exists": {
                    "enabled": True,
                    "tool_name": "grant_course_access",
                    "arguments": {"email": "{{email}}"},
                },
            }
        ]
    )
    call_mock = AsyncMock(side_effect=McpExecutionError("Servidor MCP retornou HTTP 500: Internal Server Error"))

    with patch("services.mcp_client_service.mcp_call_tool", call_mock):
        with pytest.raises(McpExecutionError, match="HTTP 500"):
            await execute_mapping_mcp_actions(db, client.id, mapping, {"email": "a@b.com"})

    assert call_mock.await_count == 1
    assert is_account_already_exists_error("Servidor MCP retornou HTTP 500") is False
    assert is_account_already_exists_error("Já existe uma conta cadastrada com o e-mail 'x@y.com'") is True
    db.close()


@pytest.mark.asyncio
async def test_mcp_fallback_falha_na_ferramenta_alternativa_bloqueia_disparo():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client = models.Client(name="Tenant Fallback Falha")
    db.add(client)
    db.commit()
    db.refresh(client)

    srv = models.McpServer(
        client_id=client.id,
        name="MCP - Comunidade",
        url="https://comunidade.exemplo.com/mcp",
        auth_type="none",
        is_active=True,
        cached_tools=[],
    )
    db.add(srv)
    db.commit()

    mapping = SimpleNamespace(
        mcp_actions=[
            {
                "enabled": True,
                "server_id": srv.id,
                "tool_name": "create_student",
                "output_prefix": "comunidade",
                "arguments": {"email": "{{email}}"},
                "on_already_exists": {
                    "enabled": True,
                    "tool_name": "grant_course_access",
                    "arguments": {"email": "{{email}}"},
                },
            }
        ]
    )
    call_mock = AsyncMock(
        side_effect=[
            McpExecutionError("E-mail já cadastrado"),
            McpExecutionError("Curso ID 999 não encontrado"),
        ]
    )

    with patch("services.mcp_client_service.mcp_call_tool", call_mock):
        with pytest.raises(McpExecutionError, match="Liberar Acesso a Curso.*Curso ID 999"):
            await execute_mapping_mcp_actions(db, client.id, mapping, {"email": "a@b.com"})

    assert call_mock.await_count == 2
    db.close()


def test_mcp_fallback_sem_template_alternativo_mantem_template_principal():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    mapping = SimpleNamespace(
        template_id=1001,
        template_name="template_principal",
        variables_mapping=[{"key": "1", "value": "first_name"}],
        mcp_fallback_template_id=None,
        mcp_fallback_template_name=None,
        mcp_fallback_variables_mapping=[],
    )
    eff_name, eff_id, eff_vars, used_alt = resolve_mcp_fallback_template(
        db=db,
        mapping=mapping,
        variables={"_mcp_fallback_used": True},
        template_name="template_principal",
        template_id=1001,
        variables_mapping=mapping.variables_mapping,
    )
    assert used_alt is False
    assert eff_name == "template_principal"
    assert eff_id == 1001
    assert eff_vars == mapping.variables_mapping
    db.close()


def test_migracao_mcp_fallback_template_idempotente_sqlite():
    from scripts.database.add_mcp_fallback_template_columns import run_migration as run_fb_migration

    engine, _ = _make_memory_db()
    run_fb_migration(target_engine=engine)
    run_fb_migration(target_engine=engine)

    cols = [c["name"] for c in inspect(engine).get_columns("webhook_event_mappings")]
    assert "mcp_fallback_template_id" in cols
    assert "mcp_fallback_template_name" in cols
    assert "mcp_fallback_variables_mapping" in cols
    assert "mcp_fallback_button_actions" in cols
