from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Body
from sqlalchemy.orm import Session
from typing import Optional
import models, schemas
from datetime import datetime, timezone
from core.deps import get_current_user, get_db, get_validated_client_id
from services.triggers_service import process_bulk_csv_logic
from services.utils.phone_utils import normalize_phone
from services.bulk_ab_test import normalize_ab_test_config
from services.bulk_utility_guard import build_utility_guard_config

router = APIRouter()

@router.post("/trigger-bulk", summary="Novo Disparo em Massa (CSV)")
async def trigger_bulk_send(
    funnel_id: Optional[int] = Form(None),
    template_name: Optional[str] = Form(None),
    csv_file: UploadFile = File(...),
    delay: int = Form(5),
    concurrency: int = Form(1),
    template_language: str = Form("pt_BR"),
    private_message: Optional[str] = Form(None),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Cria um agendamento de disparo em massa a partir de um arquivo CSV.
    """
    content = await csv_file.read()
    contacts = process_bulk_csv_logic(content.decode('utf-8'))
    
    if not contacts:
        raise HTTPException(status_code=400, detail="Nenhum contato válido encontrado no CSV")

    trigger = models.ScheduledTrigger(
        client_id=x_client_id,
        funnel_id=funnel_id,
        template_name=template_name,
        template_language=template_language,
        status='queued',
        delay_seconds=delay,
        concurrency_limit=concurrency,
        is_bulk=True,
        contacts_list=contacts,
        total_contacts=len(contacts),
        private_message=private_message,
        scheduled_time=datetime.now(timezone.utc)
    )
    
    db.add(trigger)
    db.commit()
    db.refresh(trigger)
    return trigger

@router.post("/funnels/{funnel_id}/trigger", summary="Disparar Funil (Individual)")
async def trigger_funnel_single(
    funnel_id: int,
    conversation_id: str = None,
    contact_name: str = "",
    contact_phone: str = "",
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Inicia a execução imediata de um funil para um único contato.
    """
    funnel = db.query(models.Funnel).get(funnel_id)
    if not funnel:
        raise HTTPException(status_code=404, detail="Funnel not found")

    trigger = models.ScheduledTrigger(
        client_id=x_client_id,
        funnel_id=funnel_id,
        conversation_id=int(conversation_id) if conversation_id and str(conversation_id).isdigit() else None,
        status='queued',
        is_bulk=False,
        contact_phone=contact_phone,
        contact_name=contact_name,
        contacts_list=[{
            "id": conversation_id,
            "meta": {"sender": {"name": contact_name, "phone_number": contact_phone}}
        }], 
        scheduled_time=datetime.now(timezone.utc)
    )
    
    db.add(trigger)
    db.commit()
    db.refresh(trigger)
    return trigger

@router.post("/funnels/{funnel_id}/trigger-bulk", summary="Disparar Funil em Massa (JSON)")
async def trigger_funnel_bulk_json(
    funnel_id: int,
    payload: dict = Body(...),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Inicia um funil para múltiplos contatos recebidos via JSON.
    """
    funnel = db.query(models.Funnel).get(funnel_id)
    if not funnel:
        raise HTTPException(status_code=404, detail="Funnel not found")

    conversations = payload.get("conversations", [])
    if not conversations:
        raise HTTPException(status_code=400, detail="Nenhum contato fornecido")

    schedule_at_str = payload.get("schedule_at")
    delay_seconds = payload.get("delay_seconds", 5)
    concurrency_limit = payload.get("concurrency_limit", 1)

    scheduled_time = datetime.now(timezone.utc)
    if schedule_at_str:
        try:
             scheduled_time = datetime.fromisoformat(schedule_at_str.replace('Z', '+00:00'))
        except ValueError: pass

    contacts_data = []
    for c in conversations:
        contacts_data.append({
            "id": c.get("id"),
            "meta": c.get("meta", {}),
            "inbox_id": c.get("inbox_id")
        })

    trigger = models.ScheduledTrigger(
        client_id=x_client_id,
        funnel_id=funnel_id,
        status='queued',
        is_bulk=True,
        contacts_list=contacts_data,
        total_contacts=len(contacts_data),
        scheduled_time=scheduled_time,
        delay_seconds=delay_seconds,
        concurrency_limit=concurrency_limit
    )
    db.add(trigger)
    db.commit()
    db.refresh(trigger)
    return trigger

@router.post("/bulk-send/register", summary="Registrar Envio (Histórico)")
async def register_bulk_send(
    payload: dict = Body(...),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    template_name = payload.get("template_name")
    total_sent = payload.get("total_sent", 0)
    total_failed = payload.get("total_failed", 0)
    contacts_list = payload.get("contacts_list", [])
    language = payload.get("language", "pt_BR")
    message_ids = payload.get("message_ids", [])

    formatted_contacts = []
    for c in contacts_list:
        if isinstance(c, str): formatted_contacts.append({"phone": c})
        else: formatted_contacts.append(c)

    trigger_id = payload.get("trigger_id")
    trigger = None

    if trigger_id:
        trigger = db.query(models.ScheduledTrigger).get(trigger_id)
        if trigger:
            trigger.status = 'completed'
            trigger.total_sent = total_sent
            trigger.total_failed = total_failed
            trigger.cost_per_unit = payload.get("cost_per_unit", 0.0)
            trigger.total_cost = 0.0 # Custo será preenchido pelos webhooks de entrega

    if not trigger:
        trigger = models.ScheduledTrigger(
            client_id=x_client_id,
            template_name=template_name,
            template_language=language,
            status='completed',
            is_bulk=True,
            contacts_list=formatted_contacts,
            total_contacts=len(formatted_contacts),
            total_sent=total_sent,
            total_failed=total_failed,
            cost_per_unit=payload.get("cost_per_unit", 0.0),
            total_cost=0.0,
            scheduled_time=datetime.now(timezone.utc),
            contact_labels=payload.get("contact_labels"),
            button_actions=payload.get("button_actions")
        )
        db.add(trigger)
    
    db.commit()
    db.refresh(trigger)

    if message_ids:
        template_body = None
        if template_name:
            try:
                tpl_cache = db.query(models.WhatsAppTemplateCache).filter(
                    models.WhatsAppTemplateCache.name == template_name,
                    models.WhatsAppTemplateCache.client_id == x_client_id
                ).first()
                if tpl_cache:
                    template_body = tpl_cache.body
            except Exception as e_cache:
                from core.logger import setup_logger
                setup_logger("Routers.Triggers.Bulk").error(f"Erro ao buscar template no cache: {e_cache}")

        for msg in message_ids:
            raw_msg_id = msg.get("message_id")
            clean_msg_id = raw_msg_id.replace("wamid.", "") if raw_msg_id else raw_msg_id
            content_val = template_body or (f"[Template: {template_name}]" if template_name else None)
            
            ms = models.MessageStatus(
                trigger_id=trigger.id,
                message_id=clean_msg_id,
                phone_number=msg.get("phone"),
                status="sent",
                message_type='TEMPLATE' if template_name else None,
                template_name=template_name,
                content=content_val
            )
            db.add(ms)
            
    failed_numbers = payload.get("failed_numbers", [])
    if failed_numbers:
        for fail_item in failed_numbers:
            phone = fail_item.get("phone") if isinstance(fail_item, dict) else fail_item
            reason = fail_item.get("reason", "Erro no envio em massa") if isinstance(fail_item, dict) else "Erro no envio em massa"
            ms = models.MessageStatus(trigger_id=trigger.id, phone_number=phone, status="failed", failure_reason=reason)
            db.add(ms)

    db.commit()
    return trigger

@router.post("/bulk-send/reserve", summary="Reservar ID para Envio")
async def reserve_bulk_send(
    payload: dict = Body(...),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    template_name = payload.get("template_name")
    contacts_list = payload.get("contacts_list", [])
    language = payload.get("language", "pt_BR")
    try:
        ab_test_config = normalize_ab_test_config(payload.get("ab_test_config"))
    except ValueError as e_ab:
        raise HTTPException(status_code=400, detail=str(e_ab))
    if ab_test_config and not template_name:
        template_name = ab_test_config["variants"][0]["template_name"]

    utility_guard = build_utility_guard_config(
        enabled=bool(payload.get("abort_on_utility_to_marketing")),
        template_name=template_name,
        template_category=payload.get("template_category"),
        ab_config=ab_test_config,
        db=db,
        client_id=x_client_id,
    )
    initial_processed_data = {"utility_guard": utility_guard} if utility_guard else {}

    formatted_contacts = []
    pending_numbers = []
    seen_phones = set()
    for c in contacts_list:
        raw_num = c if isinstance(c, str) else (c.get("phone") or c.get("telefone") or "")
        norm = normalize_phone(raw_num)
        if not norm or len(norm) < 8:
            continue
        if norm in seen_phones:
            continue
        seen_phones.add(norm)
        c_obj = dict(c) if isinstance(c, dict) else {"phone": norm}
        c_obj["phone"] = norm
        formatted_contacts.append(c_obj)
        pending_numbers.append(norm)

    max_dispatch_time = None
    max_dispatch_str = payload.get("max_dispatch_time")
    if max_dispatch_str:
        try:
            max_dispatch_time = datetime.fromisoformat(str(max_dispatch_str).replace('Z', '+00:00'))
        except (ValueError, TypeError):
            pass

    trigger = models.ScheduledTrigger(
        client_id=x_client_id,
        template_name=template_name,
        template_language=language,
        status='processing',
        is_bulk=True,
        contacts_list=formatted_contacts,
        total_contacts=len(formatted_contacts),
        pending_contacts=pending_numbers,
        processed_contacts=[],
        cost_per_unit=payload.get("cost_per_unit", 0.0),
        private_message=payload.get("private_message"),
        private_message_delay=payload.get("private_message_delay", 5),
        private_message_concurrency=payload.get("private_message_concurrency", 1),
        scheduled_time=datetime.now(timezone.utc),
        contact_labels=payload.get("contact_labels"),
        max_dispatch_time=max_dispatch_time,
        button_actions=payload.get("button_actions"),
        ab_test_config=ab_test_config,
        processed_data=initial_processed_data,
        invite_role=payload.get("invite_role", "aluno"),
        invite_duration_hours=int(payload.get("invite_duration_hours") or 0),
        invite_course_access=payload.get("invite_course_access"),
        **__import__("services.bussola_invite_service", fromlist=["extract_bussola_invite_columns"]).extract_bussola_invite_columns(payload)
    )
    db.add(trigger)
    db.commit()
    db.refresh(trigger)
    return trigger

@router.post("/bulk-send/schedule", summary="Agendar Envio Futuro")
async def schedule_bulk_send(
    payload: dict = Body(...),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    schedule_at_str = payload.get("schedule_at")
    if not schedule_at_str: raise HTTPException(status_code=400, detail="Schedule time is required")

    try: scheduled_time = datetime.fromisoformat(schedule_at_str.replace('Z', '+00:00'))
    except ValueError: raise HTTPException(status_code=400, detail="Invalid date format")

    max_dispatch_time = None
    max_dispatch_str = payload.get("max_dispatch_time")
    if max_dispatch_str:
        try:
            max_dispatch_time = datetime.fromisoformat(str(max_dispatch_str).replace('Z', '+00:00'))
        except (ValueError, TypeError):
            pass

    template_name = payload.get("template_name")
    language = payload.get("language", "pt_BR")
    contacts_list = payload.get("contacts_list", [])
    try:
        ab_test_config = normalize_ab_test_config(payload.get("ab_test_config"))
    except ValueError as e_ab:
        raise HTTPException(status_code=400, detail=str(e_ab))
    if ab_test_config and not template_name:
        template_name = ab_test_config["variants"][0]["template_name"]

    utility_guard = build_utility_guard_config(
        enabled=bool(payload.get("abort_on_utility_to_marketing")),
        template_name=template_name,
        template_category=payload.get("template_category"),
        ab_config=ab_test_config,
        db=db,
        client_id=x_client_id,
    )
    initial_processed_data = {"utility_guard": utility_guard} if utility_guard else {}
    
    formatted_contacts = []
    seen_phones = set()
    for c in contacts_list:
        raw_num = c if isinstance(c, str) else (c.get("phone") or c.get("telefone") or "")
        norm = normalize_phone(raw_num)
        if not norm or len(norm) < 8:
            continue
        if norm in seen_phones:
            continue
        seen_phones.add(norm)
        c_obj = dict(c) if isinstance(c, dict) else {"phone": norm}
        c_obj["phone"] = norm
        formatted_contacts.append(c_obj)

    trigger = models.ScheduledTrigger(
        client_id=x_client_id,
        template_name=template_name,
        template_language=language,
        status='queued',
        is_bulk=True,
        contacts_list=formatted_contacts,
        total_contacts=len(formatted_contacts),
        scheduled_time=scheduled_time,
        max_dispatch_time=max_dispatch_time,
        delay_seconds=payload.get("delay_seconds", 5),
        concurrency_limit=payload.get("concurrency_limit", 1),
        template_components=payload.get("components"),
        direct_message=payload.get("direct_message"),
        direct_message_params=payload.get("direct_message_params"),
        cost_per_unit=payload.get("cost_per_unit", 0.0),
        private_message=payload.get("private_message"),
        private_message_delay=payload.get("private_message_delay", 5),
        private_message_concurrency=payload.get("private_message_concurrency", 1),
        chatwoot_label=payload.get("chatwoot_label"),
        contact_labels=payload.get("contact_labels"),
        button_actions=payload.get("button_actions"),
        is_dynamic_label=payload.get("is_dynamic_label", False),
        dynamic_label_name=payload.get("dynamic_label_name"),
        exclusion_tags=payload.get("exclusion_tags"),
        exclusion_tag_mode=payload.get("exclusion_tag_mode", "OR"),
        exclusion_list=payload.get("exclusion_list"),
        ab_test_config=ab_test_config,
        processed_data=initial_processed_data,
        invite_role=payload.get("invite_role", "aluno"),
        invite_duration_hours=int(payload.get("invite_duration_hours") or 0),
        invite_course_access=payload.get("invite_course_access"),
        **__import__("services.bussola_invite_service", fromlist=["extract_bussola_invite_columns"]).extract_bussola_invite_columns(payload)
    )
    db.add(trigger)
    db.commit()


    remove_failures_id = payload.get("remove_failures_from_trigger_id")
    if remove_failures_id:
        orig_trigger = db.query(models.ScheduledTrigger).filter(
            models.ScheduledTrigger.id == remove_failures_id,
            models.ScheduledTrigger.client_id == x_client_id
        ).first()
        if orig_trigger:
            child_ids = [cid[0] for cid in db.query(models.ScheduledTrigger.id).filter(models.ScheduledTrigger.parent_id == orig_trigger.id).all()]
            all_trigger_ids = [orig_trigger.id] + child_ids

            # Marca (em vez de apagar) as mensagens com falha desses telefones que acabaram de
            # ser reenviados pelo relatório de falhas — o relatório continua mostrando o
            # contato normalmente, só que travado (failure_resolution='resent'), sem poder
            # repetir a ação nele. Os contadores do trigger original não são mais alterados:
            # a falha aconteceu de verdade e continua contando no histórico.
            now = datetime.now(timezone.utc)
            for c in formatted_contacts:
                phone_val = c.get("phone") if isinstance(c, dict) else c
                clean_phone = "".join(filter(str.isdigit, str(phone_val)))
                if clean_phone:
                    suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
                    db.query(models.MessageStatus).filter(
                        models.MessageStatus.trigger_id.in_(all_trigger_ids),
                        models.MessageStatus.status == 'failed',
                        models.MessageStatus.phone_number.like(f"%{suffix}")
                    ).update({
                        models.MessageStatus.failure_resolution: 'resent',
                        models.MessageStatus.failure_resolved_at: now
                    }, synchronize_session=False)
            db.commit()

    followups_data = payload.get("followups") or []
    if followups_data:
        from services.followup_service import create_followup_triggers
        create_followup_triggers(db, trigger, followups_data, x_client_id)

    db.refresh(trigger)
    return trigger
