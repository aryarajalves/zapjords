from fastapi import APIRouter, Depends, HTTPException, Request, Query, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, not_, cast, String, text
from typing import List, Optional
from datetime import datetime, timezone
import asyncio
import math
import threading
import uuid
import models, schemas
from database import SessionLocal
from core.deps import get_current_user, get_validated_client_id
from core.logger import logger
from services.leads import upsert_webhook_lead
from services.manychat_retry import run_manychat_retry_batch as _run_manychat_retry_batch
from services.webhooks import parse_webhook_payload, replace_variables_in_string, compute_dynamic_manychat_tag, process_webhook_automation
from services.webhooks_execution import execute_webhook_resend_logic, process_bulk_resend_task
from core.utils import robust_extract_labels

router = APIRouter()

# Limita consultas pesadas simultâneas ao histórico para nunca esgotar o pool global do banco
HISTORY_MAX_CONCURRENT_QUERIES = 10
_HISTORY_QUERY_SEMAPHORE = threading.BoundedSemaphore(HISTORY_MAX_CONCURRENT_QUERIES)


def _acquire_history_query_slot():
    acquired = _HISTORY_QUERY_SEMAPHORE.acquire(timeout=20.0)
    if not acquired:
        logger.warning("⚠️ [HISTORY] Limite de consultas simultâneas ao histórico atingido (10).")
        raise HTTPException(
            status_code=429,
            detail="Muitas consultas simultâneas ao histórico. Aguarde alguns segundos e tente novamente.",
        )
    try:
        yield
    finally:
        _HISTORY_QUERY_SEMAPHORE.release()

class RetryManyChatRequest(BaseModel):
    history_ids: Optional[List[int]] = None


def _resolve_manychat_tag(m_obj, fallback_tag: Optional[str] = None) -> Optional[str]:
    if not m_obj:
        return fallback_tag
    if getattr(m_obj, "manychat_tag_automation", False):
        return compute_dynamic_manychat_tag(m_obj)
    mc_tag = getattr(m_obj, "manychat_tag", None) or fallback_tag
    start_date = getattr(m_obj, "manychat_start_date", None)
    alt_tag = getattr(m_obj, "manychat_tag_alternative", None)
    if start_date and alt_tag:
        start_date_utc = start_date if start_date.tzinfo is not None else start_date.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) >= start_date_utc:
            mc_tag = alt_tag
    return mc_tag


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/{integration_id}/history", response_model=schemas.WebhookHistoryPaginatedResponse, summary="Listar histórico de recebimento")
def list_webhook_history(
    integration_id: str,
    page: Optional[int] = Query(None, ge=1),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, max_length=200),
    status: Optional[str] = Query(None, max_length=120),
    event_type: Optional[str] = Query(None, max_length=120),
    mapping: Optional[str] = Query(None, max_length=20),
    stress_test: Optional[str] = Query(None, max_length=20),
    date: Optional[str] = Query(None, max_length=20, description="Filtro de data (YYYY-MM-DD no fuso America/Sao_Paulo)"),
    delivery_status: Optional[str] = Query(None, max_length=30, description="Filtro por entrega no WhatsApp: delivered, pending, failed"),
    manychat_status: Optional[str] = Query(None, max_length=30, description="Filtro por status da integração ManyChat: failed, failed_other, success, pending, skipped"),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    _slot: None = Depends(_acquire_history_query_slot),
):
    page = page if isinstance(page, int) and page >= 1 else None
    skip = max(0, skip) if isinstance(skip, int) else 0
    limit = max(1, min(limit, 100)) if isinstance(limit, int) else 20
    search = search if isinstance(search, str) else None
    status = status if isinstance(status, str) else None
    event_type = event_type if isinstance(event_type, str) else None
    mapping = mapping if isinstance(mapping, str) else None
    stress_test = stress_test if isinstance(stress_test, str) else None
    date = date if isinstance(date, str) else None
    delivery_status = delivery_status if isinstance(delivery_status, str) else None
    manychat_status = manychat_status if isinstance(manychat_status, str) else None

    eff_page = page if page is not None else (skip // limit) + 1
    offset = (page - 1) * limit if page is not None else skip

    try:
        uuid_obj = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")

    integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id
    ).first()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")

    event_types = [
        r[0] for r in db.query(models.WebhookHistory.event_type)
        .filter(
            models.WebhookHistory.integration_id == uuid_obj,
            models.WebhookHistory.event_type.isnot(None),
            models.WebhookHistory.event_type != "",
        )
        .distinct()
        .order_by(models.WebhookHistory.event_type.asc())
        .all()
    ]

    query = db.query(models.WebhookHistory).filter(
        models.WebhookHistory.integration_id == uuid_obj
    )

    eff_event_type = (event_type or status or "").strip()
    if eff_event_type:
        query = query.filter(models.WebhookHistory.event_type == eff_event_type)

    if mapping and mapping.strip().lower() in ("mapped", "unmapped"):
        is_unmapped = and_(
            models.WebhookHistory.status == "skipped",
            or_(
                models.WebhookHistory.error_message.ilike("%mapeamento%"),
                models.WebhookHistory.error_message.ilike("%mapping%"),
            ),
        )
        if mapping.strip().lower() == "unmapped":
            query = query.filter(is_unmapped)
        else:
            query = query.filter(not_(is_unmapped))

    if stress_test and stress_test.strip().lower() in ("only", "exclude"):
        is_stress_expr = or_(
            cast(models.WebhookHistory.processed_data, String).ilike('%"is_stress_test": true%'),
            cast(models.WebhookHistory.processed_data, String).ilike('%"is_stress_test":true%'),
        )
        if stress_test.strip().lower() == "only":
            query = query.filter(models.WebhookHistory.processed_data.isnot(None), is_stress_expr)
        else:
            query = query.filter(or_(models.WebhookHistory.processed_data.is_(None), not_(is_stress_expr)))

    if manychat_status and manychat_status.strip().lower() in ("failed", "error", "failed_other", "success", "pending", "skipped"):
        mc_filter = manychat_status.strip().lower()
        mc_status_col = models.WebhookHistory.processed_data["manychat_sync"]["status"].as_string()
        mc_error_col = models.WebhookHistory.processed_data["manychat_sync"]["error"].as_string()
        mc_has_error = or_(
            mc_status_col.in_(["failed", "partial_success"]),
            and_(mc_error_col.isnot(None), mc_error_col != "", mc_error_col != "null"),
        )
        if mc_filter in ("failed", "error"):
            query = query.filter(
                models.WebhookHistory.processed_data.isnot(None),
                mc_has_error,
            )
        elif mc_filter == "failed_other":
            is_invalid_or_missing_phone_expr = or_(
                mc_error_col.ilike("%telefone ausente ou inv%"),
                mc_error_col.ilike("%sem n%mero%"),
                mc_error_col.ilike("%missing phone%"),
                mc_error_col.ilike("%no phone%"),
                mc_error_col.ilike("%not a valid whatsapp id%"),
                mc_error_col.ilike("%whatsapp id%inv%lido%"),
                mc_error_col.ilike("%n%mero%inv%lido%"),
                mc_error_col.ilike("%invalid phone%"),
            )
            query = query.filter(
                models.WebhookHistory.processed_data.isnot(None),
                mc_has_error,
                or_(mc_error_col.is_(None), not_(is_invalid_or_missing_phone_expr)),
            )
        else:
            query = query.filter(
                models.WebhookHistory.processed_data.isnot(None),
                mc_status_col == mc_filter,
            )

    if search and search.strip():
        search = search.strip()
        search_digits = "".join(filter(str.isdigit, search))

        filters = [
            cast(models.WebhookHistory.processed_data['name'], String).ilike(f"%{search}%"),
            cast(models.WebhookHistory.processed_data['phone'], String).ilike(f"%{search}%"),
            cast(models.WebhookHistory.payload, String).ilike(f"%{search}%")
        ]

        if search_digits and len(search_digits) > 5:
            filters.append(cast(models.WebhookHistory.processed_data['phone'], String).ilike(f"%{search_digits}%"))
            filters.append(cast(models.WebhookHistory.payload, String).ilike(f"%{search_digits}%"))

        query = query.filter(or_(*filters))

    if date and date.strip():
        try:
            import zoneinfo
            from datetime import timedelta, timezone as dt_tz
            brt = zoneinfo.ZoneInfo("America/Sao_Paulo")
            parsed_day = datetime.strptime(date.strip(), "%Y-%m-%d")
            start_brt = parsed_day.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=brt)
            end_brt = start_brt + timedelta(days=1)
            query = query.filter(
                models.WebhookHistory.created_at >= start_brt.astimezone(dt_tz.utc),
                models.WebhookHistory.created_at < end_brt.astimezone(dt_tz.utc),
            )
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de data inválido. Use YYYY-MM-DD.")

    from services.webhook_delivery_status import enrich_webhook_history_whatsapp_delivery
    ordered_query = query.order_by(models.WebhookHistory.created_at.desc(), models.WebhookHistory.id.desc())

    if delivery_status and delivery_status.strip():
        ds = delivery_status.strip().lower()
        total = 0
        page_items = []
        batch = []

        def _match_delivery(item) -> bool:
            wd = item.whatsapp_delivery or {}
            if ds == "delivered":
                return wd.get("delivered") is True
            if ds == "pending":
                return wd.get("status") in ("sent", "queued")
            if ds == "failed":
                return wd.get("status") in ("failed", "cancelled")
            return True

        for row in ordered_query.yield_per(200):
            batch.append(row)
            if len(batch) >= 200:
                enrich_webhook_history_whatsapp_delivery(db, uuid_obj, batch)
                for h in batch:
                    if _match_delivery(h):
                        if offset <= total < offset + limit:
                            page_items.append(h)
                        total += 1
                batch = []
        if batch:
            enrich_webhook_history_whatsapp_delivery(db, uuid_obj, batch)
            for h in batch:
                if _match_delivery(h):
                    if offset <= total < offset + limit:
                        page_items.append(h)
                    total += 1
    else:
        total = query.count()
        page_items = ordered_query.offset(offset).limit(limit).all()
        if page_items:
            enrich_webhook_history_whatsapp_delivery(db, uuid_obj, page_items)

    total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1
    return {
        "items": page_items,
        "total": total,
        "page": eff_page,
        "limit": limit,
        "total_pages": total_pages,
        "event_types": event_types,
    }

@router.put("/history/{history_id}", summary="Editar Payload do JSON do Histórico")
async def edit_webhook_history(
    history_id: int,
    request: Request,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    _slot: None = Depends(_acquire_history_query_slot),
):
    try:
        new_payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    history = db.query(models.WebhookHistory).filter(models.WebhookHistory.id == history_id).first()
    if not history:
        raise HTTPException(status_code=404, detail="Webhook history not found")

    integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == history.integration_id,
        models.WebhookIntegration.client_id == x_client_id
    ).first()
    if not integration:
        raise HTTPException(status_code=403, detail="Forbidden")

    parsed_data = parse_webhook_payload(integration.platform, new_payload)

    history.payload = new_payload
    history.processed_data = parsed_data
    db.commit()
    db.refresh(history)

    return {
        "status": "success", 
        "id": history.id,
        "processed_data": parsed_data, 
        "payload": new_payload,
        "event_type": history.event_type
    }

@router.post("/history/{history_id}/resend", summary="Reenviar um webhook do histórico")
async def resend_webhook(
    history_id: int,
    background_tasks: BackgroundTasks,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    _slot: None = Depends(_acquire_history_query_slot),
):
    result = await execute_webhook_resend_logic(history_id, x_client_id, db, background_tasks)
    if result.get("status") == "error":
        if "não encontrado" in result["message"]:
            raise HTTPException(status_code=404, detail=result["message"])
        raise HTTPException(status_code=403, detail=result["message"])
    return result

@router.post("/history/bulk-resend", summary="Reenviar múltiplos webhooks do histórico")
async def bulk_resend_webhook(
    history_ids: List[int],
    background_tasks: BackgroundTasks,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    _slot: None = Depends(_acquire_history_query_slot),
):
    background_tasks.add_task(process_bulk_resend_task, history_ids, x_client_id)
    return {
        "status": "success",
        "message": f"Processamento de {len(history_ids)} registros iniciado em segundo plano."
    }

@router.delete("/{integration_id}/history/clear", summary="Limpar todo o histórico de uma integração")
async def clear_webhook_history(
    integration_id: str,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    _slot: None = Depends(_acquire_history_query_slot),
):
    try:
        uuid_obj = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID")

    integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id
    ).first()

    if not integration:
        raise HTTPException(status_code=404, detail="Integração não encontrada")

    db.query(models.WebhookHistory).filter(
        models.WebhookHistory.integration_id == integration.id
    ).delete(synchronize_session=False)

    db.commit()
    try:
        from rabbitmq_client import rabbitmq
        import asyncio
        asyncio.create_task(rabbitmq.publish_event("webhook_history_cleared", {
            "integration_id": str(integration.id),
            "client_id": int(x_client_id)
        }))
    except Exception as ws_err:
        logger.warning(f"Erro ao emitir evento WS de clear webhook history: {ws_err}")
    return {"status": "success"}

@router.delete("/{integration_id}/history/{history_id}", summary="Excluir um registro de histórico")
async def delete_webhook_history(
    integration_id: str,
    history_id: int,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    _slot: None = Depends(_acquire_history_query_slot),
):
    history = db.query(models.WebhookHistory).join(
        models.WebhookIntegration,
        models.WebhookHistory.integration_id == models.WebhookIntegration.id
    ).filter(
        models.WebhookHistory.id == history_id,
        models.WebhookIntegration.client_id == x_client_id
    ).first()

    if not history:
        raise HTTPException(status_code=404, detail="Registro não encontrado")

    int_id_str = str(history.integration_id)
    db.delete(history)
    db.commit()
    try:
        from rabbitmq_client import rabbitmq
        import asyncio
        asyncio.create_task(rabbitmq.publish_event("webhook_history_deleted", {
            "history_ids": [history_id],
            "integration_id": int_id_str,
            "client_id": int(x_client_id)
        }))
    except Exception as ws_err:
        logger.warning(f"Erro ao emitir evento WS de delete webhook history: {ws_err}")
    return {"status": "success"}

@router.post("/{integration_id}/history/bulk-delete", summary="Excluir múltiplos registros")
async def bulk_delete_webhook_history(
    integration_id: str,
    request: Request,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    _slot: None = Depends(_acquire_history_query_slot),
):
    try:
        data = await request.json()
        history_ids = data.get("ids", [])
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    db.query(models.WebhookHistory).filter(
        models.WebhookHistory.id.in_(history_ids),
        models.WebhookHistory.integration_id.in_(
            db.query(models.WebhookIntegration.id).filter(models.WebhookIntegration.client_id == x_client_id)
        )
    ).delete(synchronize_session=False)

    db.commit()
    try:
        from rabbitmq_client import rabbitmq
        import asyncio
        asyncio.create_task(rabbitmq.publish_event("webhook_history_deleted", {
            "history_ids": history_ids,
            "integration_id": str(integration_id),
            "client_id": int(x_client_id)
        }))
    except Exception as ws_err:
        logger.warning(f"Erro ao emitir evento WS de bulk delete webhook history: {ws_err}")
    return {"status": "success"}

@router.post("/history/{history_id}/sync", summary="Sincronizar/Re-processar extração de dados")
async def sync_webhook_history(
    history_id: int,
    background_tasks: BackgroundTasks,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    _slot: None = Depends(_acquire_history_query_slot),
):
    history = db.query(models.WebhookHistory).filter(models.WebhookHistory.id == history_id).first()
    if not history:
        raise HTTPException(status_code=404, detail="Registro não encontrado")
        
    integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == history.integration_id,
        models.WebhookIntegration.client_id == x_client_id
    ).first()
    if not integration:
        raise HTTPException(status_code=403, detail="Forbidden")

    payload = history.payload
    parsed_data = parse_webhook_payload(integration.platform, payload)
    from services.webhooks_utils import apply_custom_mapping_to_parsed_data, extract_nested_custom_fields
    final_vars = apply_custom_mapping_to_parsed_data(payload, parsed_data, integration.custom_fields_mapping)
    custom_vars = extract_nested_custom_fields(payload, integration.custom_fields_mapping) if integration.custom_fields_mapping else {}
    
    # Merge custom mapping outputs to parsed_data dict
    parsed_data.update(final_vars)
    parsed_data["custom_fields"] = custom_vars
    parsed_data["name"] = final_vars.get("name")
    parsed_data["phone"] = final_vars.get("phone")
    parsed_data["email"] = final_vars.get("email")
    parsed_data["product_name"] = final_vars.get("product_name")
    parsed_data["price"] = final_vars.get("price")
    parsed_data["payment_method"] = final_vars.get("payment_method")
    
    history.processed_data = parsed_data
    history.event_type = parsed_data.get("event_type", "").lower()
    
    mapping_exists = db.query(models.WebhookEventMapping).filter(
        models.WebhookEventMapping.integration_id == integration.id,
        models.WebhookEventMapping.event_type == history.event_type
    ).first()
    
    # Fallback para 'outros' se não encontrar o específico
    if not mapping_exists and history.event_type != "outros":
        mapping_exists = db.query(models.WebhookEventMapping).filter(
            models.WebhookEventMapping.integration_id == integration.id,
            models.WebhookEventMapping.event_type == "outros"
        ).first()
    
    if mapping_exists and history.status == "ignored":
        history.status = "processed"
    elif not mapping_exists and history.status == "processed":
        history.status = "ignored"

    try:
        tag_list = []
        if mapping_exists:
            if mapping_exists.chatwoot_label:
                current_raw = robust_extract_labels(mapping_exists.chatwoot_label)
                if current_raw:
                    tag_list.extend([str(t).strip() for t in current_raw if t])
            if getattr(mapping_exists, "internal_tags", None):
                tag_list.extend([t.strip() for t in mapping_exists.internal_tags.split(',') if t.strip()])
            # Fallback para o Status Principal (event_type) se não houver tags configuradas
            if not tag_list and history.event_type:
                tag_list.append(history.event_type.replace("_", " ").title())
        
        tag = ", ".join(list(dict.fromkeys(tag_list))) if tag_list else None
        parsed_data["created_by_webhook"] = True
        parsed_data["webhook_name"] = integration.name

        # Respeita update_contact_on_trigger do mapeamento (default True quando não há mapeamento)
        should_update_contact = getattr(mapping_exists, "update_contact_on_trigger", True) if mapping_exists else True
        if should_update_contact:
            contact_save_fields = getattr(mapping_exists, "contact_save_fields", None) if mapping_exists else None
            upsert_webhook_lead(
                db, integration.client_id, integration.platform, parsed_data,
                event_time=history.created_at, force_time=True, tag=tag,
                contact_save_fields=contact_save_fields
            )

        # Atualiza as flags de automação no processed_data para o frontend saber o que exibir
        updated_data = dict(history.processed_data or {})
        is_mc_active = getattr(mapping_exists, "manychat_active", False) if mapping_exists else False
        updated_data["manychat_enabled"] = is_mc_active
        updated_data["private_note_enabled"] = bool(getattr(mapping_exists, "private_note", None)) if mapping_exists else False
        updated_data["chatwoot_label"] = getattr(mapping_exists, "chatwoot_label", []) if mapping_exists else []
        updated_data["free_message_enabled"] = getattr(mapping_exists, "send_as_free_message", False) if mapping_exists else False
        updated_data["internal_tags"] = getattr(mapping_exists, "internal_tags", "") if mapping_exists else ""
        
        history.processed_data = updated_data

        if mapping_exists and is_mc_active and parsed_data.get("phone"):
            from services.manychat import sync_to_manychat_and_update_history
            mc_name = replace_variables_in_string(mapping_exists.manychat_name or "{{name}}", history.payload, parsed_data)
            mc_phone = replace_variables_in_string(mapping_exists.manychat_phone or "{{phone}}", history.payload, parsed_data)
            
            mc_tag = _resolve_manychat_tag(mapping_exists)
            mc_cf = getattr(mapping_exists, "manychat_custom_field", None) or "telefone_whatsapp"
            background_tasks.add_task(
                sync_to_manychat_and_update_history,
                integration.client_id,
                mc_name,
                mc_phone,
                mc_tag,
                parsed_data.get("email"),
                history.id,
                custom_field_name=mc_cf,
            )

        # --- RE-EXECUTA AUTOMAÇÃO SE HOUVER MAPPING ---
        if mapping_exists:
            history.error_message = None # Limpa erro anterior
            background_tasks.add_task(
                process_webhook_automation,
                client_id=integration.client_id,
                mapping=mapping_exists,
                variables=parsed_data,
                history_id=history.id
            )
        
    except Exception as e:
        logger.error(f"Erro ao sincronizar lead: {e}")
        history.error_message = str(e)

    db.commit()
    db.refresh(history)
    return history

@router.post("/{integration_id}/history/sync-all", summary="Sincronizar todo o histórico da integração")
async def sync_all_webhook_history(
    integration_id: str,
    background_tasks: BackgroundTasks,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    _slot: None = Depends(_acquire_history_query_slot),
):
    try:
        uuid_obj = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID")

    integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id
    ).first()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")

    histories = db.query(models.WebhookHistory).filter(
        models.WebhookHistory.integration_id == uuid_obj
    ).order_by(models.WebhookHistory.created_at.asc()).all()

    # --- DEDUPLICAÇÃO E UNIFICAÇÃO RETROATIVA EM LOTE (SINCRONIZAR TUDO) ---
    # Identifica e agrupa registros que ocorreram a menos de 60s do registro original do mesmo contato/evento
    parsed_histories = []
    for h in histories:
        if not h.payload:
            continue
        try:
            p_data = parse_webhook_payload(integration.platform, h.payload)
            from services.webhooks_utils import apply_custom_mapping_to_parsed_data
            f_vars = apply_custom_mapping_to_parsed_data(h.payload, p_data, integration.custom_fields_mapping)
            phone = f_vars.get("phone")
            evt = p_data.get("event_type", "").lower() if p_data.get("event_type") else "outros"
            parsed_histories.append({
                "history": h,
                "phone": phone,
                "event_type": evt,
                "created_at": h.created_at
            })
        except Exception:
            continue

    to_delete = []
    consolidated = []

    for ph in parsed_histories:
        h = ph["history"]
        phone = ph["phone"]
        evt = ph["event_type"]
        created_at = ph["created_at"]

        if not phone:
            consolidated.append(h)
            continue

        # Procura se existe algum registro consolidado que seja do mesmo telefone, mesmo evento,
        # e cuja diferença de tempo seja menor ou igual a 60 segundos
        found_parent = None
        for parent in consolidated:
            parent_ph = next((x for x in parsed_histories if x["history"].id == parent.id), None)
            if parent_ph and parent_ph["phone"] == phone and parent_ph["event_type"] == evt:
                diff = abs((created_at - parent.created_at).total_seconds())
                if diff <= 60:
                    found_parent = parent
                    break

        if found_parent:
            # Se achou um pai correspondente nos últimos 60 segundos, incrementa o contador e agenda deleção do atual
            found_parent.duplicate_count = (found_parent.duplicate_count or 0) + (h.duplicate_count or 0) + 1
            to_delete.append(h)
        else:
            consolidated.append(h)

    # Executa a deleção física dos duplicados para limpar a interface e dados redundantes
    if to_delete:
        for h_del in to_delete:
            db.delete(h_del)
        db.commit()
        logger.info(f"🧹 [SYNC-ALL-DEDUP] {len(to_delete)} registros de webhook duplicados unificados e deletados.")

    # Prossegue o fluxo apenas com a lista de registros consolidados
    histories = consolidated

    mappings = db.query(models.WebhookEventMapping).filter(
        models.WebhookEventMapping.integration_id == uuid_obj
    ).all()
    
    # --- AUTO-FIX: Limpeza de etiquetas bugadas nos mapeamentos ---
    for m in mappings:
        if m.chatwoot_label:
            cleaned = robust_extract_labels(m.chatwoot_label)
            if cleaned != m.chatwoot_label:
                m.chatwoot_label = cleaned
    db.flush()

    mapping_event_types = {m.event_type.lower() for m in mappings}

    count = 0
    for history in histories:
        try:
            if not history.payload: continue
            parsed_data = parse_webhook_payload(integration.platform, history.payload)
            from services.webhooks_utils import apply_custom_mapping_to_parsed_data, extract_nested_custom_fields
            final_vars = apply_custom_mapping_to_parsed_data(history.payload, parsed_data, integration.custom_fields_mapping)
            custom_vars = extract_nested_custom_fields(history.payload, integration.custom_fields_mapping) if integration.custom_fields_mapping else {}
            
            parsed_data.update(final_vars)
            parsed_data["custom_fields"] = custom_vars
            parsed_data["name"] = final_vars.get("name")
            parsed_data["phone"] = final_vars.get("phone")
            parsed_data["email"] = final_vars.get("email")
            parsed_data["product_name"] = final_vars.get("product_name")
            parsed_data["price"] = final_vars.get("price")
            parsed_data["payment_method"] = final_vars.get("payment_method")
            
            prev_manychat_sync = (history.processed_data or {}).get("manychat_sync")
            if prev_manychat_sync:
                parsed_data["manychat_sync"] = prev_manychat_sync

            history.processed_data = parsed_data
            history.event_type = parsed_data.get("event_type", "").lower()

            # Atualiza error_message se ela referencia um event_type desatualizado
            if (history.error_message
                    and "Nenhum mapeamento encontrado para o evento:" in history.error_message
                    and history.error_message != f"Nenhum mapeamento encontrado para o evento: {history.event_type}"):
                history.error_message = f"Nenhum mapeamento encontrado para o evento: {history.event_type}"

            if history.event_type in mapping_event_types and history.status == "ignored":
                history.status = "processed"
            elif history.event_type not in mapping_event_types and history.status == "processed":
                history.status = "ignored"

            # --- AUTO-FIX: Registros 'pending' sem mapeamento ativo → 'skipped' ---
            # Cobre webhooks de teste gravados antes da correção do endpoint /test
            if history.status == "pending":
                active_mapping = next(
                    (m for m in mappings
                     if m.event_type.lower() == history.event_type
                     and getattr(m, "is_active", True)),
                    None
                )
                if not active_mapping:
                    history.status = "skipped"
                    history.error_message = (
                        f"Nenhum mapeamento encontrado para o evento: {history.event_type}"
                    )
                    logger.info(f"🔄 [SYNC-ALL] Histórico #{history.id} reclassificado: pending → skipped (sem mapeamento ativo)")

            if (history.status == "error" and history.error_message and "Telefone Ausente" in history.error_message and parsed_data.get("phone")):
                if history.event_type in mapping_event_types:
                    history.status = "processed"
                else:
                    history.status = "ignored"
                history.error_message = None

            if parsed_data.get("phone"):
                parsed_data["created_by_webhook"] = True
                parsed_data["webhook_name"] = integration.name
                # 1. Identifica o mapeamento correspondente (com fallback para outros)
                m_obj = next((m for m in mappings if m.event_type.lower() == history.event_type), None)
                if not m_obj and history.event_type != "outros":
                    m_obj = next((m for m in mappings if m.event_type.lower() == "outros"), None)

                if m_obj:
                    is_mc_active = getattr(m_obj, "manychat_active", False)
                    tag_list = []

                    if m_obj.chatwoot_label:
                        current_raw = robust_extract_labels(m_obj.chatwoot_label)
                        if current_raw:
                            tag_list.extend([str(t).strip() for t in current_raw if t])
                    if getattr(m_obj, "internal_tags", None):
                        tag_list.extend([t.strip() for t in m_obj.internal_tags.split(',') if t.strip()])
                    # Fallback para o Status Principal (event_type) se não houver tags configuradas
                    if not tag_list and history.event_type:
                        tag_list.append(history.event_type.replace("_", " ").title())

                    tag = ", ".join(list(dict.fromkeys(tag_list))) if tag_list else None

                    # Respeita update_contact_on_trigger do mapeamento
                    if getattr(m_obj, "update_contact_on_trigger", True):
                        upsert_webhook_lead(
                            db, integration.client_id, integration.platform, parsed_data,
                            event_time=history.created_at, force_time=True, tag=tag,
                            contact_save_fields=getattr(m_obj, "contact_save_fields", None)
                        )

                    # Garante que as flags de automação sejam salvas
                    updated_data = dict(history.processed_data or {})
                    updated_data["manychat_enabled"] = is_mc_active
                    updated_data["private_note_enabled"] = bool(getattr(m_obj, "private_note", None))
                    
                    # Auto-fix na extração do histórico
                    raw_labels = getattr(m_obj, "chatwoot_label", [])
                    updated_data["chatwoot_label"] = robust_extract_labels(raw_labels)
                    
                    updated_data["free_message_enabled"] = getattr(m_obj, "send_as_free_message", False)
                    updated_data["internal_tags"] = getattr(m_obj, "internal_tags", "") if m_obj else ""
                    history.processed_data = updated_data

                    mc_prev_status = (updated_data.get("manychat_sync") or {}).get("status")
                    if is_mc_active and mc_prev_status != "success":
                        from services.manychat import sync_to_manychat_and_update_history
                        mc_name = replace_variables_in_string(m_obj.manychat_name or "{{name}}", history.payload, parsed_data)
                        mc_phone = replace_variables_in_string(m_obj.manychat_phone or "{{phone}}", history.payload, parsed_data)
                        mc_tag = _resolve_manychat_tag(m_obj)
                        mc_cf = getattr(m_obj, "manychat_custom_field", None) or "telefone_whatsapp"
                        if mc_tag:
                            background_tasks.add_task(
                                sync_to_manychat_and_update_history,
                                integration.client_id,
                                mc_name,
                                mc_phone,
                                mc_tag,
                                parsed_data.get("email"),
                                history.id,
                                custom_field_name=mc_cf,
                            )
                else:
                    # Sem mapeamento → atualiza o lead sem tags (comportamento padrão)
                    upsert_webhook_lead(db, integration.client_id, integration.platform, parsed_data, event_time=history.created_at, force_time=True, contact_save_fields=None)
            
            count += 1
        except Exception as e:
            logger.error(f"Error syncing history {history.id}: {e}")

    db.commit()

    return {"status": "success", "synced_count": count}


@router.post("/{integration_id}/history/retry-manychat", summary="Re-tentar integração ManyChat para contatos com falha")
async def retry_manychat_history(
    integration_id: str,
    background_tasks: BackgroundTasks,
    body: Optional[RetryManyChatRequest] = None,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    try:
        uuid_obj = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")

    integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id,
    ).first()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")

    mappings = db.query(models.WebhookEventMapping).filter(
        models.WebhookEventMapping.integration_id == uuid_obj
    ).all()

    query = db.query(models.WebhookHistory).filter(
        models.WebhookHistory.integration_id == uuid_obj
    )

    selected_ids = [hid for hid in (body.history_ids or []) if isinstance(hid, int)] if body else []
    if selected_ids:
        query = query.filter(models.WebhookHistory.id.in_(selected_ids))
    else:
        mc_status_col = models.WebhookHistory.processed_data["manychat_sync"]["status"].as_string()
        mc_error_col = models.WebhookHistory.processed_data["manychat_sync"]["error"].as_string()
        query = query.filter(
            models.WebhookHistory.processed_data.isnot(None),
            or_(
                mc_status_col.in_(["failed", "partial_success"]),
                and_(mc_error_col.isnot(None), mc_error_col != "", mc_error_col != "null"),
            ),
        )

    histories = query.order_by(models.WebhookHistory.created_at.desc(), models.WebhookHistory.id.desc()).all()

    tasks_payload = []
    skipped_count = 0
    for history in histories:
        try:
            payload = history.payload or {}
            processed = dict(history.processed_data or {})
            parsed_data = parse_webhook_payload(integration.platform, payload) if payload else {}
            merged_data = {**parsed_data, **{k: v for k, v in processed.items() if k not in ("manychat_sync",)}}

            ev_type = (history.event_type or merged_data.get("event_type") or "").lower()
            m_obj = next((m for m in mappings if (m.event_type or "").lower() == ev_type), None)
            if not m_obj and ev_type != "outros":
                m_obj = next((m for m in mappings if (m.event_type or "").lower() == "outros"), None)

            prev_mc = processed.get("manychat_sync") or {}
            prev_tag = (prev_mc.get("tag") or {}).get("name")
            if m_obj and getattr(m_obj, "manychat_active", False):
                mc_name = replace_variables_in_string(m_obj.manychat_name or "{{name}}", payload, merged_data)
                mc_phone = replace_variables_in_string(m_obj.manychat_phone or "{{phone}}", payload, merged_data)
                mc_tag = _resolve_manychat_tag(m_obj, fallback_tag=prev_tag)
                mc_cf = getattr(m_obj, "manychat_custom_field", None) or "telefone_whatsapp"
            elif prev_tag:
                mc_name = merged_data.get("name") or ""
                mc_phone = merged_data.get("phone") or ""
                mc_tag = prev_tag
                mc_cf = "telefone_whatsapp"
            else:
                skipped_count += 1
                continue

            if not mc_phone or not mc_tag:
                skipped_count += 1
                continue

            tasks_payload.append({
                "client_id": integration.client_id,
                "name": mc_name,
                "phone": mc_phone,
                "tag": mc_tag,
                "email": merged_data.get("email"),
                "history_id": history.id,
                "custom_field_name": mc_cf,
            })
        except Exception as exc:
            skipped_count += 1
            logger.error(f"❌ [MANYCHAT-RETRY] Erro ao preparar histórico #{history.id}: {exc}")

    if not tasks_payload:
        return {
            "status": "empty",
            "queued_count": 0,
            "skipped_count": skipped_count,
            "message": "Nenhum contato com falha no ManyChat elegível para re-tentativa.",
        }

    background_tasks.add_task(_run_manychat_retry_batch, tasks_payload, str(uuid_obj))
    logger.info(
        f"🚀 [MANYCHAT-RETRY] {len(tasks_payload)} contato(s) enfileirado(s) para re-tentativa "
        f"na integração {uuid_obj} (ignorados: {skipped_count})."
    )
    return {
        "status": "started",
        "queued_count": len(tasks_payload),
        "skipped_count": skipped_count,
    }

@router.post("/{integration_id}/history/import", summary="Importar histórico de webhooks via JSON")
async def import_webhook_history(
    integration_id: str,
    payloads: List[dict],
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    _slot: None = Depends(_acquire_history_query_slot),
):
    try:
        uuid_obj = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID")

    integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id
    ).first()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")

    imported_count = 0
    for item in payloads:
        try:
            # Pode ser uma lista de WebhookHistory ou apenas payloads
            raw_payload = item.get("payload") if isinstance(item, dict) and "payload" in item else item
            if not raw_payload: continue
            
            parsed_data = parse_webhook_payload(integration.platform, raw_payload)
            
            # Tentar pegar data do payload ou usar agora
            created_at = datetime.now()
            if "created_at" in item:
                try: created_at = datetime.fromisoformat(item["created_at"].replace('Z', '+00:00'))
                except: pass
            
            new_history = models.WebhookHistory(
                integration_id=uuid_obj,
                payload=raw_payload,
                event_type=parsed_data.get("event_type", "outros").lower(),
                status="ignored", # Começa como ignorado até ser sincronizado
                processed_data=parsed_data,
                created_at=created_at
            )
            db.add(new_history)
            imported_count += 1
        except Exception as e:
            logger.error(f"Erro ao importar item: {e}")

    db.commit()
    return {"status": "success", "imported_count": imported_count}
