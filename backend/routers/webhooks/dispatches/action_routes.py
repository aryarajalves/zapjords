from datetime import datetime, timezone, timedelta
import hashlib
import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import cast, String
from sqlalchemy.orm import Session

import models
import schemas
from core.deps import get_current_user, get_validated_client_id
from core.logger import logger
from rabbitmq_client import rabbitmq
from services.blocked_contacts_service import is_contact_blocked, get_blocked_phone_suffixes, is_phone_in_blocked_suffixes
from .common import get_db, parse_integration_uuid

router = APIRouter()


def _resolve_followup_delay_seconds(mapping, original_followup, base_trigger) -> int:
    """Calcula o atraso em segundos para o follow-up a partir do mapeamento ou do disparo original."""
    if mapping:
        fu_value = getattr(mapping, "followup_delay_value", 0) or 0
        fu_unit = getattr(mapping, "followup_delay_unit", "minutes") or "minutes"
        return fu_value * 3600 if fu_unit == "hours" else fu_value * 60
    if original_followup and original_followup.scheduled_time and base_trigger.scheduled_time:
        t1_naive = original_followup.scheduled_time.replace(tzinfo=None)
        t2_naive = base_trigger.scheduled_time.replace(tzinfo=None)
        return max(int((t1_naive - t2_naive).total_seconds()), 0)
    return 1800  # padrão 30 minutos


def _get_active_mapping_for_trigger(db: Session, trigger: models.ScheduledTrigger):
    """Busca o mapeamento ativo de evento correspondente ao disparo."""
    if not trigger.integration_id:
        return None
    try:
        uuid_integration_id = uuid.UUID(str(trigger.integration_id))
        return db.query(models.WebhookEventMapping).filter(
            models.WebhookEventMapping.integration_id == uuid_integration_id,
            models.WebhookEventMapping.event_type == trigger.event_type,
            models.WebhookEventMapping.is_active == True
        ).first()
    except ValueError:
        return None


@router.post("/{integration_id}/dispatches/{dispatch_id}/play", summary="Disparar agora um agendamento")
async def play_dispatch(
    integration_id: str,
    dispatch_id: int,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    uuid_obj = parse_integration_uuid(integration_id, detail="Invalid integration_id UUID")

    trigger = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.id == dispatch_id,
        models.ScheduledTrigger.client_id == x_client_id,
        cast(models.ScheduledTrigger.integration_id, String) == str(uuid_obj)
    ).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Dispatch not found for this integration")
    if is_contact_blocked(db, x_client_id, trigger.contact_phone):
        raise HTTPException(
            status_code=400,
            detail=f"O contato ({trigger.contact_phone}) está bloqueado na Blacklist e não pode receber novos disparos."
        )

    from services.bussola_pdf_service import ensure_trigger_document_link
    from services.platform_invite_service import ensure_trigger_platform_invite
    from services.bussola_invite_service import ensure_trigger_bussola_invite
    repaired_components = ensure_trigger_document_link(db, trigger)
    repaired_components, priv_msg, proc_data = await ensure_trigger_platform_invite(db, trigger, repaired_components)
    repaired_components, priv_msg, proc_data = await ensure_trigger_bussola_invite(db, trigger, repaired_components)

    new_trigger = models.ScheduledTrigger(
        client_id=trigger.client_id,
        funnel_id=trigger.funnel_id,
        contact_phone=trigger.contact_phone,
        contact_name=trigger.contact_name,
        conversation_id=trigger.conversation_id,
        chatwoot_account_id=trigger.chatwoot_account_id,
        chatwoot_contact_id=trigger.chatwoot_contact_id,
        chatwoot_inbox_id=trigger.chatwoot_inbox_id,
        status='processing',
        scheduled_time=datetime.now(timezone.utc),
        template_name=trigger.template_name,
        template_language=trigger.template_language,
        template_components=repaired_components,
        private_message=priv_msg,
        private_message_delay=trigger.private_message_delay,
        private_message_concurrency=trigger.private_message_concurrency,
        is_bulk=False,
        publish_external_event=True,
        event_type=trigger.event_type or 'manual_retry',
        integration_id=trigger.integration_id,
        chatwoot_label=trigger.chatwoot_label,
        is_free_message=trigger.is_free_message,
        processed_data=proc_data,
        parent_id=None
    )

    db.add(new_trigger)
    db.commit()
    db.refresh(new_trigger)

    original_followup = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.parent_id == trigger.id,
        models.ScheduledTrigger.is_followup == True
    ).first()
    mapping = _get_active_mapping_for_trigger(db, trigger)

    has_followup_config = bool(
        original_followup or (mapping and getattr(mapping, "followup_active", False) and mapping.followup_template_name)
    )

    if has_followup_config:
        fu_delay_sec = _resolve_followup_delay_seconds(mapping, original_followup, trigger)
        fu_scheduled_time = datetime.now(timezone.utc) + timedelta(seconds=fu_delay_sec)
        fu_template_name = mapping.followup_template_name if mapping else (original_followup.template_name if original_followup else None)
        fu_components = original_followup.template_components if original_followup else (mapping.followup_variables_mapping if mapping else None)
        fu_cost = mapping.cost_per_message if mapping else (original_followup.cost_per_unit if original_followup else 0.35)

        if fu_template_name:
            fu_idempotency_key = f"fu_play_{new_trigger.id}_{hashlib.md5(str(fu_scheduled_time).encode()).hexdigest()[:8]}"
            new_followup = models.ScheduledTrigger(
                scheduled_time=fu_scheduled_time,
                status="queued",
                contact_name=new_trigger.contact_name,
                contact_phone=new_trigger.contact_phone,
                template_name=fu_template_name,
                template_components=fu_components,
                template_language=new_trigger.template_language or "pt_BR",
                client_id=new_trigger.client_id,
                product_name=new_trigger.product_name,
                private_message="true",
                publish_external_event=True,
                chatwoot_label=new_trigger.chatwoot_label,
                is_free_message=False,
                cost_per_unit=fu_cost or 0.35,
                sent_as="TEMPLATE",
                event_type=new_trigger.event_type,
                integration_id=new_trigger.integration_id,
                funnel_id=None,
                is_bulk=False,
                is_followup=True,
                parent_id=new_trigger.id,
                idempotency_key=fu_idempotency_key,
                skip_block_check=True
            )
            db.add(new_followup)
            db.commit()
            logger.info(f"⏳ [PLAY-FOLLOWUP] Novo follow-up #{new_followup.id} criado para clone #{new_trigger.id} as {fu_scheduled_time}")

    logger.info(f"📤 [PLAY-CLONE] Novo disparo criado: ID {new_trigger.id} (Original: {trigger.id}) | Phone {new_trigger.contact_phone}")
    await rabbitmq.publish("zapvoice_funnel_executions", {
        "trigger_id": new_trigger.id,
        "funnel_id": new_trigger.funnel_id,
        "conversation_id": new_trigger.conversation_id,
        "contact_phone": new_trigger.contact_phone
    })

    return {"status": "success", "message": "Novo disparo criado e enviado para a fila.", "new_id": new_trigger.id}


@router.delete("/{integration_id}/dispatches/{dispatch_id}", summary="Cancelar/Excluir um agendamento")
def cancel_dispatch(
    integration_id: str,
    dispatch_id: int,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    uuid_obj = parse_integration_uuid(integration_id, detail="Invalid integration_id UUID")

    trigger = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.id == dispatch_id,
        models.ScheduledTrigger.client_id == x_client_id,
        cast(models.ScheduledTrigger.integration_id, String) == str(uuid_obj)
    ).first()

    if not trigger:
        raise HTTPException(status_code=404, detail="Dispatch not found for this integration")

    db.query(models.MessageStatus).filter(models.MessageStatus.trigger_id == dispatch_id).delete(synchronize_session=False)
    db.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.parent_id == dispatch_id).delete(synchronize_session=False)
    db.delete(trigger)
    db.commit()
    return {"status": "success"}


@router.post("/{integration_id}/dispatches/bulk-play", summary="Disparar múltiplos agendamentos em massa")
async def bulk_play_dispatches(
    integration_id: str,
    dispatch_ids: List[int],
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    uuid_obj = parse_integration_uuid(integration_id, detail="Invalid integration_id UUID")

    triggers = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.id.in_(dispatch_ids),
        models.ScheduledTrigger.client_id == x_client_id,
        cast(models.ScheduledTrigger.integration_id, String) == str(uuid_obj)
    ).all()

    blocked_suffixes = get_blocked_phone_suffixes(db, x_client_id)

    count = 0
    blocked_count = 0
    for trigger in triggers:
        if is_phone_in_blocked_suffixes(trigger.contact_phone, blocked_suffixes):
            blocked_count += 1
            trigger.status = "cancelled"
            trigger.failure_reason = "Contato bloqueado na Blacklist (envios suspensos)"
            continue

        trigger.status = "processing"
        trigger.scheduled_time = datetime.now(timezone.utc)
        trigger.publish_external_event = True
        await rabbitmq.publish("zapvoice_funnel_executions", {
            "trigger_id": trigger.id,
            "funnel_id": trigger.funnel_id,
            "conversation_id": trigger.conversation_id,
            "contact_phone": trigger.contact_phone
        })
        count += 1

        followup = db.query(models.ScheduledTrigger).filter(
            models.ScheduledTrigger.parent_id == trigger.id,
            models.ScheduledTrigger.is_followup == True
        ).first()
        mapping = _get_active_mapping_for_trigger(db, trigger)

        has_followup_config = bool(
            followup or (mapping and getattr(mapping, "followup_active", False) and mapping.followup_template_name)
        )

        if has_followup_config:
            fu_delay_sec = _resolve_followup_delay_seconds(mapping, followup, trigger)
            fu_scheduled_time = datetime.now(timezone.utc) + timedelta(seconds=fu_delay_sec)

            if followup:
                followup.status = "queued"
                followup.scheduled_time = fu_scheduled_time
                logger.info(f"⏳ [BULK-PLAY-FOLLOWUP] Reagendado follow-up #{followup.id} para trigger #{trigger.id} as {fu_scheduled_time}")
            else:
                fu_template_name = mapping.followup_template_name if mapping else None
                fu_components = mapping.followup_variables_mapping if mapping else None
                fu_cost = mapping.cost_per_message if mapping else 0.35
                if fu_template_name:
                    fu_idempotency_key = f"fu_bulk_{trigger.id}_{hashlib.md5(str(fu_scheduled_time).encode()).hexdigest()[:8]}"
                    new_followup = models.ScheduledTrigger(
                        scheduled_time=fu_scheduled_time,
                        status="queued",
                        contact_name=trigger.contact_name,
                        contact_phone=trigger.contact_phone,
                        template_name=fu_template_name,
                        template_components=fu_components,
                        template_language=trigger.template_language or "pt_BR",
                        client_id=trigger.client_id,
                        product_name=trigger.product_name,
                        private_message="true",
                        publish_external_event=True,
                        chatwoot_label=trigger.chatwoot_label,
                        is_free_message=False,
                        cost_per_unit=fu_cost or 0.35,
                        sent_as="TEMPLATE",
                        event_type=trigger.event_type,
                        integration_id=trigger.integration_id,
                        funnel_id=None,
                        is_bulk=False,
                        is_followup=True,
                        parent_id=trigger.id,
                        idempotency_key=fu_idempotency_key,
                        skip_block_check=True
                    )
                    db.add(new_followup)
                    logger.info(f"⏳ [BULK-PLAY-FOLLOWUP] Criado novo follow-up #{new_followup.id} para trigger #{trigger.id} as {fu_scheduled_time}")

    db.commit()
    if count == 0 and blocked_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Todos os {blocked_count} disparo(s) selecionados pertencem a contatos bloqueados na Blacklist."
        )
    return {"status": "success", "triggered_count": count, "blocked_count": blocked_count}


@router.post("/{integration_id}/dispatches/bulk-delete", summary="Excluir múltiplos agendamentos em massa")
async def bulk_delete_dispatches(
    integration_id: str,
    request: schemas.BulkDeleteRequest,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dispatch_ids = request.ids
    uuid_obj = parse_integration_uuid(integration_id, detail="Invalid integration_id UUID")

    valid_ids_query = db.query(models.ScheduledTrigger.id).filter(
        models.ScheduledTrigger.id.in_(dispatch_ids),
        models.ScheduledTrigger.client_id == x_client_id,
        cast(models.ScheduledTrigger.integration_id, String) == str(uuid_obj)
    )
    valid_ids = [row[0] for row in valid_ids_query.all()]
    if not valid_ids:
        return {"status": "success", "deleted_count": 0}

    db.query(models.MessageStatus).filter(models.MessageStatus.trigger_id.in_(valid_ids)).delete(synchronize_session=False)
    db.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.parent_id.in_(valid_ids)).delete(synchronize_session=False)
    deleted_count = db.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.id.in_(valid_ids)).delete(synchronize_session=False)
    db.commit()
    logger.info(f"🗑️ [BULK DELETE] {deleted_count} disparos removidos.")
    return {"status": "success", "deleted_count": deleted_count}
