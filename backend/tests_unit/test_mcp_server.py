"""
Testes do servidor MCP do ZapVoice (/mcp): autenticação por chave, escopos,
expiração, rate limit por chave, isolamento de client_id e ferramentas principais.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import pytest

import models
from core.security import get_password_hash, create_access_token

pytest.importorskip("mcp")

PROTOCOLO = "2025-06-18"


# ── Helpers ──────────────────────────────────────────────────────────────────

def _criar_empresa_e_usuario(db, nome="Empresa MCP", email=None, role="admin"):
    empresa = models.Client(name=nome, is_active=True)
    db.add(empresa)
    db.commit()
    db.refresh(empresa)
    user = models.User(
        email=email or f"mcp_{secrets.token_hex(4)}@zapvoice.com.br",
        hashed_password=get_password_hash("Senha@Forte123"),
        role=role,
        is_active=True,
        client_id=empresa.id,
    )
    user.accessible_clients.append(empresa)
    db.add(user)
    db.commit()
    db.refresh(user)
    return empresa, user


def _criar_chave(db, empresa, user, scopes=None, expires_at=None, ativa=True):
    token = f"zv_live_{secrets.token_hex(32)}"
    chave = models.ApiKey(
        client_id=empresa.id,
        user_id=user.id,
        name="Chave de teste",
        token_prefix=token[:13],
        token_hash=hashlib.sha256(token.encode("utf-8")).hexdigest(),
        is_active=ativa,
        scopes=scopes,
        expires_at=expires_at,
    )
    db.add(chave)
    db.commit()
    db.refresh(chave)
    return token, chave


def _mcp(client, token, metodo, params=None, id_req=1):
    headers = {"Accept": "application/json, text/event-stream", "mcp-protocol-version": PROTOCOLO}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    corpo = {"jsonrpc": "2.0", "id": id_req, "method": metodo, "params": params or {}}
    return client.post("/mcp", json=corpo, headers=headers)


def _chamar(client, token, ferramenta, argumentos=None):
    """Chama uma ferramenta e devolve o 'result' do JSON-RPC."""
    resposta = _mcp(client, token, "tools/call", {"name": ferramenta, "arguments": argumentos or {}})
    assert resposta.status_code == 200, resposta.text
    return resposta.json()["result"]


def _conteudo(resultado):
    import json
    texto = resultado["content"][0]["text"]
    try:
        return json.loads(texto)
    except ValueError:
        return texto


@pytest.fixture(autouse=True)
def _limpar_rate_limit():
    from services.mcp_servidor import rate_limit
    rate_limit.resetar()
    yield
    rate_limit.resetar()


# ── Autenticação ─────────────────────────────────────────────────────────────

def test_mcp_sem_chave_e_rejeitado(client, db_session):
    resposta = _mcp(client, None, "tools/list")
    assert resposta.status_code == 401
    assert "www-authenticate" in {k.lower() for k in resposta.headers.keys()}


def test_mcp_rejeita_jwt_e_chave_legada(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    jwt = create_access_token(data={"sub": user.email})
    assert _mcp(client, jwt, "tools/list").status_code == 401

    token_legado, _ = _criar_chave(db_session, empresa, user, scopes=None)
    resposta = _mcp(client, token_legado, "tools/list")
    assert resposta.status_code == 403
    assert "escopos" in resposta.json()["detail"]


def test_mcp_chave_expirada_e_revogada(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    passado = datetime.now(timezone.utc) - timedelta(minutes=1)
    token_exp, _ = _criar_chave(db_session, empresa, user, scopes=["templates:ler"], expires_at=passado)
    resposta = _mcp(client, token_exp, "tools/list")
    assert resposta.status_code == 401
    assert "expirada" in resposta.json()["detail"]

    token_rev, _ = _criar_chave(db_session, empresa, user, scopes=["templates:ler"], ativa=False)
    assert _mcp(client, token_rev, "tools/list").status_code == 401


def test_rest_rejeita_chave_expirada_e_chave_exclusiva_mcp(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    headers = {"X-Client-ID": str(empresa.id)}

    passado = datetime.now(timezone.utc) - timedelta(days=1)
    token_exp, _ = _criar_chave(db_session, empresa, user, scopes=None, expires_at=passado)
    res = client.get("/api/api-keys", headers={**headers, "Authorization": f"Bearer {token_exp}"})
    assert res.status_code == 401

    token_mcp, _ = _criar_chave(db_session, empresa, user, scopes=["contatos:ler"])
    res = client.get("/api/api-keys", headers={**headers, "Authorization": f"Bearer {token_mcp}"})
    assert res.status_code == 403

    token_ok, chave_ok = _criar_chave(db_session, empresa, user, scopes=None)
    res = client.get("/api/api-keys", headers={**headers, "Authorization": f"Bearer {token_ok}"})
    assert res.status_code == 200
    db_session.refresh(chave_ok)
    assert chave_ok.last_used_at is not None


def test_mcp_lista_ferramentas(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    token, _ = _criar_chave(db_session, empresa, user, scopes=["templates:ler"])
    resposta = _mcp(client, token, "tools/list")
    assert resposta.status_code == 200
    nomes = {t["name"] for t in resposta.json()["result"]["tools"]}
    for esperado in ("listar_conversas", "consultar_contato_por_telefone", "historico_disparo_completo",
                     "criar_funil_simplificado", "criar_webhook", "saude_waba", "listar_negocios_crm"):
        assert esperado in nomes
    # Nenhuma ferramenta aceita client_id do chamador
    for ferramenta in resposta.json()["result"]["tools"]:
        assert "client_id" not in ferramenta["inputSchema"].get("properties", {})


# ── Escopos, uso e rate limit ────────────────────────────────────────────────

def test_escopo_negado_e_registro_de_uso(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    token, chave = _criar_chave(db_session, empresa, user, scopes=["templates:ler"])

    resultado = _chamar(client, token, "listar_bloqueados")
    assert resultado["isError"] is True
    assert "bloqueados:ler" in _conteudo(resultado)

    logs = db_session.query(models.ApiKeyUsageLog).filter(models.ApiKeyUsageLog.api_key_id == chave.id).all()
    assert len(logs) == 1
    assert logs[0].tool == "listar_bloqueados"
    assert logs[0].success is False
    assert logs[0].client_id == empresa.id


def test_rate_limit_por_chave(client, db_session, monkeypatch):
    monkeypatch.setenv("MCP_RATE_LIMIT_READ", "2/minute")
    empresa, user = _criar_empresa_e_usuario(db_session)
    token_a, _ = _criar_chave(db_session, empresa, user, scopes=["bloqueados:ler"])
    token_b, _ = _criar_chave(db_session, empresa, user, scopes=["bloqueados:ler"])

    assert _chamar(client, token_a, "listar_bloqueados")["isError"] is False
    assert _chamar(client, token_a, "listar_bloqueados")["isError"] is False
    bloqueado = _chamar(client, token_a, "listar_bloqueados")
    assert bloqueado["isError"] is True
    assert "Limite" in _conteudo(bloqueado)

    # Outra chave tem contador próprio
    assert _chamar(client, token_b, "listar_bloqueados")["isError"] is False


def test_rate_limit_key_usa_hash_da_api_key():
    from types import SimpleNamespace
    from core.security import get_rate_limit_key

    token = "zv_live_" + "a" * 64
    req = SimpleNamespace(headers={"X-API-Key": token}, client=SimpleNamespace(host="10.0.0.1"))
    chave = get_rate_limit_key(req)
    assert chave.startswith("apikey:")
    assert token not in chave


# ── Isolamento multi-tenant ──────────────────────────────────────────────────

def test_isolamento_de_client_id(client, db_session):
    empresa_a, user_a = _criar_empresa_e_usuario(db_session, nome="Empresa A")
    empresa_b, _ = _criar_empresa_e_usuario(db_session, nome="Empresa B")
    db_session.add(models.BlockedContact(client_id=empresa_a.id, phone="5511911110000", name="Contato A"))
    db_session.add(models.BlockedContact(client_id=empresa_b.id, phone="5521922220000", name="Contato B"))
    db_session.commit()

    token, _ = _criar_chave(db_session, empresa_a, user_a, scopes=["bloqueados:ler"])
    resultado = _chamar(client, token, "listar_bloqueados", {"client_id": empresa_b.id})
    if not resultado["isError"]:
        telefones = {item["phone"] for item in _conteudo(resultado)["items"]}
        assert "5521922220000" not in telefones
        assert "5511911110000" in telefones

    resultado = _chamar(client, token, "listar_bloqueados")
    telefones = {item["phone"] for item in _conteudo(resultado)["items"]}
    assert telefones == {"5511911110000"}


def test_chave_de_usuario_sem_acesso_a_empresa(client, db_session):
    empresa_a, _ = _criar_empresa_e_usuario(db_session, nome="Empresa X")
    _, user_b = _criar_empresa_e_usuario(db_session, nome="Empresa Y", role="user")
    token, _ = _criar_chave(db_session, empresa_a, user_b, scopes=["bloqueados:ler"])
    assert _mcp(client, token, "tools/list").status_code == 403


# ── Ferramentas ──────────────────────────────────────────────────────────────

def test_consultar_contato_por_telefone(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    telefone = "5511987654321"
    db_session.add(models.WebhookLead(client_id=empresa.id, name="Maria", phone=telefone, tags="vip,cliente"))
    db_session.add(models.BlockedContact(client_id=empresa.id, phone=telefone, name="Maria"))
    db_session.add(models.RestingContact(
        client_id=empresa.id, phone=telefone, name="Maria", reason="pausa",
        expires_at=datetime.utcnow() + timedelta(days=2),
    ))
    db_session.add(models.ContactWindow(
        client_id=empresa.id, phone=telefone, last_interaction_at=datetime.now(timezone.utc) - timedelta(hours=1),
    ))
    db_session.commit()

    token, _ = _criar_chave(db_session, empresa, user, scopes=["contatos:ler"])
    resultado = _chamar(client, token, "consultar_contato_por_telefone", {"telefone": telefone})
    assert resultado["isError"] is False, resultado
    dados = _conteudo(resultado)
    assert dados["encontrado"] is True
    assert dados["contato"]["nome"] == "Maria"
    assert set(dados["etiquetas"]) == {"vip", "cliente"}
    assert dados["bloqueado"] is True
    assert dados["em_repouso"] is True
    assert dados["janela_24h_aberta"] is True


def test_historico_disparo_completo(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    link_midia = "https://cdn.exemplo.com/banner.png"
    db_session.add(models.WhatsAppTemplateCache(
        id=987654, client_id=empresa.id, name="promo_dezembro", language="pt_BR", category="MARKETING",
        components=[
            {"type": "HEADER", "format": "IMAGE", "example": {"header_handle": ["https://scontent.exemplo/x.png"]}},
            {"type": "BODY", "text": "Olá {{1}}, oferta especial!"},
            {"type": "BUTTONS", "buttons": [{"type": "QUICK_REPLY", "text": "Quero"}, {"type": "URL", "text": "Site", "url": "https://loja.com"}]},
        ],
    ))
    disparo = models.ScheduledTrigger(
        client_id=empresa.id, status="completed", is_bulk=True, template_name="promo_dezembro",
        template_language="pt_BR", total_contacts=3, total_sent=2, total_failed=1, total_cost=0.5,
        template_components=[
            {"type": "header", "parameters": [{"type": "image", "image": {"link": link_midia}}]},
            {"type": "body", "parameters": [{"type": "text", "text": "Maria"}]},
        ],
        contacts_list=["5511900000001", "5511900000002", "5511900000003"],
    )
    db_session.add(disparo)
    db_session.commit()
    db_session.add(models.MessageStatus(
        trigger_id=disparo.id, message_id="wamid.falha1", phone_number="5511900000003",
        status="failed", failure_reason="Número inválido",
    ))
    db_session.commit()

    token, _ = _criar_chave(db_session, empresa, user, scopes=["disparos:ler"])
    resultado = _chamar(client, token, "historico_disparo_completo", {"disparo_id": disparo.id})
    assert resultado["isError"] is False, resultado
    dados = _conteudo(resultado)
    assert dados["template"]["nome"] == "promo_dezembro"
    assert dados["template"]["estrutura"]["corpo"].startswith("Olá")
    assert dados["template"]["estrutura"]["cabecalho"]["tipo"] == "IMAGE"
    assert [b["texto"] for b in dados["template"]["estrutura"]["botoes"]] == ["Quero", "Site"]
    assert dados["envio"]["parametros_template"]["midia_cabecalho"]["link"] == link_midia
    assert dados["principais_motivos_de_falha"][0]["motivo"] == "Número inválido"
    # Lista de contatos não é devolvida (só a contagem)
    assert "contacts_list" not in dados["disparo"]
    assert dados["disparo"]["contacts_list_total"] == 3


def test_historico_disparo_de_outra_empresa_nao_aparece(client, db_session):
    empresa_a, user_a = _criar_empresa_e_usuario(db_session, nome="Empresa Disparo A")
    empresa_b, _ = _criar_empresa_e_usuario(db_session, nome="Empresa Disparo B")
    disparo_b = models.ScheduledTrigger(client_id=empresa_b.id, status="completed", template_name="x")
    db_session.add(disparo_b)
    db_session.commit()

    token, _ = _criar_chave(db_session, empresa_a, user_a, scopes=["disparos:ler"])
    resultado = _chamar(client, token, "historico_disparo_completo", {"disparo_id": disparo_b.id})
    assert resultado["isError"] is True
    assert "404" in _conteudo(resultado)


def test_criar_funil_simplificado_via_mcp(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    token, _ = _criar_chave(db_session, empresa, user, scopes=["funis:criar", "funis:ler"])
    passos = [
        {"tipo": "mensagem", "texto": "Oi! Tudo bem?"},
        {"tipo": "espera", "quantidade": 5, "unidade": "minutes"},
        {"tipo": "botoes", "texto": "Quer saber mais?", "botoes": [
            {"texto": "Sim", "passos": [{"tipo": "midia", "url": "https://cdn.exemplo.com/a.pdf", "tipo_midia": "document"}]},
            {"texto": "Não", "passos": [{"tipo": "mensagem", "texto": "Tudo bem, até mais!"}]},
        ]},
    ]
    resultado = _chamar(client, token, "criar_funil_simplificado", {"nome": "Funil MCP", "passos": passos})
    assert resultado["isError"] is False, resultado
    dados = _conteudo(resultado)
    assert dados["total_passos"] == 5

    funil = db_session.query(models.Funnel).filter(models.Funnel.client_id == empresa.id, models.Funnel.name == "Funil MCP").first()
    assert funil is not None
    assert funil.trigger_phrase is None
    assert funil.trigger_on_new_conversation is False
    assert funil.is_trigger_active is False
    handles = {e.get("sourceHandle") for e in funil.steps["edges"]}
    assert {"button_0", "button_1"} <= handles


# ── Gestão de chaves MCP pela API REST ───────────────────────────────────────

def test_api_keys_mcp_crud(client, db_session):
    empresa, user = _criar_empresa_e_usuario(db_session)
    headers = {"Authorization": f"Bearer {create_access_token(data={'sub': user.email})}", "X-Client-ID": str(empresa.id)}

    res = client.post("/api/api-keys", json={"name": "Inválida", "scopes": ["nao:existe"]}, headers=headers)
    assert res.status_code == 400

    res = client.post("/api/api-keys", json={"name": "IA", "scopes": ["contatos:ler", "contatos:ler"], "expires_in_days": 30}, headers=headers)
    assert res.status_code == 200, res.text
    criada = res.json()
    assert criada["scopes"] == ["contatos:ler"]
    assert criada["expires_at"]

    lista = client.get("/api/api-keys?kind=mcp", headers=headers).json()
    assert [k["id"] for k in lista] == [criada["id"]]
    assert "api_key" not in lista[0]

    catalogo = client.get("/api/api-keys/mcp/scopes", headers=headers).json()
    assert any(item["escopo"] == "conversas:ler" and item["sensivel"] for item in catalogo)

    _chamar(client, criada["api_key"], "consultar_contato_por_telefone", {"telefone": "5511999990000"})
    uso = client.get("/api/api-keys/usage", headers=headers).json()
    assert uso and uso[0]["tool"] == "consultar_contato_por_telefone"

    assert client.delete(f"/api/api-keys/{criada['id']}", headers=headers).status_code == 200
    chave = db_session.query(models.ApiKey).filter(models.ApiKey.id == criada["id"]).first()
    assert chave.is_active is False and chave.revoked_at is not None
    assert _mcp(client, criada["api_key"], "tools/list").status_code == 401
