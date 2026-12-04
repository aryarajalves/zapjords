from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import secrets
from datetime import datetime, timezone, timedelta

from core.deps import get_db, get_current_user, get_validated_client_id
from core.logger import setup_logger
from core.api_key_auth import hash_api_key, chave_expirada
from core.mcp_scopes import normalizar_escopos, listar_catalogo, MCP_KEY_MAX_DAYS
import models
from pydantic import BaseModel, Field

logger = setup_logger(__name__)
router = APIRouter(prefix="/api-keys", tags=["API Keys"])

# Schemas Pydantic locais
class ApiKeyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Nome identificador da chave de API")
    # Escopos do servidor MCP. Vazio = chave legada da API REST (sem acesso ao MCP).
    scopes: Optional[List[str]] = Field(None, description="Escopos MCP (ex: ['contatos:ler']). Chaves com escopos são exclusivas do MCP.")
    # Validade em dias (opcional). Sem valor = não expira.
    expires_in_days: Optional[int] = Field(None, ge=1, le=MCP_KEY_MAX_DAYS, description="Validade da chave em dias")

class ApiKeyOut(BaseModel):
    id: int
    name: str
    token_prefix: str
    is_active: bool
    created_at: datetime
    scopes: Optional[List[str]] = None
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    is_expired: bool = False

    class Config:
        from_attributes = True

class ApiKeyCreatedResponse(BaseModel):
    id: int
    name: str
    token_prefix: str
    api_key: str
    created_at: datetime
    scopes: Optional[List[str]] = None
    expires_at: Optional[datetime] = None


def _serializar_chave(key: models.ApiKey) -> ApiKeyOut:
    """Monta a resposta pública da chave (nunca inclui o token cru)."""
    return ApiKeyOut(
        id=key.id,
        name=key.name,
        token_prefix=key.token_prefix,
        is_active=key.is_active,
        created_at=key.created_at,
        scopes=key.scopes or [],
        expires_at=key.expires_at,
        last_used_at=key.last_used_at,
        is_expired=chave_expirada(key),
    )


@router.get("/mcp/scopes", summary="Catálogo de escopos do servidor MCP")
def list_mcp_scopes(current_user: models.User = Depends(get_current_user)):
    """Retorna os escopos disponíveis para chaves do servidor MCP, agrupados no frontend."""
    return listar_catalogo()


@router.post("", response_model=ApiKeyCreatedResponse, summary="Gerar uma nova chave de API")
def create_api_key(
    payload: ApiKeyCreate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Gera uma nova chave de API segura para o cliente ativo.
    A chave gerada será exibida apenas esta vez.
    Se 'scopes' for informado, a chave passa a ser exclusiva do servidor MCP.
    """
    try:
        scopes = normalizar_escopos(payload.scopes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    expires_at = None
    if payload.expires_in_days:
        expires_at = datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days)

    # Gerar token randômico seguro
    raw_token = f"zv_live_{secrets.token_hex(32)}"
    token_prefix = raw_token[:13] # zv_live_ + 5 caracteres
    token_hash = hash_api_key(raw_token)

    try:
        db_key = models.ApiKey(
            client_id=client_id,
            user_id=current_user.id,
            name=payload.name.strip(),
            token_prefix=token_prefix,
            token_hash=token_hash,
            is_active=True,
            scopes=scopes or None,
            expires_at=expires_at,
        )
        db.add(db_key)
        db.commit()
        db.refresh(db_key)

        tipo = "MCP" if scopes else "REST"
        logger.info(f"🔑 [API_KEY_CREATED] Nova chave {tipo} '{payload.name}' gerada pelo usuário {current_user.id} para o cliente {client_id} (escopos: {scopes})")

        return ApiKeyCreatedResponse(
            id=db_key.id,
            name=db_key.name,
            token_prefix=db_key.token_prefix,
            api_key=raw_token,
            created_at=db_key.created_at,
            scopes=scopes,
            expires_at=db_key.expires_at,
        )
    except Exception as e:
        db.rollback()
        logger.error(f"❌ [API_KEY_CREATE_ERROR] Falha ao criar chave de API: {e}")
        raise HTTPException(status_code=500, detail="Erro interno ao gerar a chave de API")


@router.get("", response_model=List[ApiKeyOut], summary="Listar chaves de API do cliente")
def list_api_keys(
    kind: Optional[str] = Query(None, description="Filtrar por tipo: 'mcp' ou 'rest'"),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retorna a lista de chaves de API configuradas para o cliente ativo.
    As chaves cruas nunca são expostas por razões de segurança.
    """
    keys = db.query(models.ApiKey).filter(
        models.ApiKey.client_id == client_id,
        models.ApiKey.is_active == True
    ).order_by(models.ApiKey.created_at.desc()).all()

    if kind == "mcp":
        keys = [k for k in keys if k.scopes]
    elif kind == "rest":
        keys = [k for k in keys if not k.scopes]

    return [_serializar_chave(k) for k in keys]


@router.get("/usage", summary="Registro de uso recente das chaves MCP")
def list_api_key_usage(
    key_id: Optional[int] = Query(None, description="Filtrar por chave"),
    limit: int = Query(50, ge=1, le=200),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Lista as chamadas de ferramentas MCP mais recentes do cliente ativo."""
    query = db.query(models.ApiKeyUsageLog, models.ApiKey.name).join(
        models.ApiKey, models.ApiKey.id == models.ApiKeyUsageLog.api_key_id
    ).filter(models.ApiKeyUsageLog.client_id == client_id)
    if key_id:
        query = query.filter(models.ApiKeyUsageLog.api_key_id == key_id)

    rows = query.order_by(models.ApiKeyUsageLog.created_at.desc(), models.ApiKeyUsageLog.id.desc()).limit(limit).all()
    return [
        {
            "id": log.id,
            "key_id": log.api_key_id,
            "key_name": key_name,
            "tool": log.tool,
            "success": log.success,
            "error": log.error,
            "ip": log.ip,
            "duration_ms": log.duration_ms,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log, key_name in rows
    ]


def _revogar(key_id: int, client_id: int, db: Session, current_user: models.User, origem: str):
    """
    Revoga a chave (soft delete): marca como inativa e registra a data.
    O registro é mantido para preservar o histórico de uso (auditoria).
    """
    key = db.query(models.ApiKey).filter(
        models.ApiKey.id == key_id,
        models.ApiKey.client_id == client_id
    ).first()

    if not key:
        raise HTTPException(status_code=404, detail="Chave de API não encontrada ou acesso negado")

    try:
        key.is_active = False
        key.revoked_at = datetime.now(timezone.utc)
        db.commit()
        logger.info(f"🗑️ [API_KEY_REVOKED{origem}] Chave de API {key_id} revogada pelo usuário {current_user.id}")
        return {"status": "success", "message": "Chave de API revogada com sucesso"}
    except Exception as e:
        db.rollback()
        logger.error(f"❌ [API_KEY_REVOKE_ERROR] Falha ao revogar chave de API {key_id}: {e}")
        raise HTTPException(status_code=500, detail="Erro interno ao revogar a chave de API")


@router.delete("/{key_id}", summary="Revogar uma chave de API")
def delete_api_key(
    key_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Revoga uma chave de API ativa.
    Qualquer requisição usando esta chave passará a retornar 401 Unauthorized.
    """
    return _revogar(key_id, client_id, db, current_user, "")


@router.post("/{key_id}/revoke", summary="Revogar uma chave de API via POST")
def revoke_api_key(
    key_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Revoga uma chave de API ativa usando método POST para contornar proxies restritivos.
    """
    return _revogar(key_id, client_id, db, current_user, "_POST")
