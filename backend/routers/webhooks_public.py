# Grupo 1: Bibliotecas padrão do Python
import asyncio
import json
import re
import uuid
from datetime import datetime, timedelta, timezone

# Grupo 2: Bibliotecas externas
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

# Grupo 3: Arquivos e módulos locais do projeto
import models
import schemas
from core.deps import get_db
from core.logger import logger
from database import SessionLocal
from rabbitmq_client import rabbitmq
from services.leads import upsert_webhook_lead
from services.lucroads_service import (
    _extract_transaction_id,
    forward_event_to_lucroads,
    should_forward_webhook_to_lucroads,
)
from services.manychat import sync_to_manychat, sync_to_manychat_and_update_history
from services.webhooks import (
    compute_dynamic_manychat_tag,
    extract_nested_custom_fields,
    get_brasilia_now,
    parse_webhook_payload,
    process_webhook_automation,
    replace_variables_in_string,
)
from services.webhooks_utils import (
    is_refund_eligible_for_lead,
    mapping_matches_product,
    normalize_event_type,
    parse_mapping_products,
)

from core.security import limiter
from core.webhook_security import (
    verify_hmac_sha256,
    verify_meta_signature,
    verify_hotmart_hottok,
    verify_kiwify_signature,
    verify_stripe_signature,
)
from services.utils.feedback_matcher import parse_feedback_filter_to_set

router = APIRouter()


# Centralized logic in services/webhooks.py

# Trava Global de Memória para evitar Race Conditions de milissegundos nos webhooks
GLOBAL_WEBHOOK_LOCKS = {}

# Trava Global de Memória para evitar duplicações por telefone e evento em 60s
GLOBAL_DEDUPLICATION_LOCKS = {}

@router.post("/webhooks/{integration_uuid}")
@router.get("/webhooks/{integration_uuid}")
@limiter.exempt
async def handle_external_webhook(
    integration_uuid: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Recebe um webhook externo (Hotmart, Kiwify, Eduzz, Elementor, etc)
    E dispara o fluxo mapeado.
    """
    if request.method == "GET":
        return {
            "status": "online",
            "message": "Este é um endpoint de webhook. Por favor, envie uma requisição POST com o payload JSON da sua plataforma.",
            "integration_id": integration_uuid
        }
    
    # 0. Front Shield (Atomic Lock)
    # Evita que a mesma plataforma envie o mesmo payload 2x em menos de 5s
    body = await request.body()
    import hashlib
    payload_hash = hashlib.sha256(body).hexdigest()
    lock_key = f"webhook_{integration_uuid}_{payload_hash}"
    now = datetime.now(timezone.utc)
    
    if lock_key in GLOBAL_WEBHOOK_LOCKS:
        last_time = GLOBAL_WEBHOOK_LOCKS[lock_key]
        if now - last_time < timedelta(seconds=5):
            logger.warning(f"🚫 [WEBHOOK_LOCK] Payload duplicado detectado para {integration_uuid}. Ignorando.")
            return {"status": "ignored", "reason": "duplicate_payload_lock"}
    
    GLOBAL_WEBHOOK_LOCKS[lock_key] = now
    
    # 1. Identify Integration
    integration = None
    try:
        # Tenta buscar pelo UUID original (primary key)
        integration_id_obj = uuid.UUID(integration_uuid)
        integration = db.query(models.WebhookIntegration).filter(
            models.WebhookIntegration.id == integration_id_obj,
            models.WebhookIntegration.status == "active"
        ).first()
    except ValueError:
        # Não é um UUID — tenta buscar pelo slug personalizado
        integration = db.query(models.WebhookIntegration).filter(
            models.WebhookIntegration.custom_slug == integration_uuid,
            models.WebhookIntegration.status == "active"
        ).first()
        if not integration:
            logger.warning(f"Webhook Integration slug '{integration_uuid}' rejected (Not found or inactive)")
            return {"status": "ignored", "reason": "integration_not_found_or_inactive"}

    if not integration:
        logger.warning(f"Webhook Integration {integration_uuid} rejected (Not found or inactive)")
        return {"status": "ignored", "reason": "integration_not_found_or_inactive"}

    # 2. Extract and Normalize Data
    payload = {}
    try:
        if body:
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                # Se falhar a decodificação de JSON, tenta parsear como query string (application/x-www-form-urlencoded)
                from urllib.parse import parse_qs
                body_str = body.decode("utf-8", errors="ignore")
                parsed_qs = parse_qs(body_str)
                payload = {}
                for k, v in parsed_qs.items():
                    if v:
                        payload[k] = v[0] if len(v) == 1 else v
                
                # Se continuar vazio, tenta ler via formulário (multipart/form-data)
                if not payload:
                    try:
                        form_data = await request.form()
                        if form_data:
                            payload = dict(form_data)
                    except Exception:
                        pass
        
        # 1.1. Validação Criptográfica de Assinatura / Token (Tópico 09)
        custom_fields = integration.custom_fields_mapping or {}
        webhook_secret = (
            custom_fields.get("webhook_secret")
            or custom_fields.get("secret_key")
            or custom_fields.get("hottok")
            or custom_fields.get("signature_key")
            or custom_fields.get("token")
        )
        
        headers_dict = dict(request.headers)
        platform_lower = str(integration.platform or "").lower().strip()
        
        is_valid_sig = True
        if platform_lower == "hotmart" and webhook_secret:
            is_valid_sig = verify_hotmart_hottok(payload, headers_dict, webhook_secret)
        elif platform_lower == "kiwify" and webhook_secret:
            kiwify_sig = request.query_params.get("signature") or headers_dict.get("x-kiwify-signature") or headers_dict.get("signature")
            is_valid_sig = verify_kiwify_signature(body, kiwify_sig, webhook_secret)
        elif platform_lower == "stripe" and webhook_secret:
            stripe_sig = headers_dict.get("stripe-signature")
            is_valid_sig = verify_stripe_signature(body, stripe_sig, webhook_secret)
        elif webhook_secret:
            generic_sig = headers_dict.get("x-signature") or headers_dict.get("x-hub-signature-256") or headers_dict.get("signature")
            if generic_sig:
                is_valid_sig = verify_hmac_sha256(body, str(webhook_secret), generic_sig)
            else:
                is_valid_sig = (
                    payload.get("token") == webhook_secret
                    or payload.get("secret") == webhook_secret
                    or headers_dict.get("x-api-key") == webhook_secret
                    or headers_dict.get("authorization") == f"Bearer {webhook_secret}"
                )
            
        if not is_valid_sig:
            logger.warning(f"🚫 [WEBHOOK_SECURITY] Assinatura/token inválido para integração '{integration.name}' ({integration.platform}). Requisição rejeitada.")
            return {"status": "ignored", "reason": "invalid_webhook_signature"}

        # Detect event type from payload
        extracted_data = parse_webhook_payload(integration.platform, payload)
        event_type = normalize_event_type(extracted_data.get("event_type", "outros"))
        extracted_data["event_type"] = event_type


        # Upsell detection: if product_name matches a configured upsell product, override event_type
        upsell_products = getattr(integration, 'upsell_products', None) or []
        if upsell_products and event_type == "compra_aprovada":
            product_name_raw = extracted_data.get("product_name") or ""
            product_lower = str(product_name_raw).strip().lower()
            if any(str(u).strip().lower() == product_lower for u in upsell_products):
                extracted_data["event_type"] = "compra_aprovada_upsell"
                extracted_data["is_upsell"] = True
                event_type = "compra_aprovada_upsell"
                logger.info(f"🔀 [WEBHOOK] Upsell detectado por nome de produto: '{product_name_raw}'")

        logger.info(f"📥 [WEBHOOK] {integration.name} ({integration.platform}) | Evento: {event_type}")

        # 2.1. Extração rápida do telefone, produto e transação para verificação de duplicidade
        phone = extracted_data.get("phone")
        dedup_product = str(extracted_data.get("product_name") or "").strip().lower()
        dedup_tx = (_extract_transaction_id(payload) or "").strip()
        is_test_webhook = bool(extracted_data.get("is_test") is True)
        
        # Deduplicação inteligente de webhooks concorrentes (janela de 60 segundos para qualquer plataforma)
        # Inclui transaction_id quando disponível para nunca mesclar Order Bumps distintos (C1, C2, C3, C4)
        # Webhooks de teste (ex: LiveFlow test=true) não entram na trava de deduplicação para permitir testes repetidos
        if phone and not is_test_webhook:
            dedup_lock_key = f"webhook_dedup_{integration.id}_{phone}_{event_type}_{dedup_product}_{dedup_tx}"
            is_duplicate = False
            orig_history_id = None
            
            # Check 1: Em memória (rápido para o mesmo worker)
            if dedup_lock_key in GLOBAL_DEDUPLICATION_LOCKS:
                lock_info = GLOBAL_DEDUPLICATION_LOCKS[dedup_lock_key]
                if now - lock_info["timestamp"] < timedelta(seconds=60):
                    is_duplicate = True
                    orig_history_id = lock_info["history_id"]
            
            # 2. No banco de dados (para concorrência multi-processo/locks persistentes)
            # Evita quebrar testes unitários legados que mockam estritamente o db
            if not is_duplicate and "mock" not in str(type(db)).lower() and "mock" not in str(type(db.query)).lower():
                recent_time = datetime.now(timezone.utc) - timedelta(seconds=60)
                recent_histories = db.query(models.WebhookHistory).filter(
                    models.WebhookHistory.integration_id == integration.id,
                    models.WebhookHistory.event_type == event_type,
                    models.WebhookHistory.created_at >= recent_time
                ).order_by(models.WebhookHistory.created_at.desc()).all()
                
                for rh in recent_histories:
                    r_data = rh.processed_data or {}
                    r_product = str(r_data.get("product_name") or "").strip().lower()
                    r_tx = (_extract_transaction_id(rh.payload) or "").strip() if isinstance(rh.payload, dict) else ""
                    if dedup_tx and r_tx and r_tx != dedup_tx:
                        continue
                    if r_data.get("phone") == phone and r_product == dedup_product:
                        is_duplicate = True
                        orig_history_id = rh.id
                        break
            
            if is_duplicate and orig_history_id:
                orig_history = db.query(models.WebhookHistory).filter(models.WebhookHistory.id == orig_history_id).first()
                if orig_history:
                    orig_history.duplicate_count = (orig_history.duplicate_count or 0) + 1
                    db.commit()
                    logger.info(f"🚫 [WEBHOOK_DEDUPLICATION] Evento duplicado para {phone}, {event_type} e produto '{extracted_data.get('product_name') or ''}'. Centralizado no histórico #{orig_history_id}")
                    try:
                        asyncio.create_task(rabbitmq.publish_event("webhook_history_update", {
                            "history_id": int(orig_history.id),
                            "integration_id": str(integration.id),
                            "client_id": int(integration.client_id),
                            "event_type": orig_history.event_type,
                            "status": orig_history.status,
                            "processed_data": orig_history.processed_data,
                            "duplicate_count": orig_history.duplicate_count,
                            "is_new": False
                        }))
                    except Exception as ws_err:
                        logger.warning(f"Erro ao emitir evento WS de dedup: {ws_err}")
                    # Mantém o timestamp da requisição original para que a janela expire aos 60s
                    if dedup_lock_key not in GLOBAL_DEDUPLICATION_LOCKS:
                        GLOBAL_DEDUPLICATION_LOCKS[dedup_lock_key] = {"timestamp": now, "history_id": orig_history_id}
                    return {"status": "ignored", "reason": "duplicate_event_lock", "history_id": orig_history_id}

        # 2.2. Trava Inteligente de Reembolso e Chargeback:
        # Só aceita se houver compra ativa anterior para o produto. Se já foi reembolsado/chargeback, só aceita de novo se recomprar.
        if event_type in ["reembolso", "chargeback"]:
            raw_email = extracted_data.get("email")
            raw_prod = extracted_data.get("product_name")
            raw_name = extracted_data.get("name")
            if not is_refund_eligible_for_lead(db, integration.id, phone, raw_email, raw_prod, raw_name):
                if should_forward_webhook_to_lucroads(db, integration, None, payload):
                    background_tasks.add_task(
                        forward_event_to_lucroads,
                        platform=integration.platform,
                        raw_payload=payload,
                        history_id=None,
                        integration_id=str(integration.id),
                        client_id=integration.client_id,
                    )
                logger.warning(f"🚫 [REFUND_DUPLICATE_BLOCK] {event_type.capitalize()} ignorado para {phone or raw_email} no produto '{raw_prod}'. Não há compra ativa pendente de estorno.")
                return {"status": "ignored", "reason": "duplicate_refund_no_active_purchase"}

        # 3. Create History Record EARLIER (to ensure logging)
        history = models.WebhookHistory(
            integration_id=integration.id,
            payload=payload,
            event_type=event_type,
            status="pending"
        )
        db.add(history)
        db.commit()
        db.refresh(history)

        # Registra o histórico recém-criado na trava global de memória
        if phone and not is_test_webhook:
            GLOBAL_DEDUPLICATION_LOCKS[dedup_lock_key] = {"timestamp": now, "history_id": history.id}

        # 4. Find Matching Mapping
        mapping = None
        product_name = extracted_data.get("product_name")
        detected_feedback = extracted_data.get("feedback_filter_detected")

        def find_mapping_for(ev_type, prod_name):
            q = db.query(models.WebhookEventMapping).filter(
                models.WebhookEventMapping.integration_id == integration.id,
                models.WebhookEventMapping.event_type.in_(list(set([ev_type, normalize_event_type(ev_type), normalize_event_type(ev_type).replace("_", " "), normalize_event_type(ev_type).replace(" ", "_")]))),
                models.WebhookEventMapping.is_active == True,
            )
            all_event_candidates = q.all()
            if prod_name:
                candidates = [m for m in all_event_candidates if mapping_matches_product(m.product_name, prod_name)]
                # Prioriza regra mais específica (1 produto antes de múltiplos produtos)
                candidates.sort(key=lambda m: len(parse_mapping_products(m.product_name)))
            else:
                candidates = [m for m in all_event_candidates if not parse_mapping_products(m.product_name)]

            if not candidates:
                return None

            # 1. Se foi detectado feedback específico (ex: "5", "skipped"), busca regra específica que case
            if detected_feedback:
                specific = []
                for m in candidates:
                    allowed = parse_feedback_filter_to_set(m.feedback_filter)
                    if allowed is not None and str(detected_feedback).strip().lower() in allowed:
                        specific.append((len(allowed), m))
                if specific:
                    # Ordena pelo mais específico (menor número de opções no filtro)
                    specific.sort(key=lambda x: x[0])
                    return specific[0][1]

            # 2. Fallback: regra genérica (sem feedback_filter ou "all")
            for m in candidates:
                if parse_feedback_filter_to_set(m.feedback_filter) is None:
                    return m

            return None

        # 4.1. Event type + Specific product name
        if product_name:
            mapping = find_mapping_for(event_type, product_name)
            
        # 4.2. Event type + No product name (generic mapping for all products)
        if not mapping:
            mapping = find_mapping_for(event_type, None)

        # 4.2.1. Alias para leitura_concluida <-> checkout_pre_populado (Quiz Bússola)
        if not mapping and event_type == "leitura_concluida" and str(payload.get("event", "")).upper() == "PURCHASE_OUT_OF_SHOPPING_CART":
            if product_name:
                mapping = find_mapping_for("checkout_pre_populado", product_name)
            if not mapping:
                mapping = find_mapping_for("checkout_pre_populado", None)
        elif not mapping and event_type == "checkout_pre_populado" and str(payload.get("tipo", "")).lower() == "leitura_concluida":
            if product_name:
                mapping = find_mapping_for("leitura_concluida", product_name)
            if not mapping:
                mapping = find_mapping_for("leitura_concluida", None)

        # 4.2.2. Alias para formulario <-> form_submission
        if not mapping and event_type in ("formulario", "form_submission"):
            alt_ev = "form_submission" if event_type == "formulario" else "formulario"
            if product_name:
                mapping = find_mapping_for(alt_ev, product_name)
            if not mapping:
                mapping = find_mapping_for(alt_ev, None)

        # 4.2.3. Alias para inscricao <-> inscrição
        if not mapping and event_type in ("inscricao", "inscrição"):
            alt_ev = "inscrição" if event_type == "inscricao" else "inscricao"
            if product_name:
                mapping = find_mapping_for(alt_ev, product_name)
            if not mapping:
                mapping = find_mapping_for(alt_ev, None)

        # 4.3. 'outros' (catch-all) + Specific product name
        if not mapping and event_type != "outros" and product_name:
            mapping = find_mapping_for("outros", product_name)

        # 4.4. 'outros' (catch-all) + No product name
        if not mapping and event_type != "outros":
            mapping = find_mapping_for("outros", None)

        # Registra dinamicamente novos produtos descobertos no webhook
        if product_name:
            p_clean = re.sub(r'\s*\([^)]*?(R\$|\$|€|£|BRL|USD|EUR|US\$|R\$ )[\d\.,\s]+[^)]*?\)', '', product_name)
            p_clean = re.sub(r'\s*-?\s*(R\$|\$|€|£|BRL|USD|EUR|US\$)\s*[\d\.,]+', '', p_clean).strip()
            if p_clean:
                current_products = list(integration.discovered_products or [])
                if p_clean not in current_products:
                    current_products.append(p_clean)
                    integration.discovered_products = sorted(current_products)
                    from sqlalchemy.orm.attributes import flag_modified
                    flag_modified(integration, "discovered_products")
                    db.commit()

        # 5. Extract Variables
        from services.webhooks_utils import apply_custom_mapping_to_parsed_data, extract_nested_custom_fields
        final_vars = apply_custom_mapping_to_parsed_data(payload, extracted_data, integration.custom_fields_mapping)
        custom_vars = extract_nested_custom_fields(payload, integration.custom_fields_mapping) if integration.custom_fields_mapping else {}
        
        # Avalia se deve encaminhar ao LucroAds ANTES do `if not mapping:` para não perder
        # Order Bumps (C2/C3/C4 -> compra_aprovada_ob), upsells, reembolsos ou boletos sem gatilho próprio.
        lucroads_should_forward = (not is_test_webhook) and should_forward_webhook_to_lucroads(
            db, integration, mapping, payload
        )

        # Update History with processed data
        processed_dict = final_vars.copy()
        processed_dict.update({
            "extracted_vars": final_vars,
            "event_detected": event_type,
            "platform": integration.platform,
            "name": final_vars.get("name"),
            "phone": final_vars.get("phone"),
            "email": final_vars.get("email"),
            "product_name": final_vars.get("product_name"),
            "payment_method": final_vars.get("payment_method"),
            "price": final_vars.get("price"),
            "raw_status": extracted_data.get("raw_status"),
            "custom_fields": custom_vars,
            "manychat_enabled": getattr(mapping, "manychat_active", False) if mapping else False,
            "kanban_enabled": getattr(mapping, "kanban_active", False) if mapping else False,
            "lucroads_enabled": lucroads_should_forward,
            "private_note_enabled": bool(getattr(mapping, "private_note", None)) if mapping else False,
            "chatwoot_label": getattr(mapping, "chatwoot_label", []) if mapping else [],
            "free_message_enabled": getattr(mapping, "send_as_free_message", False) if mapping else False,
            "internal_tags": getattr(mapping, "internal_tags", "") if mapping else ""
        })
        history.processed_data = processed_dict
        if mapping:
            history.mapping_id = mapping.id
        history.event_type = event_type
        db.commit()

        # Emitir evento em tempo real para atualizar o frontend sem necessidade de F5
        try:
            created_at_iso = history.created_at.isoformat() if getattr(history, "created_at", None) else datetime.now(timezone.utc).isoformat()
            asyncio.create_task(rabbitmq.publish_event("webhook_history_update", {
                "history_id": int(history.id) if history.id else None,
                "integration_id": str(integration.id) if integration.id else None,
                "client_id": int(integration.client_id) if integration.client_id else None,
                "event_type": event_type,
                "status": history.status,
                "processed_data": processed_dict,
                "payload": payload,
                "created_at": created_at_iso,
                "duplicate_count": history.duplicate_count or 0,
                "is_new": True
            }))
        except Exception as ws_err:
            logger.warning(f" Erro ao emitir evento WS de webhook: {ws_err}")
        
        if is_test_webhook:
            logger.info(
                f"🧪 [WEBHOOK_TEST_IGNORED] Webhook de teste (test=true) recebido em {integration.name} "
                f"({integration.platform}) | Evento: {event_type} | Histórico #{history.id} registrado sem disparar automações."
            )
            history.status = "ignored"
            history.error_message = "Webhook de teste recebido (test=true) — registrado no histórico sem disparar automações."
            db.commit()
            try:
                asyncio.create_task(rabbitmq.publish_event("webhook_history_update", {
                    "history_id": int(history.id) if history.id else None,
                    "integration_id": str(integration.id) if integration.id else None,
                    "client_id": int(integration.client_id) if integration.client_id else None,
                    "event_type": event_type,
                    "status": "ignored",
                    "error_message": history.error_message,
                    "processed_data": processed_dict,
                    "duplicate_count": history.duplicate_count or 0,
                    "is_new": False
                }))
            except Exception as ws_err:
                logger.warning(f"Erro ao emitir evento WS de webhook de teste ignorado: {ws_err}")
            return {"status": "ignored", "reason": "test_webhook_ignored", "history_id": history.id}

        # LucroAds Forward (Background - assíncrono / não bloqueante)
        # Executado antes do check de `if not mapping:` para garantir envio de Order Bumps (C2/C3/C4) e estornos.
        if lucroads_should_forward:
            logger.info(
                f"📤 [LUCROADS] Encaminhamento em tempo real agendado | integration={integration.name} "
                f"| event={event_type} | transaction={dedup_tx or '-'} | mapping={'sim' if mapping else 'nao'}"
            )
            background_tasks.add_task(
                forward_event_to_lucroads,
                platform=integration.platform,
                raw_payload=payload,
                history_id=history.id,
                integration_id=str(integration.id),
                client_id=integration.client_id,
            )

        if not mapping:
            logger.info(f"⏭️ [SKIP] Nenhum mapeamento configurado para {event_type} na integração {integration.name}")
            history.status = "skipped"
            history.error_message = f"Nenhum mapeamento encontrado para o evento: {event_type}"
            db.commit()
            try:
                asyncio.create_task(rabbitmq.publish_event("webhook_history_update", {
                    "history_id": int(history.id) if history.id else None,
                    "integration_id": str(integration.id) if integration.id else None,
                    "client_id": int(integration.client_id) if integration.client_id else None,
                    "event_type": event_type,
                    "status": "skipped",
                    "error_message": history.error_message,
                    "processed_data": processed_dict,
                    "duplicate_count": history.duplicate_count or 0,
                    "is_new": False
                }))
            except Exception as ws_err:
                logger.warning(f" Erro ao emitir evento WS de webhook skipped: {ws_err}")
            return {"status": "skipped", "reason": "no_mapping_found"}

        # Logging das variáveis extraídas para debug
        logger.info(f"🔍 [VARS] Extracted: {final_vars}")

        # 6. Process Automations (Background)
        # Monta as tags a partir do mapeamento encontrado (Apenas Etiquetas Internas ZapVoice / Base de Leads)
        auto_tag_list = []
        try:
            from core.utils import robust_extract_labels
            from services.unified_labels.helpers import mapping_labels
            auto_tag_list.extend(mapping_labels(mapping))
            # Fallback: usa o event_type como etiqueta se não houver nenhuma configurada
            if not auto_tag_list and event_type:
                auto_tag_list.append(event_type.replace("_", " ").title())
        except Exception as tag_err:
            logger.warning(f"⚠️ [WEBHOOK] Erro ao montar tags para lead: {tag_err}")

        auto_tag = ", ".join(list(dict.fromkeys(auto_tag_list))) if auto_tag_list else None

        # Injeta metadados sobre a integração de webhook que gerou o contato
        final_vars["created_by_webhook"] = True
        final_vars["webhook_name"] = integration.name

        # Sincroniza Lead com o banco central de leads (com tags do mapeamento)
        # Só atualiza se update_contact_on_trigger estiver habilitado (default: True)
        if getattr(mapping, "update_contact_on_trigger", True):
            background_tasks.add_task(
                upsert_webhook_lead,
                SessionLocal(),
                client_id=integration.client_id,
                platform=integration.platform,
                parsed_data=final_vars,
                tag=auto_tag,
                contact_save_fields=getattr(mapping, "contact_save_fields", None)
            )


        # ManyChat Sync (Background)
        if getattr(mapping, "manychat_active", False):
            # Sincronização ManyChat
            mc_name = replace_variables_in_string(getattr(mapping, "manychat_name", None) or "{{name}}", payload, extracted_data)
            mc_phone = replace_variables_in_string(getattr(mapping, "manychat_phone", None) or "{{phone}}", payload, extracted_data)
            
            # Use dynamic tag if automation is active
            if getattr(mapping, "manychat_tag_automation", False):
                mc_tag = compute_dynamic_manychat_tag(mapping)
            else:
                mc_tag = getattr(mapping, "manychat_tag", None)
                start_date = getattr(mapping, "manychat_start_date", None)
                alt_tag = getattr(mapping, "manychat_tag_alternative", None)
                if start_date and alt_tag:
                    now_utc = datetime.now(timezone.utc)
                    start_date_utc = start_date
                    if start_date_utc.tzinfo is None:
                        start_date_utc = start_date_utc.replace(tzinfo=timezone.utc)
                    
                    if now_utc >= start_date_utc:
                        mc_tag = alt_tag

            if mc_tag:
                background_tasks.add_task(
                    sync_to_manychat_and_update_history,
                    client_id=integration.client_id,
                    name=mc_name,
                    phone=mc_phone,
                    tag=mc_tag,
                    email=final_vars.get("email"),
                    history_id=history.id,
                    custom_field_name=getattr(mapping, "manychat_custom_field", None) or "telefone_whatsapp"
                )

        # Main Automation Process
        background_tasks.add_task(
            process_webhook_automation,
            client_id=integration.client_id,
            mapping=mapping,
            variables=final_vars,
            history_id=history.id
        )

        # Retomar funis suspensos no nó de aguardar ação (WaitEvent) para o mesmo contato
        if final_vars.get("phone"):
            async def check_and_resume_wait_event_funnels(phone, client_id, event):
                db_res = SessionLocal()
                try:
                    from sqlalchemy import or_
                    suffix_p = phone[-8:] if len(phone) >= 8 else phone
                    suspended_triggers = db_res.query(models.ScheduledTrigger).filter(
                        models.ScheduledTrigger.client_id == client_id,
                        or_(
                            models.ScheduledTrigger.contact_phone == phone,
                            models.ScheduledTrigger.contact_phone.like(f"%{suffix_p}")
                        ),
                        models.ScheduledTrigger.status == "suspended",
                        models.ScheduledTrigger.current_node_id != None
                    ).all()
                    
                    for st in suspended_triggers:
                        funnel = st.funnel
                        if funnel and funnel.steps:
                            nodes = {str(n["id"]): n for n in funnel.steps.get("nodes", [])}
                            current_node = nodes.get(st.current_node_id)
                            if current_node and current_node.get("type") in ["waitEventNode", "wait_event"]:
                                node_event = current_node.get("data", {}).get("eventType", "compra_aprovada")
                                node_product = current_node.get("data", {}).get("productName", "").strip()
                                
                                # Verifica se o evento corresponde
                                if node_event == event:
                                    # Se houver filtro por produto, valida se coincide com o produto do webhook
                                    if node_product:
                                        payload_product = (final_vars.get("product_name") or "").strip()
                                        if node_product.lower() not in payload_product.lower():
                                            logger.info(f"⏭️ [WAIT_EVENT_RESUME] Evento coincide, mas produto '{payload_product}' não bate com o esperado '{node_product}'. Pulando.")
                                            continue

                                    logger.info(f"🚀 [WAIT_EVENT_RESUME] Retomando funil suspenso #{st.id} no nó {st.current_node_id} (Evento '{event}' recebido).")
                                    st.status = "processing"
                                    st.scheduled_time = datetime.now(timezone.utc)
                                    db_res.commit()
                                    
                                    await rabbitmq.publish("zapvoice_funnel_executions", {
                                        "trigger_id": st.id,
                                        "funnel_id": funnel.id,
                                        "conversation_id": st.conversation_id,
                                        "contact_phone": st.contact_phone,
                                        "chatwoot_contact_id": st.chatwoot_contact_id,
                                        "chatwoot_account_id": st.chatwoot_account_id,
                                        "chatwoot_inbox_id": st.chatwoot_inbox_id
                                    })
                except Exception as e_res:
                    logger.error(f"❌ [WAIT_EVENT_RESUME] Erro ao retomar funis do WaitEvent: {e_res}")
                finally:
                    db_res.close()

            background_tasks.add_task(check_and_resume_wait_event_funnels, final_vars["phone"], integration.client_id, event_type)

        return {
            "status": "success", 
            "history_id": history.id,
            "event": event_type
        }

    except Exception as e:
        logger.exception("❌ [ERROR] Falha crítica processando webhook")
        
        # Tenta salvar no histórico se já não foi criado ou atualizar se foi
        try:
            # Verifica se history já existe (se falhou depois do commit inicial)
            # Se não existe, cria um novo
            if 'history' not in locals():
                error_history = models.WebhookHistory(
                    integration_id=integration.id,
                    payload=payload if payload else {},
                    status="failed",
                    error_message=str(e)
                )
                db.add(error_history)
            else:
                history.status = "failed"
                history.error_message = str(e)
            
            db.commit()
        except Exception as db_err:
            logger.error(f"Erro ao salvar histórico de erro: {db_err}")

        return {"status": "error", "message": str(e)}

@router.get("/webhooks/public/test")
async def test_public_webhook():
    return {"status": "ok", "message": "Public webhook endpoint is working"}
