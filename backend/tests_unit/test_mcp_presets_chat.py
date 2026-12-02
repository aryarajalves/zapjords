import os
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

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
from services.mcp_client_service import McpExecutionError  # noqa: E402


def _make_memory_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    models.Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(autocommit=False, autoflush=False, bind=engine)


def test_auto_migrate_cria_tabela_mcp_presets():
    engine = create_engine("sqlite:///:memory:")
    auto_migrate(engine)
    inspector = inspect(engine)
    assert "mcp_presets" in inspector.get_table_names()


def test_rbac_vendedor_lista_mas_nao_gerencia_presets():
    engine, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client = models.Client(id=1, name="Cliente Teste")
    db.add(client)
    db.commit()

    current_role = {"role": "vendedor", "id": 2}

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_validated_client_id] = lambda: 1
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=current_role["id"], role=current_role["role"], email="user@teste.com", full_name="Operador"
    )

    try:
        client_api = TestClient(app)

        # Vendedor pode listar
        res_list = client_api.get("/api/mcp-presets?page=1&limit=20")
        assert res_list.status_code == 200
        assert res_list.json()["items"] == []

        # Vendedor NÃO pode criar preset (403)
        res_create_vendedor = client_api.post(
            "/api/mcp-presets",
            json={
                "name": "Combo Bússola",
                "mcp_actions": [{"server_id": 1, "tool_name": "create_student", "arguments": {}}],
            },
        )
        assert res_create_vendedor.status_code == 403

        # Admin pode criar, atualizar e deletar preset
        current_role["role"] = "admin"
        res_create = client_api.post(
            "/api/mcp-presets",
            json={
                "name": "Combo Bússola + Comunidade",
                "description": "Libera os 2 acessos",
                "mcp_actions": [{"server_id": 1, "tool_name": "create_student", "output_prefix": "create_student", "arguments": {}}],
                "default_delivery_mode": "template",
                "template_name": "compra_aprovada_appbussola",
                "template_variables": ["E-mail: {{create_student.email}}", "Senha: {{create_student.password}}"],
            },
        )
        assert res_create.status_code == 201
        preset_id = res_create.json()["id"]

        res_upd = client_api.put(
            f"/api/mcp-presets/{preset_id}",
            json={"name": "Combo Atualizado"},
        )
        assert res_upd.status_code == 200
        assert res_upd.json()["name"] == "Combo Atualizado"

        # Vendedor pode listar o preset criado pelo admin
        current_role["role"] = "vendedor"
        res_list2 = client_api.get("/api/mcp-presets?page=1&limit=20")
        assert res_list2.status_code == 200
        assert len(res_list2.json()["items"]) == 1

        # Vendedor não pode deletar (403)
        assert client_api.delete(f"/api/mcp-presets/{preset_id}").status_code == 403

        # Admin deleta
        current_role["role"] = "admin"
        assert client_api.delete(f"/api/mcp-presets/{preset_id}").status_code == 200
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_execute_mcp_in_chat_envia_template_e_salva_nota_privada():
    engine, SessionLocal = _make_memory_db()
    db = SessionLocal()
    db.add(models.Client(id=1, name="Cliente Teste"))
    convo = models.ChatConversation(
        id=10,
        client_id=1,
        phone="5521997933910",
        contact_name="Vanessa Barbosa",
    )
    preset = models.McpPreset(
        id=5,
        client_id=1,
        name="Combo Completo",
        mcp_actions=[
            {
                "enabled": True,
                "server_id": 1,
                "tool_name": "create_student",
                "output_prefix": "create_student",
                "arguments": {"name": "{{name}}", "email": "{{email}}"},
            }
        ],
        default_delivery_mode="template",
        template_name="compra_aprovada_appbussola",
        template_language="pt_BR",
        template_variables=[
            "E-mail: {{create_student.email}}",
            "Senha: {{create_student.password}}",
        ],
        save_private_note=True,
    )
    db.add_all([convo, preset])
    db.commit()

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_validated_client_id] = lambda: 1
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=7, role="vendedor", email="vendedor@teste.com", full_name="Carlos Vendedor"
    )

    async def _fake_exec(_db, _cid, _actions, variables):
        variables["create_student.email"] = "vanessa@teste.com"
        variables["create_student.password"] = "Abc_12345678"
        variables["create_student.login_url"] = "https://aulas.exemplo.com"
        variables["mcp_password"] = "Abc_12345678"
        variables["senha_compartilhada"] = "Abc_12345678"

    mock_send_tpl = AsyncMock(return_value={"status": "sent"})

    try:
        with (
            patch("routers.mcp_presets.execute_mapping_mcp_actions", side_effect=_fake_exec),
            patch("routers.mcp_presets.send_chat_template", mock_send_tpl),
        ):
            client_api = TestClient(app)
            res = client_api.post(
                "/api/mcp-presets/execute-chat/10",
                json={
                    "preset_id": 5,
                    "contact_name": "Vanessa Barbosa",
                    "contact_email": "vanessa@teste.com",
                    "delivery_mode": "template",
                    "template_name": "compra_aprovada_appbussola",
                    "template_variables": [
                        "E-mail: {{create_student.email}}",
                        "Senha: {{create_student.password}}",
                    ],
                    "save_private_note": True,
                },
            )

        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        assert body["delivery_status"] == "template_sent"
        assert body["private_note_saved"] is True
        assert body["created_credentials"]["email"] == "vanessa@teste.com"
        assert body["created_credentials"]["password"] == "Abc_12345678"

        # Template enviado com os parâmetros resolvidos
        mock_send_tpl.assert_awaited_once()
        tpl_call = mock_send_tpl.await_args.kwargs
        assert tpl_call["payload"]["template_name"] == "compra_aprovada_appbussola"
        assert tpl_call["payload"]["components"][0]["parameters"] == [
            {"type": "text", "text": "E-mail: vanessa@teste.com"},
            {"type": "text", "text": "Senha: Abc_12345678"},
        ]

        # Nota privada salva na conversa
        notes = db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == 10).all()
        assert len(notes) == 1
        assert "Abc_12345678" in notes[0].content
        assert "vanessa@teste.com" in notes[0].content
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_execute_mcp_in_chat_bloqueia_envio_quando_mcp_falha():
    engine, SessionLocal = _make_memory_db()
    db = SessionLocal()
    db.add(models.Client(id=1, name="Cliente Teste"))
    db.add(models.ChatConversation(id=11, client_id=1, phone="5521999999999", contact_name="Lead Teste"))
    db.commit()

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_validated_client_id] = lambda: 1
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=1, role="admin", email="admin@teste.com", full_name="Admin"
    )

    mock_send_tpl = AsyncMock()
    try:
        with (
            patch(
                "routers.mcp_presets.execute_mapping_mcp_actions",
                side_effect=McpExecutionError("Falha no servidor MCP Comunidade"),
            ),
            patch("routers.mcp_presets.send_chat_template", mock_send_tpl),
        ):
            client_api = TestClient(app)
            res = client_api.post(
                "/api/mcp-presets/execute-chat/11",
                json={
                    "mcp_actions": [{"enabled": True, "server_id": 1, "tool_name": "create_student", "arguments": {}}],
                    "contact_name": "Lead Teste",
                    "contact_email": "lead@teste.com",
                    "delivery_mode": "template",
                    "template_name": "compra_aprovada_appbussola",
                },
            )

        assert res.status_code == 502
        assert "Falha no servidor MCP Comunidade" in res.json()["detail"]
        mock_send_tpl.assert_not_called()
    finally:
        app.dependency_overrides.clear()
        db.close()
