from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from core.mcp_scopes import MCP_SCOPES
from services.mcp_servidor.ferramentas import funis as funis_mcp


def _mock_db(funil=None, ativo=None, conversa=None):
    db = MagicMock()

    def _query(model):
        q = MagicMock()
        name = getattr(model, "__name__", "")
        if name == "Funnel":
            q.filter.return_value.first.return_value = funil
        elif name == "ScheduledTrigger":
            q.filter.return_value.first.return_value = ativo
        elif name == "ChatConversation":
            q.filter.return_value.first.return_value = conversa
            q.filter.return_value.order_by.return_value.first.return_value = conversa
        return q

    db.query.side_effect = _query

    def _refresh(obj):
        obj.id = 77

    db.refresh.side_effect = _refresh
    return db


def _patch_executar(db, auth):
    async def _exec(ctx, nome, escopo, acao):
        return await acao(db, auth)

    return patch.object(funis_mcp, "executar", new_callable=AsyncMock, side_effect=_exec)


@pytest.mark.asyncio
async def test_disparar_funil_sucesso_enfileira_e_registra_evento():
    assert "funis:disparar" in MCP_SCOPES
    assert "disparar_funil" in MCP_SCOPES["funis:disparar"]["ferramentas"]

    funil = SimpleNamespace(id=10, name="Boas-vindas", is_archived=False, is_active=True)
    conversa = SimpleNamespace(id=55, contact_name="João", phone="5511999999999")
    db = _mock_db(funil=funil, ativo=None, conversa=conversa)
    auth = SimpleNamespace(client_id=14)
    fake_user = SimpleNamespace(id=1, role="admin", client_id=14)
    fake_rmq = MagicMock()
    fake_rmq.publish = AsyncMock(return_value=None)

    with (
        _patch_executar(db, auth),
        patch.object(funis_mcp, "carregar_usuario", return_value=fake_user),
        patch.object(funis_mcp, "require_premium", return_value=AsyncMock()),
        patch.object(funis_mcp, "require_feature", return_value=AsyncMock()),
        patch("rabbitmq_client.rabbitmq", fake_rmq),
    ):
        res = await funis_mcp.disparar_funil(ctx=MagicMock(), funil_id=10, telefone="(11) 99999-9999")

    assert res["trigger_id"] == 77
    assert res["funil_id"] == 10
    assert res["funil_nome"] == "Boas-vindas"
    assert res["conversa_id"] == 55
    assert res["nome_contato"] == "João"
    assert res["status"] == "processing"
    assert res["enfileirado"] is True
    assert res["avisos"] == []
    fake_rmq.publish.assert_awaited_once()
    args = fake_rmq.publish.call_args[0]
    assert args[0] == "zapvoice_funnel_executions"
    assert args[1]["trigger_id"] == 77
    assert args[1]["funnel_id"] == 10


@pytest.mark.asyncio
async def test_disparar_funil_bloqueia_duplicado_ativo():
    funil = SimpleNamespace(id=10, name="Boas-vindas", is_archived=False, is_active=True)
    ativo = SimpleNamespace(id=99, status="processing")
    db = _mock_db(funil=funil, ativo=ativo)
    auth = SimpleNamespace(client_id=14)

    with (
        _patch_executar(db, auth),
        patch.object(funis_mcp, "carregar_usuario", return_value=SimpleNamespace(id=1)),
        patch.object(funis_mcp, "require_premium", return_value=AsyncMock()),
        patch.object(funis_mcp, "require_feature", return_value=AsyncMock()),
    ):
        with pytest.raises(HTTPException) as exc:
            await funis_mcp.disparar_funil(ctx=MagicMock(), funil_id=10, telefone="5511999999999")

    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_disparar_funil_rejeita_arquivado_e_inexistente():
    db_missing = _mock_db(funil=None)
    db_archived = _mock_db(funil=SimpleNamespace(id=10, name="Antigo", is_archived=True, is_active=True))
    auth = SimpleNamespace(client_id=14)

    with (
        _patch_executar(db_missing, auth),
        patch.object(funis_mcp, "carregar_usuario", return_value=SimpleNamespace(id=1)),
        patch.object(funis_mcp, "require_premium", return_value=AsyncMock()),
        patch.object(funis_mcp, "require_feature", return_value=AsyncMock()),
    ):
        with pytest.raises(HTTPException) as exc:
            await funis_mcp.disparar_funil(ctx=MagicMock(), funil_id=999, telefone="5511999999999")
    assert exc.value.status_code == 404

    with (
        _patch_executar(db_archived, auth),
        patch.object(funis_mcp, "carregar_usuario", return_value=SimpleNamespace(id=1)),
        patch.object(funis_mcp, "require_premium", return_value=AsyncMock()),
        patch.object(funis_mcp, "require_feature", return_value=AsyncMock()),
    ):
        with pytest.raises(HTTPException) as exc2:
            await funis_mcp.disparar_funil(ctx=MagicMock(), funil_id=10, telefone="5511999999999")
    assert exc2.value.status_code == 400


@pytest.mark.asyncio
async def test_disparar_funil_falha_rabbitmq_mantem_queued_com_aviso():
    funil = SimpleNamespace(id=10, name="Boas-vindas", is_archived=False, is_active=True)
    db = _mock_db(funil=funil, ativo=None, conversa=None)
    auth = SimpleNamespace(client_id=14)
    fake_rmq = MagicMock()
    fake_rmq.publish = AsyncMock(side_effect=RuntimeError("broker offline"))

    with (
        _patch_executar(db, auth),
        patch.object(funis_mcp, "carregar_usuario", return_value=SimpleNamespace(id=1)),
        patch.object(funis_mcp, "require_premium", return_value=AsyncMock()),
        patch.object(funis_mcp, "require_feature", return_value=AsyncMock()),
        patch("rabbitmq_client.rabbitmq", fake_rmq),
    ):
        res = await funis_mcp.disparar_funil(ctx=MagicMock(), funil_id=10, telefone="5511999999999")

    assert res["status"] == "queued"
    assert res["enfileirado"] is False
    assert len(res["avisos"]) == 1
