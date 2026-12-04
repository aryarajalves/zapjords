"""
Testes dos links de download de mídia do servidor MCP: token assinado por
mídia/empresa com validade, aceito pelo proxy /api/chat/media e anexado às
mensagens retornadas pelas ferramentas de conversa.
"""
import time

import pytest

import models

pytest.importorskip("mcp")

from services.mcp_servidor.links_midia import (  # noqa: E402
    gerar_token_download, validar_token_download, link_download, anexar_links,
)
from tests_unit.test_mcp_server import (  # noqa: E402
    _criar_empresa_e_usuario, _criar_chave, _chamar, _conteudo, _limpar_rate_limit,  # noqa: F401
)


def test_token_assinado_vale_so_para_a_midia_e_empresa():
    token, expira = gerar_token_download("123456", 7)
    assert token.startswith("mcpdl.")
    assert expira > time.time()
    assert validar_token_download(token, "123456", 7) is True
    assert validar_token_download(token, "999999", 7) is False
    assert validar_token_download(token, "123456", 8) is False
    assert validar_token_download(token + "0", "123456", 7) is False
    assert validar_token_download("mcpdl.lixo", "123456", 7) is False
    # Expirado
    assert validar_token_download(token, "123456", 7, agora=expira + 1) is False


def test_link_download_por_tipo_de_media_url(monkeypatch):
    monkeypatch.setenv("WEBHOOK_BASE_URL", "https://zap.exemplo.com")
    info = link_download("media_id:abc123", 5)
    assert info["link"].startswith("https://zap.exemplo.com/api/chat/media/abc123?client_id=5&token=mcpdl.")
    assert info["expira_em"]
    assert "zv_live_" not in info["link"]
    assert link_download("https://cdn.exemplo.com/video.mp4", 5) == {"link": "https://cdn.exemplo.com/video.mp4", "expira_em": None}
    assert link_download("/static/uploads/a.pdf", 5)["link"] == "https://zap.exemplo.com/static/uploads/a.pdf"
    assert link_download(None, 5) is None
    itens = anexar_links([{"media_url": "media_id:1"}, {"media_url": None}], 5)
    assert "link_midia" in itens[0] and "link_midia" not in itens[1]


def test_vite_api_url_com_sufixo_api_nao_duplica(monkeypatch):
    monkeypatch.delenv("WEBHOOK_BASE_URL", raising=False)
    monkeypatch.setenv("VITE_API_URL", "https://zap.exemplo.com/api")
    assert link_download("media_id:9", 1)["link"].startswith("https://zap.exemplo.com/api/chat/media/9?")


def test_proxy_aceita_token_assinado_e_recusa_adulterado(client, db_session):
    token, _ = gerar_token_download("777", 42)
    # Token válido passa da autenticação (falha depois por falta de token da Meta: 400)
    assert client.get(f"/api/chat/media/777?client_id=42&token={token}").status_code == 400
    assert client.get(f"/api/chat/media/778?client_id=42&token={token}").status_code == 401
    assert client.get(f"/api/chat/media/777?client_id=43&token={token}").status_code == 401
    assert client.get(f"/api/chat/media/777?client_id=42&token={token[:-2]}xx").status_code == 401


def test_ver_conversa_e_listar_midias_trazem_link(client, db_session, monkeypatch):
    monkeypatch.setenv("WEBHOOK_BASE_URL", "https://zap.exemplo.com")
    empresa, user = _criar_empresa_e_usuario(db_session)
    convo = models.ChatConversation(client_id=empresa.id, phone="5511933334444", contact_name="Lead Vídeo", status="open")
    db_session.add(convo)
    db_session.commit()
    db_session.refresh(convo)
    db_session.add(models.ChatMessage(conversation_id=convo.id, sender_type="contact", content="olha o vídeo",
                                      message_type="video", media_url="media_id:55501"))
    db_session.add(models.ChatMessage(conversation_id=convo.id, sender_type="agent", content="segue o pdf",
                                      message_type="document", media_url="https://cdn.exemplo.com/aula.pdf"))
    db_session.commit()

    token, _ = _criar_chave(db_session, empresa, user, scopes=["conversas:ler"])
    resultado = _chamar(client, token, "ver_conversa", {"conversa_id": convo.id})
    assert not resultado["isError"], resultado
    mensagens = _conteudo(resultado)["mensagens"]
    video = next(m for m in mensagens if m.get("media_url") == "media_id:55501")
    assert video["link_midia"].startswith(f"https://zap.exemplo.com/api/chat/media/55501?client_id={empresa.id}&token=mcpdl.")
    pdf = next(m for m in mensagens if m.get("media_url", "").endswith("aula.pdf"))
    assert pdf["link_midia"] == "https://cdn.exemplo.com/aula.pdf"

    resultado = _chamar(client, token, "listar_midias_conversa", {"conversa_id": convo.id, "tipo": "media"})
    assert not resultado["isError"], resultado
    itens = _conteudo(resultado)["itens"]
    assert any(i.get("link_midia", "").startswith("https://zap.exemplo.com/api/chat/media/55501") for i in itens)
