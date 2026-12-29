from fastapi import APIRouter, Depends, HTTPException, Request, BackgroundTasks
import json
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
import uuid
import re
import models
from database import SessionLocal
from core.deps import get_current_user, get_validated_client_id
from core.logger import logger
from services.webhooks import parse_webhook_payload
from services.leads import upsert_webhook_lead
from services.lucroads_service import (
    forward_batch_to_lucroads,
    get_lucroads_config,
    get_lucroads_sync_status,
    run_lucroads_history_sync_job,
)
from services.utils.feedback_matcher import parse_feedback_filter_to_set
from services.webhook_history_filters import apply_webhook_history_filters

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/{integration_id}/discover-products", summary="Descobrir produtos no histórico")
def discover_integration_products(
    integration_id: str,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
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

    history = db.query(models.WebhookHistory).filter(models.WebhookHistory.integration_id == uuid_obj).all()
    discovered = set()

    for entry in history:
        payload = entry.payload
        if not payload: continue
        parsed = parse_webhook_payload(integration.platform, payload)
        product_name = parsed.get("product_name")
        is_bump = parsed.get("order_bump") or parsed.get("e_order_bump")

        if product_name and not is_bump:
            parts = [p.strip() for p in str(product_name).split('|')]
            for p in parts:
                p_clean = re.sub(r'\s*\([^)]*?(R\$|\$|€|£|BRL|USD|EUR|US\$|R\$ )[\d\.,\s]+[^)]*?\)', '', p)
                p_clean = re.sub(r'\s*-?\s*(R\$|\$|€|£|BRL|USD|EUR|US\$)\s*[\d\.,]+', '', p_clean).strip()
                if p_clean: discovered.add(p_clean)

    discovered_list = sorted(list(discovered))
    integration.discovered_products = discovered_list
    db.commit()
    return {"message": f"Descoberta concluída. {len(discovered_list)} produto(s) encontrado(s).", "discovered_products": discovered_list}

@router.post("/{integration_id}/test", summary="Testar Webhook", include_in_schema=False)
async def test_webhook_integration(
    integration_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    try:
        uuid_obj = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid integration_id UUID")
        
    integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id
    ).first()
    
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")
        
    # Tenta ler o corpo da requisição se houver
    try:
        body = await request.body()
        if body:
            test_payload = json.loads(body)
        else:
            raise ValueError("Empty body")
    except Exception:
        # Fallback para payload padrão
        test_payload = {
            "event": "PURCHASE_APPROVED",
            "data": {
                "buyer": {"name": "Cliente Teste ZapVoice", "email": "teste@zapvoice.com.br", "checkout_phone": "5511999999999"},
                "product": {"name": "Produto de Teste - Integração"},
                "purchase": {"status": "APPROVED", "payment": {"type": "CREDIT_CARD"}}
            },
            "test_mode": True
        }
    
    # Detecta o event_type baseado no payload e plataforma
    from services.webhooks import parse_webhook_payload, replace_variables_in_string, compute_dynamic_manychat_tag, process_webhook_automation
    parsed = parse_webhook_payload(integration.platform, test_payload)
    detected_event = parsed.get("event_type") or "outros"
    
    # Busca mapeamento para popular as flags de exibição no frontend
    detected_feedback = parsed.get("feedback_filter_detected")
    mapping = None

    def resolve_best_mapping_for(ev):
        candidates = db.query(models.WebhookEventMapping).filter(
            models.WebhookEventMapping.integration_id == integration.id,
            models.WebhookEventMapping.event_type == ev
        ).all()
        if not candidates:
            return None
        if detected_feedback:
            specific = []
            for m in candidates:
                allowed = parse_feedback_filter_to_set(m.feedback_filter)
                if allowed is not None and str(detected_feedback).strip().lower() in allowed:
                    specific.append((len(allowed), m))
            if specific:
                specific.sort(key=lambda x: x[0])
                return specific[0][1]
        for m in candidates:
            if parse_feedback_filter_to_set(m.feedback_filter) is None:
                return m
        return None

    mapping = resolve_best_mapping_for(detected_event)
    if not mapping and detected_event != "outros":
        mapping = resolve_best_mapping_for("outros")

    # Prepara o processed_data
    processed_data = dict(parsed)
    if mapping:
        processed_data["manychat_enabled"] = getattr(mapping, "manychat_active", False)
        processed_data["private_note_enabled"] = bool(getattr(mapping, "private_note", None))
        processed_data["chatwoot_label"] = getattr(mapping, "chatwoot_label", [])
        processed_data["free_message_enabled"] = getattr(mapping, "send_as_free_message", False)
    
    # Determina o status inicial e mensagem de erro baseados na presença do mapeamento
    status = "pending"
    error_message = None
    if not mapping:
        status = "skipped"
        error_message = f"Nenhum mapeamento encontrado para o evento: {detected_event}"
    
    history = models.WebhookHistory(
        integration_id=integration.id,
        payload=test_payload,
        status=status,
        event_type=detected_event,
        processed_data=processed_data,
        error_message=error_message
    )
    db.add(history)
    db.commit()
    db.refresh(history)

    # Emitir evento em tempo real para atualizar o botão e modal de histórico via WebSocket
    try:
        from rabbitmq_client import rabbitmq
        import asyncio
        from datetime import timezone
        created_at_iso = history.created_at.isoformat() if getattr(history, "created_at", None) else datetime.now(timezone.utc).isoformat()
        asyncio.create_task(rabbitmq.publish_event("webhook_history_update", {
            "history_id": int(history.id) if history.id else None,
            "integration_id": str(integration.id) if integration.id else None,
            "client_id": int(integration.client_id) if integration.client_id else None,
            "event_type": detected_event,
            "status": history.status,
            "processed_data": processed_data,
            "payload": test_payload,
            "created_at": created_at_iso,
            "duplicate_count": 0,
            "is_new": True
        }))
    except Exception as ws_err:
        logger.warning(f"⚠️ Erro ao emitir evento WS de teste de webhook: {ws_err}")

    # Dispara tarefas em segundo plano (Full Flow)
    if mapping:
        # Sincroniza Lead com o banco central de leads (com tags do mapeamento)
        auto_tag_list = []
        try:
            from core.utils import robust_extract_labels
            if mapping.chatwoot_label:
                extracted_labels = robust_extract_labels(mapping.chatwoot_label)
                if extracted_labels:
                    auto_tag_list.extend([str(t).strip() for t in extracted_labels if t])
            if getattr(mapping, "internal_tags", None):
                auto_tag_list.extend([t.strip() for t in mapping.internal_tags.split(',') if t.strip()])
            # Fallback: usa o event_type como etiqueta se não houver nenhuma configurada
            if not auto_tag_list and detected_event:
                auto_tag_list.append(detected_event.replace("_", " ").title())
        except Exception as tag_err:
            logger.warning(f"⚠️ [WEBHOOK TEST] Erro ao montar tags para lead: {tag_err}")

        auto_tag = ", ".join(list(dict.fromkeys(auto_tag_list))) if auto_tag_list else None

        background_tasks.add_task(
            upsert_webhook_lead,
            SessionLocal(),
            client_id=integration.client_id,
            platform=integration.platform,
            parsed_data=processed_data,
            tag=auto_tag
        )

        # 1. Sincronização ManyChat
        if getattr(mapping, "manychat_active", False):
            from services.manychat import sync_to_manychat_and_update_history
            mc_name = replace_variables_in_string(getattr(mapping, "manychat_name", None) or "{{name}}", test_payload, processed_data)
            mc_phone = replace_variables_in_string(getattr(mapping, "manychat_phone", None) or "{{phone}}", test_payload, processed_data)
            mc_tag = compute_dynamic_manychat_tag(mapping) if getattr(mapping, "manychat_tag_automation", False) else getattr(mapping, "manychat_tag", None)
            
            if mc_tag:
                background_tasks.add_task(sync_to_manychat_and_update_history, integration.client_id, mc_name, mc_phone, mc_tag, processed_data.get("email"), history.id)


        # 2. Automação Principal
        background_tasks.add_task(
            process_webhook_automation,
            client_id=integration.client_id,
            mapping=mapping,
            variables=processed_data,
            history_id=history.id
        )
    
    return {"message": "Webhook de teste gerado e processamento iniciado!", "history_id": history.id}


class SyncLucroAdsHistoryRequest(BaseModel):
    history_ids: Optional[List[int]] = None
    status: Optional[str] = None
    search: Optional[str] = None
    mapping: Optional[str] = None
    manychat_status: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    stress_test: Optional[str] = None
    limit: int = Field(500, ge=1, le=2000)


@router.post("/{integration_id}/history/sync-lucroads", summary="Sincronizar histórico de webhooks com o LucroAds em fila (background)")
async def sync_history_to_lucroads(
    integration_id: str,
    req: SyncLucroAdsHistoryRequest,
    background_tasks: BackgroundTasks,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    try:
        uuid_obj = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Formato de UUID inválido.")

    integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id,
    ).first()
    if not integration:
        raise HTTPException(status_code=404, detail="Integração não encontrada.")

    url, secret = get_lucroads_config(client_id=x_client_id, db=db)
    if not url or not secret:
        raise HTTPException(
            status_code=400,
            detail="Configure a URL Base e o Segredo do LucroAds em Configurações → Avançado → LucroAds antes de sincronizar.",
        )

    existing_job = get_lucroads_sync_status(integration_id, x_client_id)
    if existing_job and existing_job.get("status") == "running":
        return existing_job

    query = db.query(models.WebhookHistory).filter(
        models.WebhookHistory.integration_id == uuid_obj
    )

    clean_ids = None
    filters_dict = None
    if req.history_ids:
        clean_ids = [int(i) for i in req.history_ids if isinstance(i, int)]
        if not clean_ids:
            return {"status": "empty", "total": 0, "scanned": 0, "sent": 0, "failed": 0, "skipped": 0, "batches": 0}
        query = query.filter(models.WebhookHistory.id.in_(clean_ids))
    else:
        filters_dict = {
            "status": req.status,
            "search": req.search,
            "mapping": req.mapping,
            "manychat_status": req.manychat_status,
            "date_from": req.date_from,
            "date_to": req.date_to,
            "stress_test": req.stress_test or "exclude",
        }
        query = apply_webhook_history_filters(query, **filters_dict)

    total_candidates = int(query.count() or 0)
    if total_candidates == 0:
        return {
            "status": "empty",
            "total": 0,
            "scanned": 0,
            "sent": 0,
            "failed": 0,
            "skipped": 0,
            "batches": 0,
            "message": "Nenhum registro encontrado no histórico para os filtros selecionados.",
        }

    background_tasks.add_task(
        run_lucroads_history_sync_job,
        integration_id=str(uuid_obj),
        client_id=x_client_id,
        platform=integration.platform,
        total_candidates=total_candidates,
        history_ids=clean_ids,
        filters=filters_dict,
    )

    logger.info(
        f"🚀 [LUCROADS_SYNC] Sincronização em fila iniciada | client_id={x_client_id} "
        f"| integration_id={integration_id} | candidatos={total_candidates}"
    )
    return {
        "status": "queued",
        "integration_id": str(uuid_obj),
        "total": total_candidates,
        "scanned": 0,
        "sent": 0,
        "failed": 0,
        "skipped": 0,
        "batches": 0,
    }


@router.get("/{integration_id}/history/sync-lucroads/status", summary="Consultar progresso da sincronização em fila com o LucroAds")
def get_sync_history_to_lucroads_status(
    integration_id: str,
    x_client_id: int = Depends(get_validated_client_id),
    current_user: models.User = Depends(get_current_user),
):
    job = get_lucroads_sync_status(integration_id, x_client_id)
    if not job:
        return {"status": "idle", "integration_id": integration_id, "total": 0}
    return job

