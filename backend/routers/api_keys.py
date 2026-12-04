from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from typing import List, Optional
import secrets
from datetime import datetime, timezone, timedelta

from core.deps import get_db, get_current_user, get_validated_client_id
from core.logger import setup_logger
from core.api_key_auth import hash_api_key, chave_expirada, exigir_sessao_de_usuario
from core.mcp_scopes import normalizar_escopos, listar_catalogo, MCP_KEY_MAX_DAYS
import models
from pydantic import BaseModel, Field

logger = setup_logger(__name__)
router = APIRouter(prefix="/api-keys", tags=["API Keys"])

# Aprovação humana dos disparos preparados via MCP (/api-keys/mcp/dispatches)
from routers import mcp_dispatches as _mcp_dispatches  # noqa: E402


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
    dispatch_auto_confirm: bool = False
    dispatch_max_contacts: Optional[int] = None
    dispatch_daily_max_contacts: Optional[int] = None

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
        dispatch_auto_confirm=bool(key.dispatch_auto_confirm),
        dispatch_max_contacts=key.dispatch_max_contacts,
        dispatch_daily_max_contacts=key.dispatch_daily_max_contacts,
    )


class DispatchSettings(BaseModel):
    """Opção B do disparo via MCP: confirmação automática por chave, com tetos."""
    auto_confirm: bool = Field(False, description="Permitir que a chave confirme disparos sozinha")
    max_contacts: Optional[int] = Field(None, ge=1, le=100000, description="Teto de contatos por disparo (obrigatório se auto_confirm)")
    daily_max_contacts: Optional[int] = Field(None, ge=1, le=1000000, description="Teto opcional de contatos em 24h")


@router.get("/mcp/scopes", summary="Catálogo de escopos do servidor MCP")
def list_mcp_scopes(current_user: models.User = Depends(get_current_user)):
    """Retorna os escopos disponíveis para chaves do servidor MCP, agrupados no frontend."""
    return listar_catalogo()


@router.post("", response_model=ApiKeyCreatedResponse, summary="Gerar uma nova chave de API")
def create_api_key(
    payload: ApiKeyCreate,
    request: Request,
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
    if scopes:
        # Chaves MCP só podem ser criadas por usuário logado (nunca por outra chave de API)
        exigir_sessao_de_usuario(request)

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
            "detail": log.detail,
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


@router.patch(
    "/{key_id}/dispatch-settings",
    response_model=ApiKeyOut,
    summary="Configurar a confirmação automática de disparos via MCP (opção B)",
    dependencies=[Depends(exigir_sessao_de_usuario)],
)
def update_dispatch_settings(
    key_id: int,
    payload: DispatchSettings,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Liga/desliga a confirmação automática de disparos em massa da chave MCP.
    Desligada (padrão), todo disparo preparado via MCP exige aprovação no ZapVoice.
    Ligada, exige teto de contatos por disparo (e opcionalmente teto em 24h).
    """
    key = db.query(models.ApiKey).filter(
        models.ApiKey.id == key_id,
        models.ApiKey.client_id == client_id,
        models.ApiKey.is_active == True,
    ).first()
    if not key:
        raise HTTPException(status_code=404, detail="Chave de API não encontrada ou acesso negado")

    if payload.auto_confirm:
        if "disparos:criar" not in (key.scopes or []):
            raise HTTPException(status_code=400, detail="A chave não tem o escopo 'disparos:criar'.")
        if not payload.max_contacts:
            raise HTTPException(status_code=400, detail="Informe o teto de contatos por disparo para ligar a confirmação automática.")
        if payload.daily_max_contacts and payload.daily_max_contacts < payload.max_contacts:
            raise HTTPException(status_code=400, detail="O teto em 24h deve ser maior ou igual ao teto por disparo.")

    key.dispatch_auto_confirm = bool(payload.auto_confirm)
    key.dispatch_max_contacts = payload.max_contacts
    key.dispatch_daily_max_contacts = payload.daily_max_contacts
    db.commit()
    db.refresh(key)
    logger.info(
        f"⚙️ [API_KEY_DISPATCH] Chave {key.id} (cliente {client_id}): confirmação automática="
        f"{key.dispatch_auto_confirm}, teto={key.dispatch_max_contacts}, teto24h={key.dispatch_daily_max_contacts} "
        f"(usuário {current_user.id})"
    )
    return _serializar_chave(key)


# ── Edição de chave MCP pelo painel ─────────────────────────────────────────

class ApiKeyUpdate(BaseModel):
    """Edição de chave MCP. Campos ausentes ficam como estão; o token nunca muda."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    scopes: Optional[List[str]] = Field(None, description="Nova lista completa de escopos (mínimo 1)")
    expires_in_days: Optional[int] = Field(None, ge=1, le=MCP_KEY_MAX_DAYS, description="Nova validade em dias, contada a partir de agora")
    remove_expiration: bool = Field(False, description="Remove a validade (chave sem expiração)")
    dispatch: Optional[DispatchSettings] = Field(None, description="Opção B (só com disparos:criar)")


def _fmt_data(valor: Optional[datetime]) -> str:
    return valor.strftime("%d/%m/%Y") if valor else "sem expiração"


@router.patch(
    "/{key_id}",
    response_model=ApiKeyOut,
    summary="Editar chave MCP (nome, escopos, validade e opção B)",
    dependencies=[Depends(exigir_sessao_de_usuario)],
)
def update_api_key(
    key_id: int,
    payload: ApiKeyUpdate,
    request: Request,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Edita uma chave MCP ativa sem trocar o token. Só por usuário logado (JWT);
    chaves de API recebem 403. Chaves REST antigas (sem escopos) não viram MCP aqui:
    para isso crie uma chave nova. Vale na próxima chamada ao /mcp (sem cache).
    Cada edição é registrada no log de uso da chave (quem e o que mudou).
    """
    key = db.query(models.ApiKey).filter(
        models.ApiKey.id == key_id,
        models.ApiKey.client_id == client_id,
        models.ApiKey.is_active == True,
    ).first()
    if not key:
        raise HTTPException(status_code=404, detail="Chave de API não encontrada ou acesso negado")
    if not key.scopes:
        raise HTTPException(status_code=400, detail="Chaves da API REST (sem escopos) não podem ser convertidas em chave MCP. Crie uma chave MCP nova.")
    if payload.expires_in_days and payload.remove_expiration:
        raise HTTPException(status_code=400, detail="Escolha nova validade ou remover a validade, não os dois.")

    mudancas: List[str] = []
    escopos_antes = list(key.scopes or [])

    if payload.name is not None and payload.name.strip() != key.name:
        if not payload.name.strip():
            raise HTTPException(status_code=400, detail="O nome da chave não pode ficar vazio.")
        mudancas.append(f"nome: '{key.name}' → '{payload.name.strip()}'")
        key.name = payload.name.strip()

    if payload.scopes is not None:
        try:
            novos = normalizar_escopos(payload.scopes)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        if not novos:
            raise HTTPException(status_code=400, detail="Selecione pelo menos um escopo.")
        adicionados = [e for e in novos if e not in escopos_antes]
        removidos = [e for e in escopos_antes if e not in novos]
        if adicionados or removidos:
            mudancas.append(
                f"escopos: {', '.join(escopos_antes)} → {', '.join(novos)}"
                + (f" (+{', +'.join(adicionados)})" if adicionados else "")
                + (f" (-{', -'.join(removidos)})" if removidos else "")
            )
            key.scopes = novos

    if payload.remove_expiration and key.expires_at is not None:
        mudancas.append(f"validade: {_fmt_data(key.expires_at)} → sem expiração")
        key.expires_at = None
    elif payload.expires_in_days:
        nova = datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days)
        mudancas.append(f"validade: {_fmt_data(key.expires_at)} → {_fmt_data(nova)}")
        key.expires_at = nova

    tem_disparo = "disparos:criar" in (key.scopes or [])
    antes_b = (bool(key.dispatch_auto_confirm), key.dispatch_max_contacts, key.dispatch_daily_max_contacts)
    if not tem_disparo:
        # Sem disparos:criar a opção B não faz sentido: desliga e limpa os tetos
        key.dispatch_auto_confirm = False
        key.dispatch_max_contacts = None
        key.dispatch_daily_max_contacts = None
    elif payload.dispatch is not None:
        d = payload.dispatch
        if d.auto_confirm and not d.max_contacts:
            raise HTTPException(status_code=400, detail="Informe o teto de contatos por disparo para ligar a confirmação automática.")
        if d.auto_confirm and d.daily_max_contacts and d.daily_max_contacts < d.max_contacts:
            raise HTTPException(status_code=400, detail="O teto em 24h deve ser maior ou igual ao teto por disparo.")
        key.dispatch_auto_confirm = bool(d.auto_confirm)
        key.dispatch_max_contacts = d.max_contacts
        key.dispatch_daily_max_contacts = d.daily_max_contacts
    depois_b = (bool(key.dispatch_auto_confirm), key.dispatch_max_contacts, key.dispatch_daily_max_contacts)
    if depois_b != antes_b:
        def _b(v):
            return f"ligada (teto {v[1]}, 24h {v[2] or '-'})" if v[0] else "desligada"
        mudancas.append(f"confirmação automática: {_b(antes_b)} → {_b(depois_b)}")

    if not mudancas:
        return _serializar_chave(key)

    quem = current_user.full_name if getattr(current_user, "full_name", None) else current_user.email
    detalhe = f"Editada por {quem} (usuário #{current_user.id}): " + "; ".join(mudancas)
    db.add(models.ApiKeyUsageLog(
        api_key_id=key.id,
        client_id=client_id,
        tool="painel:editar_chave",
        success=True,
        ip=(request.client.host if request.client else None),
        detail=detalhe[:4000],
    ))
    db.commit()
    db.refresh(key)
    logger.info(f"✏️ [API_KEY_UPDATED] Chave {key.id} (cliente {client_id}) — {detalhe}")
    return _serializar_chave(key)


router.include_router(_mcp_dispatches.router)
