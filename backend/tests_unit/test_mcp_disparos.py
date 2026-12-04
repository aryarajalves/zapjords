"""
Testes do disparo em massa via MCP: rascunho que nunca é processado sozinho,
aprovação humana (opção A), confirmação automática por chave com código e tetos
(opção B), cancelamento e isolamento de empresa.
"""
from datetime import datetime, timedelta, timezone

import pytest

import models
from core.security import create_access_token

pytest.importorskip("mcp")

from tests_unit.test_mcp_server import (  # noqa: E402
    _criar_empresa_e_usuario, _criar_chave, _chamar, _conteudo, _mcp, _limpar_rate_limit,  # noqa: F401
)


def _template(db, empresa, nome="promo_mcp", corpo="Olá {{1}}, oferta especial!", categoria="MARKETING", id_tpl=None):
    db.add(models.WhatsAppTemplateCache(
        id=id_tpl or (700000 + empresa.id), client_id=empresa.id, name=nome, language="pt_BR", category=categoria,
        body=corpo, components=[{"type": "BODY", "text": corpo}],
    ))
    db.commit()


def _headers(user, empresa):
    return {"Authorization": f"Bearer {create_access_token(data={'sub': user.email})}", "X-Client-ID": str(empresa.id)}


def _preparar(client, token, **extra):
    args = {"nome_template": "promo_mcp", "telefones": [
        {"telefone": "5511911110001", "nome": "Ana Souza"},
        {"telefone": "11911110002", "nome": "Bruno"},
        {"telefone": "5511911110002", "nome": "Bruno duplicado"},
        {"telefone": "123", "nome": "Inválido"},
        {"telefone": "5511911110003", "nome": "Bloqueado"},
    ]}
    args.update(extra)
    return _chamar(client, token, "preparar_disparo", args)


@pytest.fixture
def cenario(db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    _template(db_session, empresa)
    db_session.add(models.BlockedContact(client_id=empresa.id, phone="5511911110003", name="Bloqueado"))
    db_session.commit()
    token, chave = _criar_chave(db_session, empresa, user, scopes=["disparos:criar", "disparos:ler"])
    return empresa, user, token, chave


def test_preparar_cria_rascunho_sem_disparo_e_com_previa(client, db_session, cenario):
    empresa, _, token, _ = cenario
    resultado = _preparar(client, token)
    assert not resultado["isError"], resultado
    dados = _conteudo(resultado)
    assert dados["status"] == "pending_approval"
    assert dados["total_contatos"] == 2
    assert dados["excluidos"]["duplicado"] == 1
    assert dados["excluidos"]["invalido"] == 1
    assert dados["excluidos"]["bloqueado"] == 1
    assert dados["custo_estimado_brl"] == pytest.approx(0.70)
    assert "codigo_confirmacao" not in dados
    # Amostra renderizada, com telefone mascarado e só o primeiro nome
    assert dados["amostras"][0]["mensagem"] == "Olá Ana, oferta especial!"
    assert "*" in dados["amostras"][0]["telefone"]
    assert dados["amostras"][0]["nome"] == "Ana"
    # Nenhum disparo foi criado: o scheduler (status 'queued') nunca enxerga o rascunho
    assert db_session.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.client_id == empresa.id).count() == 0


def test_scheduler_nunca_pega_rascunho(client, db_session, cenario):
    empresa, _, token, _ = cenario
    _preparar(client, token)
    pendentes = db_session.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.status == "queued",
        models.ScheduledTrigger.scheduled_time <= datetime.now(timezone.utc) + timedelta(days=365),
    ).all()
    assert pendentes == []
    assert db_session.query(models.McpDispatchDraft).filter(models.McpDispatchDraft.client_id == empresa.id).count() == 1


def test_sem_escopo_e_publico_invalido(client, db_session, cenario):
    empresa, user, _, _ = cenario
    token_leitura, _ = _criar_chave(db_session, empresa, user, scopes=["disparos:ler"])
    assert _preparar(client, token_leitura)["isError"]
    _, _, token, _ = cenario
    resultado = _chamar(client, token, "preparar_disparo", {"nome_template": "promo_mcp"})
    assert resultado["isError"] and "telefones" in resultado["content"][0]["text"]
    resultado = _chamar(client, token, "preparar_disparo", {"nome_template": "nao_existe", "telefones": [{"telefone": "5511911110001"}]})
    assert resultado["isError"] and "não encontrado" in resultado["content"][0]["text"]


def test_aprovacao_humana_enfileira_e_rejeicao(client, db_session, cenario):
    empresa, user, token, _ = cenario
    rascunho_id = _conteudo(_preparar(client, token))["rascunho_id"]
    headers = _headers(user, empresa)

    lista = client.get("/api/api-keys/mcp/dispatches", headers=headers)
    assert lista.status_code == 200, lista.text
    assert lista.json()[0]["rascunho_id"] == rascunho_id
    assert lista.json()[0]["amostras"][0]["telefone"] == "5511911110001"  # painel vê o telefone completo
    assert client.get("/api/api-keys/mcp/dispatches/pending-count", headers=headers).json() == {"pending": 1}

    # Chave de API não aprova (nem a REST legada)
    assert client.post(f"/api/api-keys/mcp/dispatches/{rascunho_id}/approve",
                       headers={"Authorization": f"Bearer {token}", "X-Client-ID": str(empresa.id)}).status_code in (401, 403)

    res = client.post(f"/api/api-keys/mcp/dispatches/{rascunho_id}/approve", headers=headers)
    assert res.status_code == 200, res.text
    disparo = db_session.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.client_id == empresa.id).one()
    assert disparo.status == "queued" and disparo.is_bulk
    assert disparo.total_contacts == 2
    assert disparo.template_components == [{"type": "body", "parameters": [{"type": "text", "text": "{{primeiro_nome}}"}]}]
    assert {c["phone"] for c in disparo.contacts_list} == {"5511911110001", "5511911110002"}
    assert client.post(f"/api/api-keys/mcp/dispatches/{rascunho_id}/approve", headers=headers).status_code == 400

    # Rejeição de outro rascunho
    outro = _conteudo(_preparar(client, token))["rascunho_id"]
    res = client.post(f"/api/api-keys/mcp/dispatches/{outro}/reject", json={"reason": "Público errado"}, headers=headers)
    assert res.status_code == 200 and res.json()["status"] == "rejected"


def test_confirmacao_automatica_desligada_e_codigo(client, db_session, cenario):
    empresa, user, token, chave = cenario
    dados = _conteudo(_preparar(client, token))
    resultado = _chamar(client, token, "confirmar_disparo", {"rascunho_id": dados["rascunho_id"], "codigo": "qualquer123"})
    assert resultado["isError"] and "desligada" in resultado["content"][0]["text"]

    # Liga a opção B pelo painel (exige teto)
    headers = _headers(user, empresa)
    assert client.patch(f"/api/api-keys/{chave.id}/dispatch-settings", json={"auto_confirm": True}, headers=headers).status_code == 400
    res = client.patch(f"/api/api-keys/{chave.id}/dispatch-settings", json={"auto_confirm": True, "max_contacts": 5}, headers=headers)
    assert res.status_code == 200 and res.json()["dispatch_auto_confirm"] is True
    # Chave não pode ligar a própria confirmação automática
    assert client.patch(f"/api/api-keys/{chave.id}/dispatch-settings", json={"auto_confirm": True, "max_contacts": 500},
                        headers={"Authorization": f"Bearer {token}", "X-Client-ID": str(empresa.id)}).status_code in (401, 403)

    dados = _conteudo(_preparar(client, token))
    codigo = dados["codigo_confirmacao"]
    errado = _chamar(client, token, "confirmar_disparo", {"rascunho_id": dados["rascunho_id"], "codigo": codigo + "x"})
    assert errado["isError"] and "inválido" in errado["content"][0]["text"]

    ok = _chamar(client, token, "confirmar_disparo", {"rascunho_id": dados["rascunho_id"], "codigo": codigo})
    assert not ok["isError"], ok
    disparo_id = _conteudo(ok)["disparo_id"]
    disparo = db_session.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.id == disparo_id).one()
    assert disparo.status == "queued"
    rascunho = db_session.query(models.McpDispatchDraft).filter(models.McpDispatchDraft.id == dados["rascunho_id"]).one()
    assert rascunho.decided_via == "chave" and rascunho.confirmation_hash is None

    # Código é de uso único
    de_novo = _chamar(client, token, "confirmar_disparo", {"rascunho_id": dados["rascunho_id"], "codigo": codigo})
    assert de_novo["isError"]


def test_confirmacao_acima_do_teto_expirado_e_outra_chave(client, db_session, cenario):
    empresa, user, token, chave = cenario
    chave.dispatch_auto_confirm = True
    chave.dispatch_max_contacts = 1
    db_session.commit()

    dados = _conteudo(_preparar(client, token))
    acima = _chamar(client, token, "confirmar_disparo", {"rascunho_id": dados["rascunho_id"], "codigo": dados["codigo_confirmacao"]})
    assert acima["isError"] and "teto" in acima["content"][0]["text"]

    # Outra chave da mesma empresa (com opção B) não confirma rascunho alheio
    token2, chave2 = _criar_chave(db_session, empresa, user, scopes=["disparos:criar"])
    chave2.dispatch_auto_confirm = True
    chave2.dispatch_max_contacts = 100
    db_session.commit()
    alheio = _chamar(client, token2, "confirmar_disparo", {"rascunho_id": dados["rascunho_id"], "codigo": dados["codigo_confirmacao"]})
    assert alheio["isError"] and "outra chave" in alheio["content"][0]["text"]

    # Rascunho expirado
    chave.dispatch_max_contacts = 100
    rascunho = db_session.query(models.McpDispatchDraft).filter(models.McpDispatchDraft.id == dados["rascunho_id"]).one()
    rascunho.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()
    vencido = _chamar(client, token, "confirmar_disparo", {"rascunho_id": dados["rascunho_id"], "codigo": dados["codigo_confirmacao"]})
    assert vencido["isError"] and "expirou" in vencido["content"][0]["text"]
    assert db_session.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.client_id == empresa.id).count() == 0


def test_teto_diario(client, db_session, cenario):
    _, _, token, chave = cenario
    chave.dispatch_auto_confirm = True
    chave.dispatch_max_contacts = 10
    chave.dispatch_daily_max_contacts = 3
    db_session.commit()
    primeiro = _conteudo(_preparar(client, token))
    assert not _chamar(client, token, "confirmar_disparo", {"rascunho_id": primeiro["rascunho_id"], "codigo": primeiro["codigo_confirmacao"]})["isError"]
    segundo = _conteudo(_preparar(client, token))
    res = _chamar(client, token, "confirmar_disparo", {"rascunho_id": segundo["rascunho_id"], "codigo": segundo["codigo_confirmacao"]})
    assert res["isError"] and "24h" in res["content"][0]["text"]


def test_cancelar_rascunho_e_disparo_na_fila(client, db_session, cenario):
    empresa, user, token, _ = cenario
    rascunho_id = _conteudo(_preparar(client, token))["rascunho_id"]
    res = _conteudo(_chamar(client, token, "cancelar_disparo", {"rascunho_id": rascunho_id}))
    assert res["resultado"] == "rascunho_cancelado"

    outro = _conteudo(_preparar(client, token))["rascunho_id"]
    assert client.post(f"/api/api-keys/mcp/dispatches/{outro}/approve", headers=_headers(user, empresa)).status_code == 200
    res = _conteudo(_chamar(client, token, "cancelar_disparo", {"rascunho_id": outro}))
    assert res["resultado"] == "disparo_cancelled"
    disparo = db_session.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.id == res["disparo_id"]).one()
    assert disparo.status == "cancelled"


def test_isolamento_entre_empresas(client, db_session, cenario):
    empresa_a, _, token_a, _ = cenario
    empresa_b, user_b = _criar_empresa_e_usuario(db_session, nome="Empresa B")
    rascunho_id = _conteudo(_preparar(client, token_a))["rascunho_id"]

    token_b, _ = _criar_chave(db_session, empresa_b, user_b, scopes=["disparos:criar", "disparos:ler"])
    assert _chamar(client, token_b, "cancelar_disparo", {"rascunho_id": rascunho_id})["isError"]
    assert _conteudo(_chamar(client, token_b, "listar_rascunhos_disparo"))["itens"] == []
    assert client.post(f"/api/api-keys/mcp/dispatches/{rascunho_id}/approve", headers=_headers(user_b, empresa_b)).status_code == 404
    # Template de outra empresa não é encontrado
    assert _preparar(client, token_b)["isError"]


def test_publico_por_etiquetas(client, db_session, cenario):
    empresa, _, token, _ = cenario
    db_session.add_all([
        models.WebhookLead(client_id=empresa.id, name="Carla Lima", phone="5511922220001", tags="clientes,vip", email="c@x.com"),
        models.WebhookLead(client_id=empresa.id, name="Davi", phone="5511922220002", tags="clientes"),
        models.WebhookLead(client_id=empresa.id, name="Eva", phone="5511922220003", tags="clientes,descadastro"),
        models.WebhookLead(client_id=empresa.id, name="Fora", phone="5511922220004", tags="outros"),
    ])
    db_session.commit()
    resultado = _chamar(client, token, "preparar_disparo", {
        "nome_template": "promo_mcp", "etiquetas": ["clientes"], "excluir_etiquetas": ["descadastro"],
        "variaveis": ["{{nome}}"],
    })
    assert not resultado["isError"], resultado
    dados = _conteudo(resultado)
    assert dados["total_contatos"] == 2
    assert dados["excluidos"]["etiqueta_excluida"] == 1
    assert any(a["mensagem"].startswith("Olá Carla Lima") or a["mensagem"].startswith("Olá Davi") for a in dados["amostras"])


def test_usuario_sem_acesso_ao_disparo_em_massa(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session, role="user")
    _template(db_session, empresa)
    token, _ = _criar_chave(db_session, empresa, user, scopes=["disparos:criar"])
    resultado = _preparar(client, token)
    assert resultado["isError"] and "Disparo em Massa" in resultado["content"][0]["text"]
