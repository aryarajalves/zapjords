"""
Testes da edição de chave MCP pelo painel (PATCH /api/api-keys/{id}) e do
catálogo detalhado de escopos (fonte única dos textos do tooltip).
"""
import re
from pathlib import Path

import pytest

import models
from core.mcp_scopes import MCP_SCOPES

pytest.importorskip("mcp")

from tests_unit.test_mcp_server import (  # noqa: E402
    _criar_empresa_e_usuario, _criar_chave, _chamar, _conteudo, _limpar_rate_limit,  # noqa: F401
)
from tests_unit.test_mcp_disparos import _headers  # noqa: E402


def _logs_edicao(db, chave):
    return db.query(models.ApiKeyUsageLog).filter(
        models.ApiKeyUsageLog.api_key_id == chave.id, models.ApiKeyUsageLog.tool == "painel:editar_chave",
    ).all()


def test_editar_escopos_vale_na_hora_e_registra_auditoria(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    token, chave = _criar_chave(db_session, empresa, user, scopes=["templates:ler"])
    headers = _headers(user, empresa)

    assert _chamar(client, token, "listar_bloqueados")["isError"] is True

    res = client.patch(f"/api/api-keys/{chave.id}", json={"name": "Agente novo", "scopes": ["bloqueados:ler", "templates:ler"]}, headers=headers)
    assert res.status_code == 200, res.text
    assert res.json()["name"] == "Agente novo"
    assert res.json()["scopes"] == ["bloqueados:ler", "templates:ler"]

    # Mesmo token, efeito imediato na próxima chamada MCP
    assert _chamar(client, token, "listar_bloqueados")["isError"] is False

    res = client.patch(f"/api/api-keys/{chave.id}", json={"scopes": ["bloqueados:ler"]}, headers=headers)
    assert res.status_code == 200
    negado = _chamar(client, token, "listar_templates")
    assert negado["isError"] is True and "templates:ler" in _conteudo(negado)

    logs = _logs_edicao(db_session, chave)
    assert len(logs) == 2
    assert "usuário #%d" % user.id in logs[0].detail
    assert "+bloqueados:ler" in logs[0].detail and "Agente novo" in logs[0].detail
    assert "-templates:ler" in logs[1].detail

    # Registro de uso do painel mostra o detalhe
    uso = client.get("/api/api-keys/usage", headers=headers).json()
    assert any(u["tool"] == "painel:editar_chave" and u["detail"] for u in uso)


def test_editar_validacoes(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    token, chave = _criar_chave(db_session, empresa, user, scopes=["templates:ler"])
    headers = _headers(user, empresa)

    assert client.patch(f"/api/api-keys/{chave.id}", json={"scopes": []}, headers=headers).status_code == 400
    assert client.patch(f"/api/api-keys/{chave.id}", json={"scopes": ["nao:existe"]}, headers=headers).status_code == 400
    assert client.patch(f"/api/api-keys/{chave.id}", json={"expires_in_days": 0}, headers=headers).status_code == 422
    assert client.patch(f"/api/api-keys/{chave.id}", json={"expires_in_days": 30, "remove_expiration": True}, headers=headers).status_code == 400

    # Chave REST antiga (sem escopos) não vira MCP
    _, legada = _criar_chave(db_session, empresa, user, scopes=None)
    assert client.patch(f"/api/api-keys/{legada.id}", json={"scopes": ["templates:ler"]}, headers=headers).status_code == 400
    db_session.refresh(legada)
    assert not legada.scopes

    # Nenhuma alteração não gera registro
    assert client.patch(f"/api/api-keys/{chave.id}", json={"scopes": ["templates:ler"]}, headers=headers).status_code == 200
    assert _logs_edicao(db_session, chave) == []


def test_editar_validade_estende_e_remove(client, db_session):
    from datetime import datetime, timedelta, timezone
    empresa, user = _criar_empresa_e_usuario(db_session)
    vencida = datetime.now(timezone.utc) - timedelta(days=1)
    token, chave = _criar_chave(db_session, empresa, user, scopes=["templates:ler"], expires_at=vencida)
    headers = _headers(user, empresa)

    res = client.patch(f"/api/api-keys/{chave.id}", json={"expires_in_days": 30}, headers=headers)
    assert res.status_code == 200 and res.json()["is_expired"] is False
    assert _chamar(client, token, "listar_templates")["isError"] is False

    res = client.patch(f"/api/api-keys/{chave.id}", json={"remove_expiration": True}, headers=headers)
    assert res.json()["expires_at"] is None


def test_editar_por_chave_de_api_e_outra_empresa(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    token, chave = _criar_chave(db_session, empresa, user, scopes=["templates:ler"])

    for cabecalhos in ({"Authorization": f"Bearer {token}"}, {"x-api-key": token}):
        res = client.patch(f"/api/api-keys/{chave.id}", json={"scopes": ["conversas:ler"]}, headers=cabecalhos)
        assert res.status_code in (401, 403)

    outra, user2 = _criar_empresa_e_usuario(db_session, nome="Outra empresa")
    res = client.patch(f"/api/api-keys/{chave.id}", json={"scopes": ["conversas:ler"]}, headers=_headers(user2, outra))
    assert res.status_code == 404
    db_session.refresh(chave)
    assert chave.scopes == ["templates:ler"]


def test_remover_disparos_criar_desliga_opcao_b(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    token, chave = _criar_chave(db_session, empresa, user, scopes=["disparos:criar", "disparos:ler"])
    headers = _headers(user, empresa)

    res = client.patch(f"/api/api-keys/{chave.id}", json={"dispatch": {"auto_confirm": True}}, headers=headers)
    assert res.status_code == 400
    res = client.patch(f"/api/api-keys/{chave.id}", json={"dispatch": {"auto_confirm": True, "max_contacts": 50, "daily_max_contacts": 200}}, headers=headers)
    assert res.status_code == 200 and res.json()["dispatch_auto_confirm"] is True

    res = client.patch(f"/api/api-keys/{chave.id}", json={"scopes": ["disparos:ler"]}, headers=headers)
    dados = res.json()
    assert dados["dispatch_auto_confirm"] is False
    assert dados["dispatch_max_contacts"] is None and dados["dispatch_daily_max_contacts"] is None
    assert "confirmação automática" in _logs_edicao(db_session, chave)[-1].detail


def test_catalogo_detalhado_bate_com_as_ferramentas():
    """Cada ferramenta registrada aparece exatamente no escopo que ela exige."""
    pasta = Path(__file__).resolve().parent.parent / "services" / "mcp_servidor" / "ferramentas"
    do_codigo = {}
    for arquivo in pasta.glob("*.py"):
        texto = arquivo.read_text(encoding="utf-8")
        constantes = dict(re.findall(r'^(ESCOPO\w*)\s*=\s*"([^"]+)"', texto, re.M))
        for nome, escopo in re.findall(r'executar\(ctx,\s*"(\w+)",\s*("?[\w:]+"?)', texto):
            do_codigo[nome] = escopo.strip('"') if escopo.startswith('"') else constantes[escopo]

    do_catalogo = {f: escopo for escopo, meta in MCP_SCOPES.items() for f in meta["ferramentas"]}
    assert do_catalogo == do_codigo
    for escopo, meta in MCP_SCOPES.items():
        assert meta["nome"] and meta["detalhe"], escopo
        assert isinstance(meta["avisos"], list)


def test_rota_de_escopos_devolve_textos_do_tooltip(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    catalogo = client.get("/api/api-keys/mcp/scopes", headers=_headers(user, empresa)).json()
    item = next(i for i in catalogo if i["escopo"] == "disparos:criar")
    assert item["nome"] and "preparar_disparo" in item["ferramentas"] and item["avisos"]
