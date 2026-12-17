import asyncio
import os
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from core.engine.nodes import mcp_account  # noqa: E402
from services.mcp_client_service import McpExecutionError  # noqa: E402

MOD = "core.engine.nodes.mcp_account"
EMAIL = "lead.teste@example.com"


def _setup(processed_data=None):
    server = SimpleNamespace(id=1, name="MCP Teste")
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = server
    trigger = SimpleNamespace(id=10, client_id=1, processed_data=processed_data or {})
    vars_map = {"{{nome}}": "Maria Teste", "{{email}}": EMAIL, "{{telefone}}": "5511999999999"}
    apply_vars = lambda t: vars_map.get(t, t)  # noqa: E731
    return db, trigger, apply_vars


async def _no_sleep(_):
    return None


def _run(node, db, trigger, apply_vars, call_side_effect):
    call = AsyncMock(side_effect=call_side_effect)
    with patch(f"{MOD}.mcp_call_tool", call), patch(f"{MOD}.log_node_execution") as log, \
            patch(f"{MOD}.flag_modified"):
        res = asyncio.run(mcp_account.handle_mcp_account_node(db, trigger, node, apply_vars, sleep=_no_sleep))
    return res, call, log


def test_comunidade_cria_conta_e_salva_variaveis():
    db, trigger, apply_vars = _setup()
    node = {"id": "n1", "type": "communityAccountNode",
            "data": {"serverId": 1, "accessUrl": "https://comunidade.exemplo/login",
                     "courseAccess": [{"course_id": 3, "access_duration": "1_year"}, {"course_id": "7", "access_duration": "7_days"}]}}

    def fake(server, tool, args):
        if tool == "search_students":
            return {"items": []}
        assert tool == "create_student"
        assert args["course_access"] == [{"course_id": 3, "access_duration": "1_year"}, {"course_id": 7, "access_duration": "7_days"}]
        assert args["phone"] == "5511999999999"
        return {"id": 55, "email": EMAIL}

    res, call, _ = _run(node, db, trigger, apply_vars, fake)
    pd = trigger.processed_data
    assert res == "success"
    assert pd["comunidade.email"] == EMAIL
    assert pd["comunidade.senha"] == pd["senha_gerada"] and len(pd["senha_gerada"]) >= 12
    assert pd["comunidade.link"] == "https://comunidade.exemplo/login"
    assert pd["comunidade.ja_existia"] == "nao"
    assert pd["comunidade_id"] == "55"


def test_bussola_reaproveita_senha_compartilhada():
    db, trigger, apply_vars = _setup({"senha_gerada": "Senha_Compartilhada1"})
    node = {"id": "n2", "type": "bussolaAccountNode", "data": {"serverId": 2, "accessDays": "30"}}
    created = {}

    def fake(server, tool, args):
        if tool == "obter_usuario":
            raise McpExecutionError('{"error": "Usuário não encontrado.", "status_code": 404}')
        created.update(args)
        return {"user": {"id": "abc", "email": EMAIL}}

    res, _, _ = _run(node, db, trigger, apply_vars, fake)
    assert res == "success"
    assert created["password"] == "Senha_Compartilhada1"
    assert created["access_days"] == 30 and created["whatsapp"] == "5511999999999"
    assert trigger.processed_data["bussola.senha"] == "Senha_Compartilhada1"
    assert trigger.processed_data["bussola.id"] == "abc"


def test_conta_existente_nao_duplica_e_envia_link_redefinicao():
    db, trigger, apply_vars = _setup()
    node = {"id": "n3", "type": "communityAccountNode", "data": {"serverId": 1}}

    def fake(server, tool, args):
        if tool == "search_students":
            return {"items": [{"id": 9, "email": EMAIL.upper()}]}
        if tool == "generate_password_reset_link":
            return {"reset_link": "https://comunidade.exemplo/reset?t=x"}
        raise AssertionError(f"tool inesperada: {tool}")

    res, call, _ = _run(node, db, trigger, apply_vars, fake)
    pd = trigger.processed_data
    assert res == "exists"
    assert "create_student" not in [c.args[1] for c in call.call_args_list]
    assert pd["comunidade.ja_existia"] == "sim"
    assert pd["comunidade.senha"] == ""
    assert pd["comunidade.link"] == "https://comunidade.exemplo/reset?t=x"
    assert "senha_gerada" not in pd


def test_retentativa_em_timeout_e_depois_sucesso():
    db, trigger, apply_vars = _setup()
    node = {"id": "n4", "type": "bussolaAccountNode", "data": {"serverId": 2}}
    attempts = {"create": 0}

    def fake(server, tool, args):
        if tool == "obter_usuario":
            raise McpExecutionError("Usuário não encontrado (404)")
        attempts["create"] += 1
        if attempts["create"] < 3:
            raise httpx.ConnectTimeout("timeout")
        return {"id": "u1"}

    res, _, _ = _run(node, db, trigger, apply_vars, fake)
    assert res == "success" and attempts["create"] == 3


def test_erro_de_validacao_vai_para_falha_sem_retentar():
    db, trigger, apply_vars = _setup()
    node = {"id": "n5", "type": "bussolaAccountNode", "data": {"serverId": 2}}
    attempts = {"create": 0}

    def fake(server, tool, args):
        if tool == "obter_usuario":
            raise McpExecutionError("Usuário não encontrado (404)")
        attempts["create"] += 1
        raise McpExecutionError("Erro JSON-RPC MCP: e-mail inválido")

    res, _, log = _run(node, db, trigger, apply_vars, fake)
    assert res == "fail" and attempts["create"] == 1
    assert log.call_args_list[-1].args[3] == "failed"


def test_email_ausente_falha_sem_chamar_mcp():
    db, trigger, _ = _setup()
    node = {"id": "n6", "type": "communityAccountNode", "data": {"serverId": 1}}
    res, call, _ = _run(node, db, trigger, lambda t: "" if t == "{{email}}" else t, lambda *a: {})
    assert res == "fail" and call.call_count == 0


def test_no_ja_processado_nao_recria():
    db, trigger, apply_vars = _setup({"_mcp_account_done:n7": True})
    node = {"id": "n7", "type": "communityAccountNode", "data": {"serverId": 1}}
    res, call, _ = _run(node, db, trigger, apply_vars, lambda *a: {})
    assert res == "success" and call.call_count == 0


def test_no_antigo_com_course_ids_e_prazo_unico_continua_funcionando():
    data = {"courseIds": [3, "x", 5], "accessDuration": "6_months"}
    assert mcp_account._build_course_access(data) == [
        {"course_id": 3, "access_duration": "6_months"},
        {"course_id": 5, "access_duration": "6_months"},
    ]


def test_saida_ja_existe_cai_em_sucesso_quando_nao_ligada():
    from core.engine.utils import get_next_node
    edges = [{"source": "n1", "sourceHandle": "success", "target": "n2"}]
    assert get_next_node("n1", edges, "exists") is None
    src = open(os.path.join(BACKEND_DIR, "core", "engine", "graph_executor.py"), encoding="utf-8").read()
    assert 'source_handle == "exists"' in src and 'get_next_node(current_node_id, edges, "success")' in src


def test_create_duplicado_sem_achar_na_busca_vai_para_ja_existe():
    """Conta admin não aparece em search_students, mas create_student acusa duplicidade."""
    db, trigger, apply_vars = _setup()
    node = {"id": "n8", "type": "communityAccountNode", "data": {"serverId": 1}}

    def fake(server, tool, args):
        if tool == "search_students":
            return {"items": []}
        if tool == "create_student":
            raise McpExecutionError(f"Já existe uma conta cadastrada com o e-mail {EMAIL}.")
        if tool == "generate_password_reset_link":
            raise McpExecutionError("Operação permitida apenas para contas de aluno (perfil atual: 'admin').")
        raise AssertionError(tool)

    res, _, _ = _run(node, db, trigger, apply_vars, fake)
    pd = trigger.processed_data
    assert res == "exists"
    assert pd["comunidade.ja_existia"] == "sim" and pd["comunidade.senha"] == ""
    assert "senha_gerada" not in pd


def test_bussola_create_duplicado_vai_para_ja_existe():
    db, trigger, apply_vars = _setup()
    node = {"id": "n9", "type": "bussolaAccountNode", "data": {"serverId": 2}}

    def fake(server, tool, args):
        if tool == "obter_usuario":
            raise McpExecutionError("Usuário não encontrado (404)")
        if tool == "criar_usuario":
            raise McpExecutionError('{"error": "E-mail já cadastrado.", "status_code": 409}')
        return {"reset_link": "https://bussola.exemplo/reset"}

    res, _, _ = _run(node, db, trigger, apply_vars, fake)
    assert res == "exists"
    assert trigger.processed_data["bussola.link_redefinicao"] == "https://bussola.exemplo/reset"
