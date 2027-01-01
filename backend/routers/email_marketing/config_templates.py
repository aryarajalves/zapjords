import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session
import models
from core.deps import get_current_user, get_db, get_validated_client_id
from core.encryption import encrypt_token, decrypt_token
from core.logger import logger
from services.bussola_invite_service import extract_bussola_invite_columns
from .schemas import EmailConfigSchema, TestEmailPayload, EmailTemplateSchema

router = APIRouter()


@router.get("/config", summary="Obter Configuração de E-mail do Cliente")
def get_email_config(
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    config = db.query(models.EmailConfig).filter_by(client_id=client_id).first()
    if not config:
        return {"configured": False, "config": None}

    return {
        "configured": True,
        "config": {
            "id": config.id,
            "provider": config.provider or "brevo",
            "brevo_api_key": decrypt_token(getattr(config, "brevo_api_key", None)) or "",
            "aws_access_key_id": config.aws_access_key_id,
            "aws_secret_access_key": decrypt_token(config.aws_secret_access_key) or "",
            "aws_region": config.aws_region,
            "resend_api_key": decrypt_token(config.resend_api_key) or "",
            "smtp_host": config.smtp_host,
            "smtp_port": config.smtp_port,
            "smtp_user": config.smtp_user,
            "smtp_password": decrypt_token(config.smtp_password) or "",
            "smtp_encryption": config.smtp_encryption,
            "from_email": config.from_email,
            "from_name": config.from_name,
            "has_brevo_key": bool(getattr(config, "brevo_api_key", None)),
            "has_aws_secret": bool(config.aws_secret_access_key),
            "has_smtp_password": bool(config.smtp_password),
        }
    }


@router.post("/config", summary="Salvar Configuração de E-mail")
def save_email_config(
    payload: EmailConfigSchema,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    config = db.query(models.EmailConfig).filter_by(client_id=client_id).first()

    if not config:
        config = models.EmailConfig(client_id=client_id, from_email=payload.from_email)
        db.add(config)

    config.provider = payload.provider.lower()
    config.from_email = payload.from_email
    config.from_name = payload.from_name

    if payload.brevo_api_key is not None and payload.brevo_api_key != "":
        config.brevo_api_key = encrypt_token(payload.brevo_api_key)
    if payload.aws_access_key_id is not None:
        config.aws_access_key_id = payload.aws_access_key_id
    if payload.aws_secret_access_key is not None and payload.aws_secret_access_key != "":
        config.aws_secret_access_key = encrypt_token(payload.aws_secret_access_key)
    if payload.aws_region is not None:
        config.aws_region = payload.aws_region

    if payload.resend_api_key is not None and payload.resend_api_key != "":
        config.resend_api_key = encrypt_token(payload.resend_api_key)

    if payload.smtp_host is not None:
        config.smtp_host = payload.smtp_host
    if payload.smtp_port is not None:
        config.smtp_port = payload.smtp_port
    if payload.smtp_user is not None:
        config.smtp_user = payload.smtp_user
    if payload.smtp_password is not None and payload.smtp_password != "":
        config.smtp_password = encrypt_token(payload.smtp_password)
    if payload.smtp_encryption is not None:
        config.smtp_encryption = payload.smtp_encryption

    db.commit()
    db.refresh(config)
    return {"status": "success", "message": "Configuração de e-mail salva com sucesso!"}


@router.post("/test", summary="Enviar E-mail de Teste")
async def send_test_email(
    payload: TestEmailPayload,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    config = db.query(models.EmailConfig).filter_by(client_id=client_id).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configure o provedor de e-mail antes de enviar um teste.")

    subject = "⚡ Teste de Envio do ZapVoice E-mail Marketing"
    body_html = f"""
    <div style="font-family: Arial, sans-serif; padding: 20px; color: #333;">
        <h2 style="color: #4F46E5;">ZapVoice E-mail Marketing ⚡</h2>
        <p>Olá! Este é um e-mail de teste enviado com sucesso através do ZapVoice.</p>
        <p><b>Provedor Ativo:</b> {config.provider.upper()}</p>
        <p><b>Remetente:</b> {config.from_name} ({config.from_email})</p>
        <hr style="border: 0; border-top: 1px solid #eee; margin: 20px 0;">
        <p style="font-size: 12px; color: #777;">Sua configuração de e-mail está 100% pronta para realizar disparos em massa!</p>
    </div>
    """

    import routers.email_marketing as _em
    res = await _em.send_single_email(config, payload.to_email, subject, body_html, recipient_name="Usuário de Teste")
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=f"Falha ao enviar e-mail de teste: {res.get('error')}")

    return {"status": "success", "message": f"E-mail de teste enviado com sucesso para {payload.to_email}!"}


# --- TEMPLATES DE E-MAIL ---

@router.get("/templates", summary="Listar Templates de E-mail")
def list_email_templates(
    page: Optional[int] = Query(None, ge=1, description="Página atual (ativa modo paginado)"),
    limit: Optional[int] = Query(None, ge=1, le=100, description="Itens por página (máx. 100)"),
    search: Optional[str] = Query(None, max_length=100, description="Filtro por nome ou assunto"),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    query = db.query(models.EmailTemplate).filter_by(client_id=client_id, is_active=True)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                models.EmailTemplate.name.ilike(term),
                models.EmailTemplate.subject.ilike(term),
            )
        )

    query = query.order_by(models.EmailTemplate.updated_at.desc(), models.EmailTemplate.id.desc())

    # Retrocompatível: sem page/limit retorna array direto para seletores/dropdowns
    if page is None and limit is None:
        return query.all()

    effective_page = page or 1
    effective_limit = limit or 6
    total = query.count()
    total_pages = max(1, math.ceil(total / effective_limit))
    offset = (effective_page - 1) * effective_limit
    items = query.offset(offset).limit(effective_limit).all()

    return {
        "items": items,
        "total": total,
        "page": effective_page,
        "limit": effective_limit,
        "total_pages": total_pages,
    }


@router.post("/templates", summary="Criar Template de E-mail")
def create_email_template(
    payload: EmailTemplateSchema,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    tmpl = models.EmailTemplate(
        client_id=client_id,
        name=payload.name,
        subject=payload.subject,
        body_html=payload.body_html,
        auto_create_invite=True if payload.auto_create_invite is None else bool(payload.auto_create_invite),
        bussola_auto_create_invite=True if payload.bussola_auto_create_invite is None else bool(payload.bussola_auto_create_invite),
        invite_role=payload.invite_role or "aluno",
        invite_duration_hours=int(payload.invite_duration_hours or 0),
        invite_course_access=payload.invite_course_access,
        bussola_custom_api_key=payload.bussola_custom_api_key,
        **extract_bussola_invite_columns(payload),
        is_active=True
    )
    db.add(tmpl)
    db.commit()
    db.refresh(tmpl)
    return tmpl


@router.put("/templates/{template_id}", summary="Atualizar Template de E-mail")
def update_email_template(
    template_id: int,
    payload: EmailTemplateSchema,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    tmpl = db.query(models.EmailTemplate).filter_by(id=template_id, client_id=client_id).first()
    if not tmpl:
        raise HTTPException(status_code=404, detail="Template de e-mail não encontrado.")

    tmpl.name = payload.name
    tmpl.subject = payload.subject
    tmpl.body_html = payload.body_html
    tmpl.auto_create_invite = True if payload.auto_create_invite is None else bool(payload.auto_create_invite)
    tmpl.bussola_auto_create_invite = True if payload.bussola_auto_create_invite is None else bool(payload.bussola_auto_create_invite)
    tmpl.invite_role = payload.invite_role or "aluno"
    tmpl.invite_duration_hours = int(payload.invite_duration_hours or 0)
    tmpl.invite_course_access = payload.invite_course_access
    tmpl.bussola_custom_api_key = payload.bussola_custom_api_key
    for col, val in extract_bussola_invite_columns(payload).items():
        setattr(tmpl, col, val)

    db.commit()
    db.refresh(tmpl)
    return tmpl


@router.post("/templates/{template_id}/duplicate", summary="Duplicar Template de E-mail")
def duplicate_email_template(
    template_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    original = db.query(models.EmailTemplate).filter_by(
        id=template_id,
        client_id=client_id,
        is_active=True
    ).first()
    if not original:
        raise HTTPException(status_code=404, detail="Template de e-mail não encontrado.")

    base_name = (original.name or "Template").strip()
    copy_name = f"{base_name} (Cópia)"
    course_access_copy = list(original.invite_course_access) if isinstance(original.invite_course_access, list) else original.invite_course_access

    duplicated = models.EmailTemplate(
        client_id=client_id,
        name=copy_name,
        subject=original.subject,
        body_html=original.body_html,
        auto_create_invite=True if original.auto_create_invite is None else bool(original.auto_create_invite),
        bussola_auto_create_invite=True if original.bussola_auto_create_invite is None else bool(original.bussola_auto_create_invite),
        invite_role=original.invite_role or "aluno",
        invite_duration_hours=int(original.invite_duration_hours or 0),
        invite_course_access=course_access_copy,
        bussola_custom_api_key=original.bussola_custom_api_key,
        **extract_bussola_invite_columns(original),
        is_active=True
    )
    db.add(duplicated)
    db.commit()
    db.refresh(duplicated)
    logger.info(f"📋 [EMAIL_TEMPLATES] Template #{original.id} duplicado para #{duplicated.id} ('{duplicated.name}') no client_id={client_id}")
    return duplicated


@router.delete("/templates/{template_id}", summary="Excluir Template de E-mail")
def delete_email_template(
    template_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    tmpl = db.query(models.EmailTemplate).filter_by(id=template_id, client_id=client_id).first()
    if not tmpl:
        raise HTTPException(status_code=404, detail="Template de e-mail não encontrado.")

    tmpl.is_active = False
    db.commit()
    return {"status": "success", "message": "Template excluído com sucesso."}
