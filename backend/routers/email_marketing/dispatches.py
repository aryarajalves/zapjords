import math
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime, timedelta, timezone
import models
from core.deps import get_current_user, get_db, get_validated_client_id
from services.email_service import extract_template_invite_config
from services.blocked_contacts_service import get_blocked_emails_set
from core.logger import setup_logger
from .schemas import EmailBulkSendPayload

logger = setup_logger("email_marketing_router")
router = APIRouter()


def _resolve_recipients(
    db: Session,
    client_id: int,
    audience_type: Optional[str] = "tags",
    tag_name: Optional[str] = None,
    pipeline_id: Optional[int] = None,
    stage_id: Optional[int] = None,
    manual_recipients: Optional[list] = None
) -> list:
    """Resolve os destinatários com base no tipo de audiência (tags, kanban, manual/csv)."""
    target_contacts = []
    seen_emails = set()

    blocked_emails = get_blocked_emails_set(db, client_id)

    # 1. Audiência Manual / CSV
    if audience_type == "manual" or manual_recipients:
        for item in (manual_recipients or []):
            if isinstance(item, dict):
                email = (item.get("email") or "").strip()
                name = (item.get("name") or "").strip()
                phone = (item.get("phone") or "").strip()
            elif isinstance(item, str):
                email = item.strip()
                name = ""
                phone = ""
            else:
                continue

            if email and "@" in email and email.lower() not in seen_emails and email.lower() not in blocked_emails:
                seen_emails.add(email.lower())
                target_contacts.append({
                    "email": email,
                    "name": name,
                    "phone": phone,
                    "product_name": "",
                    "platform": "manual",
                    "price": "",
                    "payment_method": "",
                    "tags": "importado"
                })
        return target_contacts

    # 2. Audiência Kanban (com fallback de busca de e-mail na aba Contatos pelo telefone)
    if audience_type == "kanban" or pipeline_id:
        from services.email_audience_service import resolve_kanban_audience_contacts
        return resolve_kanban_audience_contacts(
            db=db,
            client_id=client_id,
            pipeline_id=pipeline_id,
            stage_id=stage_id,
            blocked_emails=blocked_emails,
        )

    # 3. Audiência Padrão: WebhookLead filtrado por tag_name (ou todos)
    query = db.query(models.WebhookLead).filter(models.WebhookLead.client_id == client_id)
    if tag_name and tag_name.strip():
        tag_clean = tag_name.strip()
        query = query.filter(models.WebhookLead.tags.ilike(f"%{tag_clean}%"))

    leads = query.all()
    for l in leads:
        email = (l.email or "").strip()
        if email and "@" in email and email.lower() not in seen_emails and email.lower() not in blocked_emails:
            seen_emails.add(email.lower())
            target_contacts.append({
                "email": email,
                "name": l.name or "",
                "phone": l.phone or "",
                "product_name": l.product_name or "",
                "platform": l.platform or "",
                "price": l.price or "",
                "payment_method": l.payment_method or "",
                "tags": l.tags or ""
            })

    return target_contacts


# --- DISPARO EM MASSA DE E-MAIL ---

@router.post("/send-bulk", summary="Criar Disparo em Massa de E-mail")
async def create_bulk_email_dispatch(
    payload: EmailBulkSendPayload,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    config = db.query(models.EmailConfig).filter_by(client_id=client_id).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configure o provedor de e-mail antes de realizar disparos.")

    template = db.query(models.EmailTemplate).filter_by(id=payload.template_id, client_id=client_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template de e-mail não encontrado.")

    target_contacts = _resolve_recipients(
        db=db,
        client_id=client_id,
        audience_type=payload.audience_type,
        tag_name=payload.tag_name,
        pipeline_id=payload.pipeline_id,
        stage_id=payload.stage_id,
        manual_recipients=payload.manual_recipients
    )

    if not target_contacts:
        raise HTTPException(status_code=400, detail="Nenhum contato com e-mail válido encontrado para os filtros selecionados.")

    is_scheduled = bool(payload.scheduled_at and str(payload.scheduled_at).strip())
    scheduled_dt = None

    if is_scheduled:
        try:
            raw = str(payload.scheduled_at).strip()
            if len(raw) == 16:
                raw += ":00"
            if not raw.endswith("Z") and "+" not in raw and "-" not in raw[10:]:
                raw += "-03:00"
            scheduled_dt = datetime.fromisoformat(raw).astimezone(timezone.utc)
        except Exception as parse_err:
            raise HTTPException(status_code=400, detail=f"Formato de data/hora inválido: {parse_err}")

    dispatch = models.EmailDispatch(
        client_id=client_id,
        template_id=template.id,
        title=payload.title or f"E-mail: {template.name}",
        subject=template.subject,
        tag_name=payload.tag_name,
        status="scheduled" if is_scheduled else "processing",
        scheduled_time=scheduled_dt,
        total_contacts=len(target_contacts),
        total_sent=0,
        total_failed=0,
        contacts_list=target_contacts
    )
    db.add(dispatch)
    db.commit()
    db.refresh(dispatch)

    if is_scheduled:
        logger.info(f"📅 [EMAIL] Disparo {dispatch.id} agendado para {scheduled_dt} ({len(target_contacts)} contatos).")
        return {
            "status": "scheduled",
            "message": f"Disparo agendado com sucesso para {scheduled_dt.strftime('%d/%m/%Y às %H:%M')} UTC! ({len(target_contacts)} destinatários)",
            "dispatch_id": dispatch.id,
            "scheduled_time": scheduled_dt.isoformat()
        }

    sent_count = 0
    fail_count = 0

    import routers.email_marketing as _em
    tmpl_invite_cfg = extract_template_invite_config(template)
    for c in target_contacts:
        res = await _em.send_single_email(
            config=config,
            to_email=c["email"],
            subject=template.subject,
            body_html=template.body_html,
            recipient_name=c,
            dispatch_id=dispatch.id,
            invite_config=tmpl_invite_cfg
        )
        if res.get("success"):
            sent_count += 1
        else:
            fail_count += 1

    dispatch.total_sent = sent_count
    dispatch.total_failed = fail_count
    dispatch.status = "completed" if fail_count == 0 else ("completed_with_errors" if sent_count > 0 else "failed")
    db.commit()

    return {
        "status": "success",
        "message": f"Disparo concluído: {sent_count} e-mails enviados com sucesso, {fail_count} falhas.",
        "dispatch_id": dispatch.id,
        "total_sent": sent_count,
        "total_failed": fail_count
    }


@router.get("/history", summary="Histórico de Disparos de E-mail")
def list_email_history(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, max_length=200),
    status: Optional[str] = Query(None, max_length=50),
    date_from: Optional[str] = Query(None, max_length=20),
    date_to: Optional[str] = Query(None, max_length=20),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if not isinstance(page, int):
        page = 1
    if not isinstance(limit, int):
        limit = 20
    if not isinstance(search, str):
        search = None
    if not isinstance(status, str):
        status = None
    if not isinstance(date_from, str):
        date_from = None
    if not isinstance(date_to, str):
        date_to = None

    base_query = db.query(models.EmailDispatch).filter_by(client_id=client_id)
    total_unfiltered = base_query.count()

    query = base_query
    if status and status.strip():
        query = query.filter(models.EmailDispatch.status == status.strip())

    if search and search.strip():
        s = f"%{search.strip()}%"
        query = query.filter(
            or_(
                models.EmailDispatch.title.ilike(s),
                models.EmailDispatch.subject.ilike(s),
                models.EmailDispatch.tag_name.ilike(s),
            )
        )

    if date_from and date_from.strip():
        try:
            start_utc = datetime.strptime(date_from.strip(), "%Y-%m-%d") + timedelta(hours=3)
        except ValueError:
            raise HTTPException(status_code=400, detail="Data inicial inválida. Use YYYY-MM-DD.")
        query = query.filter(models.EmailDispatch.created_at >= start_utc)

    if date_to and date_to.strip():
        try:
            end_utc_exclusive = datetime.strptime(date_to.strip(), "%Y-%m-%d") + timedelta(days=1, hours=3)
        except ValueError:
            raise HTTPException(status_code=400, detail="Data final inválida. Use YYYY-MM-DD.")
        query = query.filter(models.EmailDispatch.created_at < end_utc_exclusive)

    total = query.count()
    total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1
    items = (
        query.order_by(models.EmailDispatch.created_at.desc(), models.EmailDispatch.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return {
        "items": items,
        "total": total,
        "total_unfiltered": total_unfiltered,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.delete("/history/{dispatch_id}", summary="Excluir item do Histórico de Disparos")
def delete_email_dispatch(
    dispatch_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dispatch = db.query(models.EmailDispatch).filter_by(id=dispatch_id, client_id=client_id).first()
    if not dispatch:
        raise HTTPException(status_code=404, detail="Registro de disparo não encontrado.")

    db.delete(dispatch)
    db.commit()
    return {"status": "success", "message": "Registro de disparo excluído com sucesso."}


@router.get("/preview-recipients", summary="Pré-visualizar Destinatários de E-mail")
def preview_email_recipients(
    tag_name: Optional[str] = Query(None),
    audience_type: Optional[str] = Query("tags"),
    pipeline_id: Optional[int] = Query(None),
    stage_id: Optional[int] = Query(None),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    recipients = _resolve_recipients(
        db=db,
        client_id=client_id,
        audience_type=audience_type,
        tag_name=tag_name,
        pipeline_id=pipeline_id,
        stage_id=stage_id
    )
    return {
        "total_valid": len(recipients),
        "recipients": recipients
    }
