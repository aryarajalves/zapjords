from datetime import datetime, timezone, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import cast, String, or_, func, select
from sqlalchemy.orm import Session, joinedload

import models
import schemas
from core.deps import get_current_user, get_validated_client_id
from core.logger import logger
from services.blocked_contacts_service import get_blocked_phone_suffixes, is_phone_in_blocked_suffixes
from .common import get_db, parse_integration_uuid, META_CATEGORY_PRICES_BRL

router = APIRouter()


@router.get("/{integration_id}/dispatches", response_model=schemas.TriggerListResponse, summary="Listar histórico de disparos e agendamentos")
async def list_dispatches(
    integration_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[str] = None,
    search: Optional[str] = Query(None),
    event_type: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    type_filter: Optional[str] = Query(None),  # free | paid | cancelled | email
    template_filter: Optional[str] = Query(None),  # all_templates | taxas | specific template_name
    channel: Optional[str] = Query(None),  # whatsapp | email
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    skip = max(0, skip) if isinstance(skip, int) else 0
    limit = max(1, min(limit, 100)) if isinstance(limit, int) else 50
    uuid_obj = parse_integration_uuid(integration_id, detail="Invalid UUID")

    integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id
    ).first()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")

    query = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.client_id == x_client_id,
        cast(models.ScheduledTrigger.integration_id, String) == str(uuid_obj),
        models.ScheduledTrigger.parent_id == None
    )

    if status == 'completed':
        query = query.filter(
            models.ScheduledTrigger.status == 'completed',
            or_(models.ScheduledTrigger.total_failed == 0, models.ScheduledTrigger.total_failed == None),
            models.ScheduledTrigger.failure_reason == None
        )
    elif status == 'failed':
        query = query.filter(
            or_(
                models.ScheduledTrigger.status == 'failed',
                models.ScheduledTrigger.total_failed > 0,
                models.ScheduledTrigger.failure_reason != None
            )
        )
    elif status:
        query = query.filter(models.ScheduledTrigger.status == status)

    if type_filter == 'cancelled':
        query = query.filter(models.ScheduledTrigger.status == 'cancelled')
    elif type_filter == 'free':
        query = query.filter(models.ScheduledTrigger.status != 'cancelled', models.ScheduledTrigger.sent_as == 'FREE_MESSAGE')
    elif type_filter == 'paid':
        query = query.filter(models.ScheduledTrigger.status != 'cancelled', models.ScheduledTrigger.sent_as == 'TEMPLATE')
    elif type_filter == 'email':
        query = query.filter(models.ScheduledTrigger.status != 'cancelled', models.ScheduledTrigger.sent_as == 'EMAIL')

    if channel:
        ch = channel.strip().lower()
        if ch == 'email':
            query = query.filter(models.ScheduledTrigger.sent_as == 'EMAIL')
        elif ch == 'whatsapp':
            query = query.filter(
                or_(models.ScheduledTrigger.sent_as != 'EMAIL', models.ScheduledTrigger.sent_as == None)
            )

    if template_filter:
        if template_filter == 'all_templates':
            query = query.filter(models.ScheduledTrigger.template_name != None)
        elif template_filter == 'taxas':
            query = query.filter(models.ScheduledTrigger.status != 'cancelled', models.ScheduledTrigger.sent_as == 'TEMPLATE')
        else:
            query = query.filter(models.ScheduledTrigger.template_name == template_filter)

    if event_type:
        query = query.filter(models.ScheduledTrigger.event_type.ilike(event_type))

    if search and search.strip():
        search = search.strip()
        clean_search = "".join(filter(str.isdigit, search))
        search_filters = [
            models.ScheduledTrigger.contact_name.ilike(f"%{search}%"),
            models.ScheduledTrigger.contact_phone.ilike(f"%{search}%")
        ]
        if clean_search and len(clean_search) >= 4:
            search_filters.append(models.ScheduledTrigger.contact_phone.ilike(f"%{clean_search}%"))
        query = query.filter(or_(*search_filters))

    brasilia_offset = timedelta(hours=3)

    if start_date:
        try:
            if "T" in start_date:
                start_dt = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
                if start_dt.tzinfo is None:
                    start_dt = start_dt.replace(tzinfo=timezone.utc)
            else:
                start_dt = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc) + brasilia_offset
            query = query.filter(models.ScheduledTrigger.created_at >= start_dt)
        except Exception:
            pass

    if end_date:
        try:
            if "T" in end_date:
                end_dt = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
                if end_dt.tzinfo is None:
                    end_dt = end_dt.replace(tzinfo=timezone.utc)
            else:
                end_dt = datetime.fromisoformat(end_date).replace(hour=23, minute=59, second=59, tzinfo=timezone.utc) + brasilia_offset
            query = query.filter(models.ScheduledTrigger.created_at <= end_dt)
        except Exception:
            pass

    total = query.count()
    items = query.order_by(models.ScheduledTrigger.created_at.desc(), models.ScheduledTrigger.id.desc()).offset(skip).limit(limit).all()
    trigger_ids = [t.id for t in items]
    child_count_map = {}
    interaction_map = {}
    block_map = {}
    followup_map = {}

    if trigger_ids:
        child_counts = db.query(
            models.ScheduledTrigger.parent_id,
            func.count(models.ScheduledTrigger.id)
        ).filter(
            models.ScheduledTrigger.parent_id.in_(trigger_ids)
        ).group_by(models.ScheduledTrigger.parent_id).all()
        child_count_map = {parent_id: count for parent_id, count in child_counts}

        interaction_counts = db.query(
            models.ScheduledTrigger.parent_id,
            func.count(models.ScheduledTrigger.id)
        ).filter(
            models.ScheduledTrigger.parent_id.in_(trigger_ids),
            models.ScheduledTrigger.is_interaction == True
        ).group_by(models.ScheduledTrigger.parent_id).all()
        interaction_map = {parent_id: count for parent_id, count in interaction_counts}

        block_counts = db.query(
            models.ScheduledTrigger.parent_id,
            func.count(models.ScheduledTrigger.id)
        ).filter(
            models.ScheduledTrigger.parent_id.in_(trigger_ids),
            models.ScheduledTrigger.skip_block_check == True
        ).group_by(models.ScheduledTrigger.parent_id).all()
        block_map = {parent_id: count for parent_id, count in block_counts}

        followups = db.query(models.ScheduledTrigger).filter(
            models.ScheduledTrigger.parent_id.in_(trigger_ids),
            models.ScheduledTrigger.is_followup == True
        ).all()
        followup_map = {f.parent_id: f for f in followups}

    blocked_suffixes = get_blocked_phone_suffixes(db, x_client_id)

    backfilled = False
    for trigger in items:
        trigger.is_contact_blocked = is_phone_in_blocked_suffixes(trigger.contact_phone, blocked_suffixes)
        if (trigger.total_failed or 0) > 0 and (trigger.total_delivered or 0) == 0 and trigger.status == 'completed':
            trigger.status = 'failed'
            backfilled = True
        if trigger.sent_as is None and trigger.messages:
            first_msg = min(trigger.messages, key=lambda m: m.id)
            if first_msg.message_type:
                trigger.sent_as = first_msg.message_type
                backfilled = True

        if trigger.status not in ['completed', 'failed', 'cancelled', 'processed', 'aborted']:
            from services.triggers_service import reconcile_trigger_stats_logic
            try:
                await reconcile_trigger_stats_logic(trigger.id, x_client_id, db)
            except Exception as e:
                logger.error(f"Erro ao reconciliar estatísticas do disparo {trigger.id}: {e}")

        trigger.child_count = child_count_map.get(trigger.id, 0)
        trigger.interaction_child_count = interaction_map.get(trigger.id, 0)
        trigger.block_child_count = block_map.get(trigger.id, 0)

        try:
            base_queue_q = db.query(models.MessageStatus).filter(
                models.MessageStatus.trigger_id == trigger.id,
                models.MessageStatus.status == 'sent',
                models.MessageStatus.delivered_counted == False,
                models.MessageStatus.read_counted == False
            )
            if trigger.is_bulk:
                subq = base_queue_q.with_entities(
                    func.max(models.MessageStatus.id).label("max_id")
                ).group_by(models.MessageStatus.phone_number).subquery()
                trigger.queue_count = db.query(models.MessageStatus).filter(
                    models.MessageStatus.id.in_(select(subq.c.max_id))
                ).count()
            else:
                trigger.queue_count = base_queue_q.count()
        except Exception:
            trigger.queue_count = max(0, (trigger.total_sent or 0) - (trigger.total_delivered or 0) - (trigger.total_failed or 0))

        followup = followup_map.get(trigger.id)
        if followup:
            trigger.followup_status = followup.status
            trigger.followup_scheduled_time = followup.scheduled_time

    if backfilled:
        db.commit()

    stats_result = query.with_entities(
        func.sum(models.ScheduledTrigger.total_sent),
        func.sum(models.ScheduledTrigger.total_delivered),
        func.sum(models.ScheduledTrigger.total_read),
        func.sum(models.ScheduledTrigger.total_interactions),
        func.sum(models.ScheduledTrigger.total_cost)
    ).first()

    sum_sent, sum_delivered, sum_read, sum_interactions, sum_cost = (
        stats_result[0] or 0, stats_result[1] or 0, stats_result[2] or 0, stats_result[3] or 0, stats_result[4] or 0.0
    ) if stats_result else (0, 0, 0, 0, 0.0)

    delivered_pct = round((sum_delivered / sum_sent) * 100, 1) if sum_sent > 0 else 0.0
    read_pct = round((sum_read / sum_delivered) * 100, 1) if sum_delivered > 0 else 0.0
    interactions_pct = round((sum_interactions / sum_read) * 100, 1) if sum_read > 0 else 0.0

    stats = {
        "total_dispatches": sum_sent,
        "delivered": sum_delivered,
        "delivered_pct": delivered_pct,
        "read": sum_read,
        "read_pct": read_pct,
        "interactions": sum_interactions,
        "interactions_pct": interactions_pct,
        "total_cost": round(sum_cost, 4)
    }

    distinct_templates_query = db.query(models.ScheduledTrigger.template_name).filter(
        models.ScheduledTrigger.client_id == x_client_id,
        cast(models.ScheduledTrigger.integration_id, String) == str(uuid_obj),
        models.ScheduledTrigger.template_name != None
    ).distinct()
    distinct_templates = [row[0] for row in distinct_templates_query.all() if row[0]]

    return {"items": items, "total": total, "stats": stats, "distinct_templates": distinct_templates}


@router.post("/{integration_id}/backfill-costs", summary="Recalcular custos históricos dos disparos")
def backfill_dispatch_costs(
    integration_id: str,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    uuid_obj = parse_integration_uuid(integration_id, detail="Invalid UUID format")

    triggers = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.client_id == x_client_id,
        cast(models.ScheduledTrigger.integration_id, String) == str(uuid_obj),
        or_(models.ScheduledTrigger.total_cost == None, models.ScheduledTrigger.total_cost == 0),
        models.ScheduledTrigger.total_sent > 0
    ).options(joinedload(models.ScheduledTrigger.messages)).all()

    mappings = db.query(models.WebhookEventMapping).filter(
        models.WebhookEventMapping.integration_id == uuid_obj
    ).all()
    mapping_costs = {m.event_type: (m.cost_per_message or 0.0) for m in mappings}

    updated = 0
    for trigger in triggers:
        sent_as = trigger.sent_as
        if not sent_as and trigger.messages:
            first_msg = min(trigger.messages, key=lambda m: m.id)
            sent_as = first_msg.message_type if first_msg else None

        if sent_as != 'TEMPLATE':
            continue
        cost_per_msg = None
        for msg in trigger.messages:
            if msg.meta_price_category and msg.meta_price_category in META_CATEGORY_PRICES_BRL:
                cost_per_msg = META_CATEGORY_PRICES_BRL[msg.meta_price_category]
                break
        if cost_per_msg is None:
            if trigger.event_type in mapping_costs:
                cost_per_msg = mapping_costs[trigger.event_type]
            else:
                cost_per_msg = META_CATEGORY_PRICES_BRL["marketing"]
        new_total = round(cost_per_msg * (trigger.total_delivered or 1), 4)
        trigger.total_cost = new_total
        trigger.cost_per_unit = cost_per_msg
        if trigger.sent_as is None:
            trigger.sent_as = 'TEMPLATE'
        updated += 1
    db.commit()
    return {"status": "success", "updated": updated, "message": f"{updated} disparo(s) com custo recalculado."}
