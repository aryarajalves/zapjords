import time
from datetime import datetime, timezone, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

import models
from core.deps import get_db, get_current_user
from core.logger import setup_logger
from ..common import get_client_id, get_user_unread_count
from .conversation_filter_helpers import (
    build_conversation_filter_query,
    get_blocked_and_resting_data,
    get_block_info,
    get_active_funnels_map,
)
from services.utils.contact_name_helpers import (
    is_generic_or_phone_name,
    find_best_contact_name_for_phone,
    find_best_contact_names_for_phones,
    resolve_and_update_conversation_name
)

logger = setup_logger("ChatRouter.ConversationList")

router = APIRouter()


def get_contact_lead_metadata_map(db: Session, client_id: int, phones: list) -> tuple[dict, dict]:
    """
    Retorna a tupla (labels_map, email_map) buscando em batch na tabela webhook_leads
    para enriquecer o payload das conversas com etiquetas e e-mail da Aba de Contatos.
    """
    if not phones or not client_id:
        return {}, {}

    clean_phones = set()
    suffix_set = set()
    for p in phones:
        if not p:
            continue
        digits = "".join(filter(str.isdigit, str(p)))
        if digits:
            clean_phones.add(digits)
            if len(digits) >= 8:
                suffix_set.add(digits[-8:])

    if not clean_phones and not suffix_set:
        return {}, {}

    from sqlalchemy import or_
    filters = []
    if clean_phones:
        filters.append(models.WebhookLead.phone.in_(list(clean_phones)))
    for s in suffix_set:
        filters.append(models.WebhookLead.phone.like(f"%{s}"))

    leads = db.query(models.WebhookLead).filter(
        models.WebhookLead.client_id == client_id,
        or_(*filters)
    ).order_by(models.WebhookLead.id.asc()).all()

    labels_map = {}
    email_map = {}
    for lead in leads:
        lead_digits = "".join(filter(str.isdigit, str(lead.phone or "")))
        if not lead_digits:
            continue

        tags = [t.strip() for t in (lead.tags or "").split(",") if t.strip()]
        if tags:
            labels_map[lead_digits] = tags
            if len(lead_digits) >= 8:
                labels_map[lead_digits[-8:]] = tags

        lead_email = (lead.email or "").strip()
        if lead_email:
            email_map[lead_digits] = lead_email
            if len(lead_digits) >= 8:
                email_map[lead_digits[-8:]] = lead_email

    return labels_map, email_map


def get_contact_labels_map(db: Session, client_id: int, phones: list) -> dict:
    """
    Retorna mapeamento {suffix_ou_phone: [tags]} buscando em batch na tabela webhook_leads
    para enriquecer o payload das conversas com as etiquetas da Aba de Contatos.
    """
    labels_map, _ = get_contact_lead_metadata_map(db, client_id, phones)
    return labels_map


def _format_conversation_dict(
    c: models.ChatConversation,
    blocked_suffixes,
    resting_map,
    active_funnels_map,
    current_user_id: Optional[int] = None,
    override_contact_name: Optional[str] = None,
    contact_labels: Optional[list] = None,
    contact_email: Optional[str] = None
):
    block_type, resting_until = get_block_info(c.phone, blocked_suffixes, resting_map)
    digits = "".join(filter(str.isdigit, c.phone or ""))
    suffix_key = digits[-8:] if len(digits) >= 8 else None
    active_funnel = active_funnels_map.get(suffix_key) if suffix_key else None
    user_unread = get_user_unread_count(c, current_user_id)
    resolved_name = override_contact_name or c.contact_name

    return {
        "id": c.id,
        "client_id": c.client_id,
        "phone": c.phone,
        "contact_name": resolved_name,
        "email": contact_email,
        "instagram": getattr(c, "instagram", None),
        "last_message_content": c.last_message_content,
        "last_message_at": c.last_message_at.isoformat() if c.last_message_at else None,
        "status": c.status,
        "unread_count": user_unread,
        "assigned_user_id": c.assigned_user_id,
        "assigned_user_name": c.assigned_user.full_name if c.assigned_user else None,
        "labels": c.labels or [],
        "contact_labels": contact_labels or [],
        "last_contact_message_at": c.last_contact_message_at.isoformat() if c.last_contact_message_at else None,
        "pinned": c.pinned,
        "urgent": c.urgent,
        "pinned_message_id": c.pinned_message_id,
        "private_note": c.private_note,
        "block_status": block_type,
        "resting_until": resting_until.isoformat() if resting_until else None,
        "active_funnel": active_funnel
    }


@router.get("/chat/conversations/{conversation_id}", summary="Obter detalhes de uma conversa por ID")
async def get_conversation_by_id(
    conversation_id: int,
    client_id: int = Depends(get_client_id),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    convo = db.query(models.ChatConversation).filter(
        models.ChatConversation.id == conversation_id,
        models.ChatConversation.client_id == client_id
    ).first()
    if not convo:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")

    resolve_and_update_conversation_name(db, convo)

    blocked_suffixes, resting_map = get_blocked_and_resting_data(db, client_id)
    active_funnels_map = get_active_funnels_map(db, client_id)
    labels_map, email_map = get_contact_lead_metadata_map(db, client_id, [convo.phone])
    digits = "".join(filter(str.isdigit, convo.phone or ""))
    suffix = digits[-8:] if len(digits) >= 8 else ""
    c_labels = labels_map.get(digits) or labels_map.get(suffix) or []
    c_email = email_map.get(digits) or email_map.get(suffix) or None
    return _format_conversation_dict(
        convo, blocked_suffixes, resting_map, active_funnels_map,
        current_user_id=getattr(current_user, "id", None),
        contact_labels=c_labels,
        contact_email=c_email
    )


@router.post("/chat/conversations/get-or-create")
async def get_or_create_conversation(
    payload: dict,
    client_id: int = Depends(get_client_id),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    phone = payload.get("phone")
    raw_name = payload.get("contact_name") or payload.get("name")
    if not phone:
        raise HTTPException(status_code=400, detail="Telefone é obrigatório")

    clean_phone = "".join(filter(str.isdigit, str(phone)))
    last8 = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone

    from sqlalchemy import or_
    phone_filters = [models.ChatConversation.phone == clean_phone]
    if len(clean_phone) >= 8:
        phone_filters.append(models.ChatConversation.phone.like(f"%{last8}"))

    candidate_convos = db.query(models.ChatConversation).filter(
        models.ChatConversation.client_id == client_id,
        or_(*phone_filters)
    ).all()

    convo = None
    for c in candidate_convos:
        c_phone_digits = "".join(filter(str.isdigit, str(c.phone or "")))
        if c_phone_digits == clean_phone or (len(c_phone_digits) >= 8 and c_phone_digits[-8:] == last8):
            convo = c
            break

    if not convo:
        contact_name = raw_name if not is_generic_or_phone_name(raw_name) else None
        if not contact_name:
            contact_name = find_best_contact_name_for_phone(db, client_id, clean_phone) or "Lead"
        convo = models.ChatConversation(
            client_id=client_id,
            phone=clean_phone,
            contact_name=contact_name,
            status="open"
        )
        db.add(convo)
        db.commit()
        db.refresh(convo)
    else:
        resolve_and_update_conversation_name(db, convo, candidate_name=raw_name)

    blocked_suffixes, resting_map = get_blocked_and_resting_data(db, client_id)
    active_funnels_map = get_active_funnels_map(db, client_id)
    labels_map, email_map = get_contact_lead_metadata_map(db, client_id, [convo.phone])
    digits = "".join(filter(str.isdigit, convo.phone or ""))
    suffix = digits[-8:] if len(digits) >= 8 else ""
    c_labels = labels_map.get(digits) or labels_map.get(suffix) or []
    c_email = email_map.get(digits) or email_map.get(suffix) or None
    return _format_conversation_dict(
        convo, blocked_suffixes, resting_map, active_funnels_map,
        current_user_id=getattr(current_user, "id", None),
        contact_labels=c_labels,
        contact_email=c_email
    )


@router.get("/chat/conversations")
async def list_conversations(
    tab: str = "todos",
    status: str = "open",
    search: Optional[str] = None,
    label: Optional[str] = None,
    labels: Optional[str] = None,
    include_labels: Optional[str] = None,
    label_mode: str = "has",
    label_op: str = "or",
    exclude_labels: Optional[str] = None,
    exclude_label_op: str = "or",
    block_status: Optional[str] = None,
    has_note: Optional[bool] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    unread_only: Optional[bool] = None,
    window_open_only: Optional[bool] = None,
    template_sent_24h_only: Optional[bool] = None,
    urgent_only: Optional[bool] = None,
    has_replied: Optional[bool] = None,
    has_active_funnel: Optional[bool] = None,
    last_message_read_only: Optional[bool] = None,
    last_message_unread_only: Optional[bool] = None,
    no_pipeline: Optional[bool] = None,
    not_in_pipeline_id: Optional[int] = None,
    in_pipeline: Optional[bool] = None,
    pipeline_id: Optional[int] = None,
    pipeline_stage_id: Optional[int] = None,
    order_by: str = "recent",
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    client_id: int = Depends(get_client_id),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    started_at = time.perf_counter()
    if not isinstance(page, int):
        page = 1
    if not isinstance(limit, int):
        limit = 20
    page = max(1, page)
    limit = max(1, min(limit, 100))

    if not client_id:
        raise HTTPException(status_code=400, detail="Client ID não fornecido.")

    query = build_conversation_filter_query(
        db=db,
        client_id=client_id,
        current_user=current_user,
        tab=tab,
        status=status,
        unread_only=unread_only,
        window_open_only=window_open_only,
        template_sent_24h_only=template_sent_24h_only,
        urgent_only=urgent_only,
        has_replied=has_replied,
        has_active_funnel=has_active_funnel,
        last_message_read_only=last_message_read_only,
        last_message_unread_only=last_message_unread_only,
        no_pipeline=no_pipeline,
        not_in_pipeline_id=not_in_pipeline_id,
        in_pipeline=in_pipeline,
        pipeline_id=pipeline_id,
        pipeline_stage_id=pipeline_stage_id,
        start_date=start_date,
        end_date=end_date,
        search=search,
        has_note=has_note,
        order_by=order_by
    )

    blocked_suffixes, resting_map = get_blocked_and_resting_data(db, client_id)
    active_funnels_map = get_active_funnels_map(db, client_id)
    current_user_id = getattr(current_user, "id", None)

    has_post_sql_filters = any([
        label, labels, include_labels, exclude_labels, block_status, unread_only
    ]) or (order_by == "unread_desc")

    if not has_post_sql_filters:
        total_count = query.count()
        page_convos = query.offset((page - 1) * limit).limit(limit).all()
        paginated_result = [
            _format_conversation_dict(
                c, blocked_suffixes, resting_map, active_funnels_map,
                current_user_id=current_user_id
            )
            for c in page_convos
        ]
    else:
        conversations = query.all()

        from services.chat_label_service import filter_conversations_by_labels
        conversations = filter_conversations_by_labels(
            conversations=conversations,
            label=label,
            labels=labels,
            include_labels=include_labels,
            label_mode=label_mode,
            label_op=label_op,
            exclude_labels=exclude_labels,
            exclude_label_op=exclude_label_op
        )

        result = []
        for c in conversations:
            if unread_only and get_user_unread_count(c, current_user_id) <= 0:
                continue

            block_type, resting_until = get_block_info(c.phone, blocked_suffixes, resting_map)

            if block_status:
                if block_status in ('unblocked', 'not_blocked'):
                    if block_type == 'blocked':
                        continue
                elif block_type != block_status:
                    continue

            result.append(
                _format_conversation_dict(
                    c, blocked_suffixes, resting_map, active_funnels_map,
                    current_user_id=current_user_id
                )
            )

        if order_by == "unread_desc":
            result.sort(
                key=lambda item: (
                    bool(item.get("pinned")),
                    int(item.get("unread_count") or 0),
                    item.get("last_message_at") or "",
                    int(item.get("id") or 0),
                ),
                reverse=True
            )

        total_count = len(result)
        start_idx = (page - 1) * limit
        end_idx = start_idx + limit
        paginated_result = result[start_idx:end_idx]

    # Enriquecer com contact_labels e email da Aba de Contatos (webhook_leads) para as conversas da página atual
    phones_on_page = [item.get("phone") for item in paginated_result if item.get("phone")]
    if phones_on_page:
        contact_labels_map, contact_email_map = get_contact_lead_metadata_map(db, client_id, phones_on_page)
        for item in paginated_result:
            p_dig = "".join(filter(str.isdigit, item.get("phone") or ""))
            p_suffix = p_dig[-8:] if len(p_dig) >= 8 else ""
            item["contact_labels"] = contact_labels_map.get(p_dig) or contact_labels_map.get(p_suffix) or []
            item["email"] = contact_email_map.get(p_dig) or contact_email_map.get(p_suffix) or None

    # Enriquecer nomes de contatos genéricos/numéricos para as conversas da página atual
    needs_commit = False
    generic_items = [item for item in paginated_result if is_generic_or_phone_name(item.get("contact_name"))]
    best_names = find_best_contact_names_for_phones(
        db, client_id, [item.get("phone") for item in generic_items]
    ) if generic_items else {}
    for item in generic_items:
        p_dig = "".join(filter(str.isdigit, item.get("phone") or ""))
        best_name = best_names.get(p_dig[-8:]) if len(p_dig) >= 8 else None
        if best_name:
                item["contact_name"] = best_name
                try:
                    db.query(models.ChatConversation).filter(
                        models.ChatConversation.id == item["id"]
                    ).update({"contact_name": best_name}, synchronize_session=False)
                    needs_commit = True
                except Exception:
                    pass
    if needs_commit:
        try:
            db.commit()
        except Exception:
            db.rollback()

    elapsed = time.perf_counter() - started_at
    if elapsed > 1.0:
        logger.warning(
            f"🐢 [CHAT-LIST] Listagem de conversas lenta: {elapsed:.2f}s "
            f"(cliente {client_id}, aba {tab}, status {status}, total {total_count}, "
            f"funis ativos {len(active_funnels_map)}, filtros pós-SQL {has_post_sql_filters})"
        )

    return {
        "conversations": paginated_result,
        "total_count": total_count,
        "page": page,
        "limit": limit
    }
