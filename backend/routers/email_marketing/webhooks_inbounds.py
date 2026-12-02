import math
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime, timezone
import models
from core.deps import get_current_user, get_db, get_validated_client_id
from core.logger import setup_logger
from .schemas import ReplyEmailPayload

logger = setup_logger("email_marketing_router")
router = APIRouter()


@router.post("/status-webhook", summary="Webhook público para eventos de entrega da Brevo / SES / Resend")
async def receive_email_status_event(
    request: Request,
    db: Session = Depends(get_db)
):
    try:
        data = await request.json()
    except Exception:
        data = {}

    events = data if isinstance(data, list) else [data]

    for ev in events:
        event_name = (ev.get("event") or ev.get("type") or "").lower()
        recipient = (ev.get("email") or ev.get("recipient") or "").strip().lower()

        is_delivered = event_name in ("delivered", "request_delivered", "sent", "success")
        is_failed = event_name in ("hard_bounce", "soft_bounce", "blocked", "invalid_email", "spam", "error")

        if not recipient:
            continue

        logger.info(f"📩 [EMAIL WEBHOOK] Evento de e-mail recebido: {event_name} para {recipient}")

        dispatches = db.query(models.EmailDispatch).order_by(models.EmailDispatch.created_at.desc()).limit(20).all()
        target_dispatch = None

        for d in dispatches:
            contacts = d.contacts_list or []
            for c in contacts:
                if (c.get("email") or "").strip().lower() == recipient:
                    target_dispatch = d
                    if is_delivered:
                        c["status"] = "delivered"
                        c["delivered_at"] = datetime.now(timezone.utc).isoformat()
                    elif is_failed:
                        c["status"] = "failed"
                        c["failure_reason"] = ev.get("reason") or ev.get("error") or event_name
                    break
            if target_dispatch:
                d.contacts_list = contacts
                db.commit()

                try:
                    import routers.email_marketing as _em
                    await _em.rabbitmq.publish_event("email_dispatch_updated", {
                        "dispatch_id": d.id,
                        "client_id": d.client_id,
                        "status": d.status,
                        "total_sent": d.total_sent,
                        "total_failed": d.total_failed
                    })
                except Exception:
                    pass
                break

    return {"status": "success", "processed": len(events)}


@router.post("/inbound-webhook", summary="Webhook público para receber respostas de e-mail dos leads")
async def receive_inbound_email(
    request: Request,
    db: Session = Depends(get_db)
):
    try:
        data = await request.json()
    except Exception:
        data = {}

    from_email = data.get("from_email") or data.get("from") or data.get("sender") or ""
    if isinstance(from_email, dict):
        from_email = from_email.get("email") or ""

    if not from_email or "@" not in str(from_email):
        raise HTTPException(status_code=400, detail="Remetente from_email não fornecido ou inválido")

    from_email = str(from_email).strip().lower()
    from_name = data.get("from_name") or data.get("name") or ""
    to_email = data.get("to_email") or data.get("to") or ""
    subject = data.get("subject") or data.get("title") or "Sem assunto"
    body_text = data.get("body_text") or data.get("text") or ""
    body_html = data.get("body_html") or data.get("html") or body_text
    provider = data.get("provider") or "webhook"

    lead = db.query(models.WebhookLead).filter(models.WebhookLead.email.ilike(from_email)).first()
    client_id = lead.client_id if lead else 1
    lead_id = lead.id if lead else None

    last_dispatch = db.query(models.EmailDispatch).filter_by(client_id=client_id).order_by(models.EmailDispatch.created_at.desc()).first()
    dispatch_id = last_dispatch.id if last_dispatch else None

    inbound = models.EmailInbound(
        client_id=client_id,
        dispatch_id=dispatch_id,
        lead_id=lead_id,
        from_email=from_email,
        from_name=from_name or (lead.name if lead else ""),
        to_email=to_email,
        subject=subject,
        body_text=body_text,
        body_html=body_html,
        provider=provider,
        is_read=False
    )
    db.add(inbound)
    db.commit()
    db.refresh(inbound)

    logger.info(f"📥 [EMAIL_INBOUND] Resposta recebida de {from_email} (Lead: {lead_id}, Client: {client_id})")
    return {"status": "success", "id": inbound.id, "message": "Resposta de e-mail registrada com sucesso"}


@router.get("/inbounds", summary="Listar respostas de e-mail recebidas dos leads")
def list_email_inbounds(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, max_length=200),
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

    query = db.query(models.EmailInbound).filter_by(client_id=client_id)

    if search and search.strip():
        s = f"%{search.strip()}%"
        query = query.filter(
            (models.EmailInbound.from_email.ilike(s)) |
            (models.EmailInbound.from_name.ilike(s)) |
            (models.EmailInbound.subject.ilike(s))
        )

    total = query.count()
    total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1
    inbounds = (
        query.order_by(models.EmailInbound.created_at.desc(), models.EmailInbound.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    unread_count = db.query(models.EmailInbound).filter_by(client_id=client_id, is_read=False).count()

    return {
        "items": inbounds,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "total_unread": unread_count
    }


@router.put("/inbounds/{inbound_id}/read", summary="Marcar resposta de e-mail como lida")
def mark_inbound_read(
    inbound_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    inbound = db.query(models.EmailInbound).filter_by(id=inbound_id, client_id=client_id).first()
    if not inbound:
        raise HTTPException(status_code=404, detail="Resposta de e-mail não encontrada")

    inbound.is_read = True
    db.commit()
    return {"status": "success", "message": "Resposta marcada como lida"}


@router.post("/inbounds/{inbound_id}/reply", summary="Responder diretamente a uma resposta de e-mail")
async def reply_inbound_email(
    inbound_id: int,
    payload: ReplyEmailPayload,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    inbound = db.query(models.EmailInbound).filter_by(id=inbound_id, client_id=client_id).first()
    if not inbound:
        raise HTTPException(status_code=404, detail="Resposta de e-mail não encontrada")

    config = db.query(models.EmailConfig).filter_by(client_id=client_id).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configuração de e-mail não encontrada.")

    import routers.email_marketing as _em
    res = await _em.send_single_email(
        config=config,
        to_email=inbound.from_email,
        subject=payload.subject,
        body_html=payload.body_html,
        recipient_name=inbound.from_name or ""
    )

    if not res.get("success"):
        raise HTTPException(status_code=500, detail=res.get("error", "Erro ao enviar resposta"))

    inbound.is_read = True
    db.commit()

    return {"status": "success", "message": f"Réplica enviada com sucesso para {inbound.from_email}!"}
