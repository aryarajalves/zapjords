# -*- coding: utf-8 -*-
"""
Roteador para configurações e operações com a API do App Bússola Astrológica.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from typing import Optional
from sqlalchemy.orm import Session

from core.deps import get_db, get_validated_client_id
from core.permissions import require_admin
from models import User, AppConfig
from core.encryption import decrypt_token
from services.bussola_invite_service import test_bussola_connection

router = APIRouter(tags=["bussola"])

class TestBussolaRequest(BaseModel):
    api_url: Optional[str] = Field(None, description="URL base da API da Bússola (opcional se já salva)")
    api_key: Optional[str] = Field(None, description="Chave de API externa da Bússola (opcional se já salva)")
    role: Optional[str] = Field("client", description="Papel do usuário no convite de teste (client ou admin)")
    validity_type: Optional[str] = Field("never", description="Validade do convite de teste (never, 24h, 48h, 72h)")
    access_days: Optional[int] = Field(None, description="Dias de acesso à IA após o cadastro (null = vitalício)")
    request_limit_mode: Optional[str] = Field("strict", description="Modo de limite da IA (strict ou quota_then_daily)")
    max_total_requests: Optional[int] = Field(None, description="Limite máximo total / franquia inicial da IA")
    daily_request_limit: Optional[int] = Field(None, description="Limite diário de leituras com IA")
    allow_multiple_profiles: Optional[bool] = Field(False, description="Permitir cadastrar múltiplas pessoas")
    max_extra_profiles: Optional[int] = Field(None, description="Máximo de perfis extras permitidos")

@router.post("/settings/test-bussola-connection")
@router.post("/test-bussola-connection")
async def handle_test_bussola_connection(
    payload: TestBussolaRequest,
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Testa a conexão com o App Bússola Astrológica fazendo uma chamada de teste em /admin/invites.
    Caso a URL ou chave não sejam informadas na requisição, busca as configurações salvas do cliente.
    """
    api_url = (payload.api_url or "").strip()
    api_key = (payload.api_key or "").strip()
    is_masked_key = "****" in api_key

    if (not api_url or "****" in api_url) and db:
        url_cfg = db.query(AppConfig).filter(
            AppConfig.client_id == x_client_id,
            AppConfig.key == "BUSSOLA_API_URL"
        ).first()
        if url_cfg and url_cfg.value:
            api_url = url_cfg.value.strip()

    if (not api_key or is_masked_key) and db:
        key_cfg = db.query(AppConfig).filter(
            AppConfig.client_id == x_client_id,
            AppConfig.key == "BUSSOLA_API_KEY"
        ).first()
        if key_cfg and key_cfg.value:
            api_key = decrypt_token(key_cfg.value).strip()
        elif is_masked_key:
            api_key = ""

    result = await test_bussola_connection(
        api_url,
        api_key,
        role=payload.role or "client",
        validity_type=payload.validity_type or "never",
        access_days=payload.access_days,
        request_limit_mode=payload.request_limit_mode or "strict",
        max_total_requests=payload.max_total_requests,
        daily_request_limit=payload.daily_request_limit,
        allow_multiple_profiles=bool(payload.allow_multiple_profiles),
        max_extra_profiles=payload.max_extra_profiles,
    )
    return result
