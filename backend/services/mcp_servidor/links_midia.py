"""
Links de download de mídia para o servidor MCP.

Mídias recebidas pelo WhatsApp ficam salvas como "media_id:<id>" (precisam do
token da Meta para baixar). Para o agente externo conseguir baixar só com o link,
geramos uma URL do proxy /api/chat/media/{id} com um token assinado (HMAC),
válido para AQUELA mídia, AQUELA empresa e por tempo limitado. Nenhuma chave de
API ou JWT vai na URL.
"""
import hashlib
import hmac
import os
import time
from typing import Any, Optional, Tuple
from urllib.parse import quote

from . import config

PREFIXO_TOKEN = "mcpdl."
PREFIXO_MEDIA_ID = "media_id:"


def validade_minutos() -> int:
    """Validade do link assinado (MCP_MEDIA_LINK_TTL_MINUTES, padrão 60, máx. 1440)."""
    try:
        valor = int(os.getenv("MCP_MEDIA_LINK_TTL_MINUTES", "60"))
    except ValueError:
        valor = 60
    return max(1, min(valor, 1440))


def _assinatura(media_id: str, client_id: int, expira: int) -> str:
    from core.security import SECRET_KEY
    mensagem = f"mcp-media:{media_id}:{client_id}:{expira}".encode("utf-8")
    return hmac.new(SECRET_KEY.encode("utf-8"), mensagem, hashlib.sha256).hexdigest()


def gerar_token_download(media_id: str, client_id: int, agora: Optional[float] = None) -> Tuple[str, int]:
    """Gera o token assinado e o timestamp de expiração (epoch em segundos)."""
    expira = int((agora or time.time()) + validade_minutos() * 60)
    return f"{PREFIXO_TOKEN}{expira}.{_assinatura(str(media_id), int(client_id), expira)}", expira


def validar_token_download(token: str, media_id: str, client_id: int, agora: Optional[float] = None) -> bool:
    """Confere assinatura (comparação em tempo constante), mídia, empresa e validade."""
    if not token or not token.startswith(PREFIXO_TOKEN):
        return False
    try:
        expira_txt, assinatura = token[len(PREFIXO_TOKEN):].split(".", 1)
        expira = int(expira_txt)
    except (ValueError, AttributeError):
        return False
    if expira < (agora or time.time()):
        return False
    esperado = _assinatura(str(media_id), int(client_id), expira)
    return hmac.compare_digest(esperado, assinatura)


def link_download(media_url: Optional[str], client_id: int) -> Optional[dict]:
    """
    Converte o media_url salvo na mensagem em um link baixável:
    - "media_id:<id>" -> URL assinada do proxy (expira);
    - http(s)://...   -> o próprio link;
    - caminho relativo -> prefixado com a URL pública.
    """
    if not media_url or not isinstance(media_url, str):
        return None
    if media_url.startswith(PREFIXO_MEDIA_ID):
        media_id = media_url[len(PREFIXO_MEDIA_ID):].strip()
        if not media_id:
            return None
        token, expira = gerar_token_download(media_id, client_id)
        url = (
            f"{config.url_publica_base()}/api/chat/media/{quote(media_id, safe='')}"
            f"?client_id={int(client_id)}&token={token}"
        )
        return {"link": url, "expira_em": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(expira))}
    if media_url.startswith(("http://", "https://")):
        return {"link": media_url, "expira_em": None}
    if media_url.startswith("/"):
        return {"link": f"{config.url_publica_base()}{media_url}", "expira_em": None}
    return None


def anexar_links(itens: Any, client_id: int, campo: str = "media_url") -> Any:
    """Adiciona link_midia / link_midia_expira_em em cada item (dict) que tenha mídia."""
    if not isinstance(itens, list):
        return itens
    for item in itens:
        if isinstance(item, dict) and item.get(campo):
            info = link_download(item.get(campo), client_id)
            if info:
                item["link_midia"] = info["link"]
                item["link_midia_expira_em"] = info["expira_em"]
    return itens
