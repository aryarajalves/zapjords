"""
Validação centralizada das chaves de API (zv_live_...).

Usada pela API REST (core/deps.py, rotas públicas) e pelo servidor MCP.
Regras:
  - A chave precisa existir, estar ativa e não ter expirado.
  - Chaves com escopos MCP são exclusivas do servidor MCP (não acessam a API REST).
  - O campo last_used_at é atualizado com no máximo uma escrita por minuto.
"""
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from core.logger import setup_logger
from core.mcp_scopes import chave_tem_escopo_mcp

logger = setup_logger("api_key_auth")

API_KEY_PREFIX = "zv_live_"

# Intervalo mínimo entre duas atualizações de last_used_at (evita escrita a cada requisição)
LAST_USED_THROTTLE = timedelta(seconds=60)


class ApiKeyInvalida(Exception):
    """Erro de validação de chave. 'motivo' é seguro para devolver ao chamador."""

    def __init__(self, motivo: str, status_code: int = 401):
        super().__init__(motivo)
        self.motivo = motivo
        self.status_code = status_code


def hash_api_key(raw_token: str) -> str:
    """Calcula o hash SHA-256 usado para armazenar/consultar a chave."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _como_utc(valor: Optional[datetime]) -> Optional[datetime]:
    """Garante datetime com fuso (SQLite devolve datetimes sem tzinfo)."""
    if valor is None:
        return None
    if valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor


def chave_expirada(api_key, agora: Optional[datetime] = None) -> bool:
    """Retorna True se a chave possui expires_at no passado."""
    expira = _como_utc(getattr(api_key, "expires_at", None))
    if not expira:
        return False
    return expira <= (agora or datetime.now(timezone.utc))


def chave_e_mcp(api_key) -> bool:
    """Chave criada para o servidor MCP (possui escopos MCP)."""
    return chave_tem_escopo_mcp(getattr(api_key, "scopes", None))


def registrar_ultimo_uso(db: Session, api_key) -> None:
    """Atualiza last_used_at respeitando o intervalo mínimo entre escritas."""
    agora = datetime.now(timezone.utc)
    ultimo = _como_utc(getattr(api_key, "last_used_at", None))
    if ultimo and (agora - ultimo) < LAST_USED_THROTTLE:
        return
    try:
        api_key.last_used_at = agora
        db.commit()
    except Exception as e:
        db.rollback()
        logger.warning(f"⚠️ [API_KEY] Falha ao atualizar last_used_at da chave {getattr(api_key, 'id', '?')}: {e}")


def validar_api_key(
    db: Session,
    raw_token: Optional[str],
    contexto: str = "rest",
    atualizar_uso: bool = True,
):
    """
    Valida a chave e retorna o registro ApiKey.

    contexto:
      - "rest": API REST. Rejeita chaves exclusivas do MCP.
      - "mcp":  Servidor MCP. Exige ao menos um escopo MCP.
    Lança ApiKeyInvalida com motivo genérico em caso de falha.
    """
    import models

    token = (raw_token or "").strip()
    if not token or not token.startswith(API_KEY_PREFIX):
        raise ApiKeyInvalida("Chave de API ausente ou em formato inválido.")

    api_key = db.query(models.ApiKey).filter(
        models.ApiKey.token_hash == hash_api_key(token),
        models.ApiKey.is_active == True,
    ).first()

    if not api_key:
        raise ApiKeyInvalida("Chave de API inválida ou revogada.")

    if chave_expirada(api_key):
        logger.warning(f"⛔ [API_KEY] Chave {api_key.id} expirada (cliente {api_key.client_id})")
        raise ApiKeyInvalida("Chave de API expirada.")

    e_mcp = chave_e_mcp(api_key)
    if contexto == "mcp" and not e_mcp:
        raise ApiKeyInvalida("Esta chave não possui escopos do servidor MCP.", status_code=403)
    if contexto == "rest" and e_mcp:
        raise ApiKeyInvalida("Esta chave é exclusiva do servidor MCP e não acessa a API REST.", status_code=403)

    if atualizar_uso:
        registrar_ultimo_uso(db, api_key)

    return api_key


def exigir_sessao_de_usuario(request: Request) -> None:
    """
    Dependência FastAPI: recusa chamadas autenticadas por chave de API (zv_live_).
    Usada em ações que só um usuário logado pode fazer (aprovar disparos criados via
    MCP, ligar a confirmação automática), para que nenhuma chave aprove a si mesma.
    """
    auth = request.headers.get("authorization") or ""
    token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    if token.startswith("zv_live_") or request.headers.get("x-api-key"):
        raise HTTPException(status_code=403, detail="Esta ação exige login de usuário no ZapVoice (chaves de API não são aceitas).")
