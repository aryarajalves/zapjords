"""
Autenticação das requisições ao servidor MCP.

Somente chaves de API (Authorization: Bearer zv_live_... ou X-API-Key) com
escopos MCP são aceitas. O client_id SEMPRE vem da chave (multi-tenant):
nenhuma ferramenta aceita client_id do chamador.
"""
from dataclasses import dataclass, field
from typing import List, Mapping, Optional

from sqlalchemy.orm import Session

from core.api_key_auth import validar_api_key, ApiKeyInvalida
from core.logger import setup_logger

logger = setup_logger("mcp_auth")


@dataclass
class McpAuth:
    """Identidade resolvida de uma chamada MCP (sem objetos ORM, segura entre sessões)."""
    key_id: int
    client_id: int
    user_id: int
    escopos: List[str] = field(default_factory=list)
    ip: Optional[str] = None
    # Identificador estável e não sensível da chave (usado no rate limit)
    chave_ref: str = ""


def extrair_token(headers: Mapping[str, str]) -> Optional[str]:
    """Lê a chave do header Authorization (Bearer) ou X-API-Key."""
    auth = headers.get("authorization") or headers.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return (headers.get("x-api-key") or headers.get("X-API-Key") or "").strip() or None


def extrair_ip(headers: Mapping[str, str], cliente: Optional[tuple]) -> Optional[str]:
    """IP real do chamador (considera X-Forwarded-For do proxy reverso)."""
    encaminhado = headers.get("x-forwarded-for") or headers.get("X-Forwarded-For")
    if encaminhado:
        return encaminhado.split(",")[0].strip()[:64]
    if cliente:
        return str(cliente[0])[:64]
    return None


def usuario_tem_acesso_ao_cliente(user, client_id: int) -> bool:
    """Garante que o criador da chave ainda tem acesso à empresa da chave."""
    if user.role == "super_admin":
        return True
    permitidos = {c.id for c in (user.accessible_clients or [])}
    if getattr(user, "client_id", None):
        permitidos.add(user.client_id)
    return client_id in permitidos


def autenticar(db: Session, token: Optional[str], ip: Optional[str] = None) -> McpAuth:
    """
    Valida a chave para o contexto MCP e retorna a identidade.
    Lança ApiKeyInvalida (status 401/403) com motivo seguro para o chamador.
    """
    import models

    api_key = validar_api_key(db, token, contexto="mcp")

    user = db.query(models.User).filter(models.User.id == api_key.user_id).first()
    if not user or not user.is_active:
        logger.warning(f"⛔ [MCP_AUTH] Criador da chave {api_key.id} inativo ou inexistente")
        raise ApiKeyInvalida("Usuário dono da chave está inativo.")

    if not usuario_tem_acesso_ao_cliente(user, api_key.client_id):
        logger.warning(f"⛔ [MCP_AUTH] Usuário {user.id} perdeu acesso ao cliente {api_key.client_id} (chave {api_key.id})")
        raise ApiKeyInvalida("O dono da chave não tem mais acesso a esta empresa.", status_code=403)

    return McpAuth(
        key_id=api_key.id,
        client_id=api_key.client_id,
        user_id=user.id,
        escopos=list(api_key.scopes or []),
        ip=ip,
        chave_ref=(api_key.token_hash or "")[:32],
    )
