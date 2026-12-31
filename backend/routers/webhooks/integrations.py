from fastapi import APIRouter, Depends, HTTPException, Response, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from typing import List
import uuid
import json
import models, schemas
from core.utils import robust_extract_labels
from database import SessionLocal
from core.deps import get_current_user, get_validated_client_id
from core.logger import logger
from services.bussola_invite_service import extract_bussola_mapping_fields
from services.unified_labels.helpers import mapping_labels

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("", response_model=List[schemas.WebhookIntegration], summary="Listar todas integrações de webhooks")
@router.get("/", response_model=List[schemas.WebhookIntegration], include_in_schema=False)
def list_webhook_integrations(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retorna uma lista de todas as integrações de webhooks cadastradas.
    """
    skip = max(0, skip) if isinstance(skip, int) else 0
    limit = max(1, min(limit, 100)) if isinstance(limit, int) else 100
    integrations = db.query(models.WebhookIntegration).options(
        joinedload(models.WebhookIntegration.mappings)
    ).filter(
        models.WebhookIntegration.client_id == x_client_id
    ).order_by(
        models.WebhookIntegration.is_pinned.desc(),
        models.WebhookIntegration.pinned_at.desc(),
        models.WebhookIntegration.created_at.asc(),
        models.WebhookIntegration.id.desc()
    ).offset(skip).limit(limit).all()
    
    logger.info(f"🔍 [WEBHOOKS] Listando integrações para client_id {x_client_id}: {len(integrations)} encontradas.")

    # Attach history_count via efficient subquery
    if integrations:
        integration_ids = [i.id for i in integrations]
        counts = db.query(
            models.WebhookHistory.integration_id,
            func.count(models.WebhookHistory.id).label('cnt')
        ).filter(
            models.WebhookHistory.integration_id.in_(integration_ids)
        ).group_by(models.WebhookHistory.integration_id).all()
        count_map = {row.integration_id: row.cnt for row in counts}
        for integration in integrations:
            integration.history_count = count_map.get(integration.id, 0)

    import re
    from services.webhooks import parse_webhook_payload
    from sqlalchemy.orm.attributes import flag_modified
    has_changes = False
    for integration in integrations:
        if not integration.discovered_products:
            history = db.query(models.WebhookHistory).filter(
                models.WebhookHistory.integration_id == integration.id
            ).order_by(models.WebhookHistory.created_at.desc(), models.WebhookHistory.id.desc()).limit(200).all()
            discovered = set()
            for entry in history:
                payload = entry.payload
                if not payload: continue
                try:
                    parsed = parse_webhook_payload(integration.platform, payload)
                    product_name = parsed.get("product_name")
                    is_bump = parsed.get("order_bump") or parsed.get("e_order_bump")
                    if product_name and not is_bump:
                        parts = [p.strip() for p in str(product_name).split('|')]
                        for p in parts:
                            p_clean = re.sub(r'\s*\([^)]*?(R\$|\$|€|£|BRL|USD|EUR|US\$|R\$ )[\d\.,\s]+[^)]*?\)', '', p)
                            p_clean = re.sub(r'\s*-?\s*(R\$|\$|€|£|BRL|USD|EUR|US\$)\s*[\d\.,]+', '', p_clean).strip()
                            if p_clean: discovered.add(p_clean)
                except Exception:
                    pass
            if discovered:
                integration.discovered_products = sorted(list(discovered))
                flag_modified(integration, "discovered_products")
                has_changes = True
    if has_changes:
        db.commit()
        
    return integrations

@router.get("/{integration_id}", response_model=schemas.WebhookIntegration, summary="Obter detalhes de uma integração")
def read_webhook_integration(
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
        
    if not integration.discovered_products:
        import re
        from services.webhooks import parse_webhook_payload
        from sqlalchemy.orm.attributes import flag_modified
        history = db.query(models.WebhookHistory).filter(models.WebhookHistory.integration_id == integration.id).all()
        discovered = set()
        for entry in history:
            payload = entry.payload
            if not payload: continue
            try:
                parsed = parse_webhook_payload(integration.platform, payload)
                product_name = parsed.get("product_name")
                is_bump = parsed.get("order_bump") or parsed.get("e_order_bump")
                if product_name and not is_bump:
                    parts = [p.strip() for p in str(product_name).split('|')]
                    for p in parts:
                        p_clean = re.sub(r'\s*\([^)]*?(R\$|\$|€|£|BRL|USD|EUR|US\$|R\$ )[\d\.,\s]+[^)]*?\)', '', p)
                        p_clean = re.sub(r'\s*-?\s*(R\$|\$|€|£|BRL|USD|EUR|US\$)\s*[\d\.,]+', '', p_clean).strip()
                        if p_clean: discovered.add(p_clean)
            except Exception:
                pass
        if discovered:
            integration.discovered_products = sorted(list(discovered))
            flag_modified(integration, "discovered_products")
            db.commit()
            
    return integration

@router.post("", response_model=schemas.WebhookIntegration, summary="Criar nova integração de webhook")
def create_webhook_integration(
    integration: schemas.WebhookIntegrationCreate,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if integration.mappings:
        for mapping in integration.mappings:
            is_fu_active = getattr(mapping, 'followup_active', False)
            if is_fu_active in [True, "true", "True", 1, "1"]:
                fu_delay = getattr(mapping, 'followup_delay_value', None)
                try:
                    if fu_delay is not None:
                        fu_delay = int(fu_delay)
                except (ValueError, TypeError):
                    fu_delay = None
                if fu_delay is None or fu_delay < 1:
                    raise HTTPException(
                        status_code=400,
                        detail="O tempo de espera do Follow-up deve ser no mínimo 1."
                    )

    # Limpar e validar unicidade global do custom_slug
    clean_slug = None
    if integration.custom_slug and isinstance(integration.custom_slug, str):
        clean_slug = integration.custom_slug.strip().lower()
        if clean_slug:
            existing = db.query(models.WebhookIntegration).filter(
                models.WebhookIntegration.custom_slug == clean_slug
            ).first()
            if existing:
                raise HTTPException(
                    status_code=400,
                    detail="Este slug personalizado já está em uso por outra integração."
                )

    from core.utils import sanitize_mojibake
    clean_name = sanitize_mojibake(integration.name)
    clean_discovered = [sanitize_mojibake(p) for p in (getattr(integration, 'discovered_products', []) or [])]
    clean_whitelist = [sanitize_mojibake(p) for p in (getattr(integration, 'product_whitelist', []) or [])]
    clean_upsell = [sanitize_mojibake(p) for p in (getattr(integration, 'upsell_products', []) or [])]

    try:
        db_integration = models.WebhookIntegration(
            name=clean_name,
            platform=integration.platform,
            status=integration.status,
            custom_fields_mapping=integration.custom_fields_mapping,
            custom_slug=clean_slug if clean_slug else None,
            product_filtering=getattr(integration, 'product_filtering', False),
            product_whitelist=clean_whitelist,
            discovered_products=clean_discovered,
            upsell_products=clean_upsell,
            client_id=x_client_id
        )
        db.add(db_integration)
        db.flush()
        
        if integration.mappings:
            for mapping in integration.mappings:
                safe_template_id = None
                safe_template_name = mapping.template_name
                if mapping.template_id:
                    tid_raw = str(mapping.template_id).strip().lower()
                    if tid_raw.isdigit():
                        safe_template_id = int(tid_raw)
                        tpl = db.query(models.WhatsAppTemplateCache).filter(
                            models.WhatsAppTemplateCache.id == safe_template_id
                        ).first()
                        if tpl:
                            safe_template_name = tpl.name

                # Resolver nome do template de follow-up a partir do cache se necessário
                safe_followup_template_id = None
                followup_template_name = getattr(mapping, 'followup_template_name', None)
                
                if mapping.followup_template_id:
                    fu_tid_raw = str(mapping.followup_template_id).strip().lower()
                    if fu_tid_raw and fu_tid_raw not in ["null", "undefined", "none"]:
                        try:
                            safe_followup_template_id = int(fu_tid_raw)
                            if not followup_template_name:
                                fu_tpl = db.query(models.WhatsAppTemplateCache).filter(
                                    models.WhatsAppTemplateCache.id == safe_followup_template_id
                                ).first()
                                if fu_tpl:
                                    followup_template_name = fu_tpl.name
                        except:
                            pass

                # Resolver template alternativo de fallback MCP a partir do cache se necessário
                safe_mcp_fallback_template_id = None
                mcp_fallback_template_name = getattr(mapping, 'mcp_fallback_template_name', None)
                if getattr(mapping, 'mcp_fallback_template_id', None):
                    fb_tid_raw = str(mapping.mcp_fallback_template_id).strip().lower()
                    if fb_tid_raw and fb_tid_raw not in ["null", "undefined", "none"]:
                        try:
                            safe_mcp_fallback_template_id = int(fb_tid_raw)
                            fb_tpl = db.query(models.WhatsAppTemplateCache).filter(
                                models.WhatsAppTemplateCache.id == safe_mcp_fallback_template_id
                            ).first()
                            if fb_tpl:
                                mcp_fallback_template_name = fb_tpl.name
                        except Exception:
                            pass

                from services.webhook_automation.ab_test import prepare_mapping_ab_config
                try:
                    safe_ab_config = prepare_mapping_ab_config(
                        getattr(mapping, 'ab_test_config', None), db=db, client_id=x_client_id
                    )
                except ValueError as e_ab:
                    raise HTTPException(status_code=400, detail=str(e_ab))
                if safe_ab_config and not safe_template_name:
                    safe_template_name = safe_ab_config["variants"][0]["template_name"]

                db_mapping = models.WebhookEventMapping(
                    integration_id=db_integration.id,
                    event_type=mapping.event_type,
                    template_id=safe_template_id,
                    template_name=safe_template_name,
                    ab_test_config=safe_ab_config,
                    abort_on_utility_to_marketing=bool(getattr(mapping, 'abort_on_utility_to_marketing', True)),
                    template_language=getattr(mapping, 'template_language', 'pt_BR'),
                    template_components=getattr(mapping, 'template_components', None),
                    funnel_id=getattr(mapping, 'funnel_id', None),
                    delay_minutes=mapping.delay_minutes,
                    delay_seconds=mapping.delay_seconds,
                    variables_mapping=mapping.variables_mapping,
                    private_note=mapping.private_note,
                    cancel_events=mapping.cancel_events,
                    cancel_pending_on_trigger=mapping.cancel_pending_on_trigger,
                    cancel_event_types=mapping.cancel_event_types,
                    chatwoot_label=mapping_labels(mapping),  # campo único: junta as etiquetas internas legadas
                    internal_tags=None,
                    publish_external_event=mapping.publish_external_event,
                    send_as_free_message=getattr(mapping, 'send_as_free_message', False),
                    trigger_once=getattr(mapping, 'trigger_once', False),
                    manychat_active=getattr(mapping, 'manychat_active', False),
                    manychat_name=getattr(mapping, 'manychat_name', None),
                    manychat_phone=getattr(mapping, 'manychat_phone', None),
                    manychat_tag=getattr(mapping, 'manychat_tag', None),
                    manychat_tag_automation=getattr(mapping, 'manychat_tag_automation', False),
                    manychat_tag_include_date=getattr(mapping, 'manychat_tag_include_date', True),
                    manychat_tag_prefix=getattr(mapping, 'manychat_tag_prefix', None),
                    manychat_tag_rotation_time=getattr(mapping, 'manychat_tag_rotation_time', "08:00"),
                    manychat_tag_rotation_day=getattr(mapping, 'manychat_tag_rotation_day', 0),
                    manychat_start_date=getattr(mapping, 'manychat_start_date', None),
                    manychat_tag_alternative=getattr(mapping, 'manychat_tag_alternative', None),
                    product_name=getattr(mapping, 'product_name', None),
                    is_active=mapping.is_active,
                    followup_active=getattr(mapping, 'followup_active', False),
                    followup_template_id=safe_followup_template_id,
                    followup_template_name=followup_template_name,
                    followup_delay_value=getattr(mapping, 'followup_delay_value', 0),
                    followup_delay_unit=getattr(mapping, 'followup_delay_unit', 'minutes'),
                    followup_variables_mapping=getattr(mapping, 'followup_variables_mapping', []),
                    followup_business_hours_active=getattr(mapping, 'followup_business_hours_active', False),
                    followup_business_hours_start=getattr(mapping, 'followup_business_hours_start', '08:00'),
                    followup_business_hours_end=getattr(mapping, 'followup_business_hours_end', '18:00'),
                    followup_business_hours_days=getattr(mapping, 'followup_business_hours_days', [0, 1, 2, 3, 4]),
                    update_contact_on_trigger=getattr(mapping, 'update_contact_on_trigger', True),
                    contact_save_fields=getattr(mapping, 'contact_save_fields', None),
                    button_actions=getattr(mapping, 'button_actions', None),
                    feedback_filter=getattr(mapping, 'feedback_filter', None),
                    auto_create_invite=getattr(mapping, 'auto_create_invite', False),
                    invite_role=getattr(mapping, 'invite_role', 'aluno'),
                    invite_duration_hours=getattr(mapping, 'invite_duration_hours', 0),
                    invite_course_access=getattr(mapping, 'invite_course_access', []),
                    mcp_actions=getattr(mapping, 'mcp_actions', []) or [],
                    mcp_fallback_template_id=safe_mcp_fallback_template_id,
                    mcp_fallback_template_name=mcp_fallback_template_name,
                    mcp_fallback_variables_mapping=getattr(mapping, 'mcp_fallback_variables_mapping', []) or [],
                    mcp_fallback_button_actions=getattr(mapping, 'mcp_fallback_button_actions', None),
                    mcp_fallback_email_template_id=getattr(mapping, 'mcp_fallback_email_template_id', None),
                    mcp_fallback_email_subject=getattr(mapping, 'mcp_fallback_email_subject', None),
                    **extract_bussola_mapping_fields(mapping),
                    kanban_active=getattr(mapping, 'kanban_active', False),
                    kanban_pipeline_id=getattr(mapping, 'kanban_pipeline_id', None),
                    kanban_stage_id=getattr(mapping, 'kanban_stage_id', None),
                    kanban_product_name=getattr(mapping, 'kanban_product_name', None),
                    kanban_value=getattr(mapping, 'kanban_value', 0.0),
                    kanban_lost_reason=getattr(mapping, 'kanban_lost_reason', None),
                    email_active=getattr(mapping, 'email_active', False),
                    email_template_id=getattr(mapping, 'email_template_id', None),
                    email_funnel_id=getattr(mapping, 'email_funnel_id', None),
                    email_subject=getattr(mapping, 'email_subject', None),
                    lucroads_active=bool(getattr(mapping, 'lucroads_active', False)),
                    is_pinned=bool(getattr(mapping, 'is_pinned', False)),
                    pinned_at=getattr(mapping, 'pinned_at', None) if bool(getattr(mapping, 'is_pinned', False)) else None
                )
                db.add(db_mapping)

        db.commit()

        new_integration = db.query(models.WebhookIntegration).options(
            joinedload(models.WebhookIntegration.mappings)
        ).filter(models.WebhookIntegration.id == db_integration.id).first()
        
        return new_integration
    except Exception as e:
        db.rollback()
        logger.error(f"ERROR creating integration: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Erro interno ao salvar: {str(e)}")

@router.put("/{integration_id}", response_model=schemas.WebhookIntegration, summary="Atualizar integração existente")
def update_webhook_integration(
    integration_id: str,
    integration_update: schemas.WebhookIntegrationCreate,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if integration_update.mappings:
        for mapping in integration_update.mappings:
            is_fu_active = getattr(mapping, 'followup_active', False)
            if is_fu_active in [True, "true", "True", 1, "1"]:
                fu_delay = getattr(mapping, 'followup_delay_value', None)
                try:
                    if fu_delay is not None:
                        fu_delay = int(fu_delay)
                except (ValueError, TypeError):
                    fu_delay = None
                if fu_delay is None or fu_delay < 1:
                    raise HTTPException(
                        status_code=400,
                        detail="O tempo de espera do Follow-up deve ser no mínimo 1."
                    )

    try:
        uuid_obj = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")

    db_integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id
    ).first()
    
    if not db_integration:
        raise HTTPException(status_code=404, detail="Integration not found")
    
    # Validação de unicidade do custom_slug antes do bloco try principal
    raw_slug = getattr(integration_update, 'custom_slug', None)
    clean_slug = None
    if isinstance(raw_slug, str):
        clean_slug = raw_slug.strip().lower()
        if clean_slug:
            existing = db.query(models.WebhookIntegration).filter(
                models.WebhookIntegration.custom_slug == clean_slug,
                models.WebhookIntegration.id != uuid_obj
            ).first()
            if existing:
                raise HTTPException(
                    status_code=400,
                    detail="Este slug personalizado já está em uso por outra integração."
                )

    try:
        logger.info(f"🔄 [WEBHOOKS] Atualizando integração {integration_id} (Client {x_client_id})")
        
        from core.utils import sanitize_mojibake
        db_integration.name = sanitize_mojibake(integration_update.name)
        db_integration.platform = integration_update.platform
        db_integration.status = integration_update.status
        db_integration.custom_fields_mapping = integration_update.custom_fields_mapping
        db_integration.custom_slug = clean_slug if clean_slug else None

        db_integration.product_filtering = getattr(integration_update, 'product_filtering', False)
        db_integration.product_whitelist = [sanitize_mojibake(p) for p in (getattr(integration_update, 'product_whitelist', []) or [])]
        db_integration.discovered_products = [sanitize_mojibake(p) for p in (getattr(integration_update, 'discovered_products', []) or [])]
        db_integration.upsell_products = [sanitize_mojibake(p) for p in (getattr(integration_update, 'upsell_products', []) or [])]
        
        # Limpar mapeamentos antigos
        db.query(models.WebhookEventMapping).filter(
            models.WebhookEventMapping.integration_id == uuid_obj
        ).delete(synchronize_session='fetch')
        db.flush()
        
        if integration_update.mappings:
            for mapping in integration_update.mappings:
                safe_template_id = None
                safe_template_name = mapping.template_name
                if mapping.template_id:
                    tid_raw = str(mapping.template_id).strip().lower()
                    if tid_raw and tid_raw not in ["null", "undefined", "none"]:
                        try:
                            safe_template_id = int(tid_raw)
                            tpl = db.query(models.WhatsAppTemplateCache).filter(
                                models.WhatsAppTemplateCache.id == safe_template_id
                            ).first()
                            if tpl:
                                safe_template_name = tpl.name
                        except:
                            safe_template_id = None
                
                active_status = mapping.is_active if mapping.is_active is not None else True

                # Resolver nome do template de follow-up a partir do cache se necessário
                safe_followup_template_id = None
                followup_template_name = getattr(mapping, 'followup_template_name', None)
                
                if mapping.followup_template_id:
                    fu_tid_raw = str(mapping.followup_template_id).strip().lower()
                    if fu_tid_raw and fu_tid_raw not in ["null", "undefined", "none"]:
                        try:
                            safe_followup_template_id = int(fu_tid_raw)
                            if not followup_template_name:
                                fu_tpl = db.query(models.WhatsAppTemplateCache).filter(
                                    models.WhatsAppTemplateCache.id == safe_followup_template_id
                                ).first()
                                if fu_tpl:
                                    followup_template_name = fu_tpl.name
                        except:
                            pass
                
                # Resolver template alternativo de fallback MCP a partir do cache se necessário
                safe_mcp_fallback_template_id = None
                mcp_fallback_template_name = getattr(mapping, 'mcp_fallback_template_name', None)
                if getattr(mapping, 'mcp_fallback_template_id', None):
                    fb_tid_raw = str(mapping.mcp_fallback_template_id).strip().lower()
                    if fb_tid_raw and fb_tid_raw not in ["null", "undefined", "none"]:
                        try:
                            safe_mcp_fallback_template_id = int(fb_tid_raw)
                            fb_tpl = db.query(models.WhatsAppTemplateCache).filter(
                                models.WhatsAppTemplateCache.id == safe_mcp_fallback_template_id
                            ).first()
                            if fb_tpl:
                                mcp_fallback_template_name = fb_tpl.name
                        except Exception:
                            pass

                from services.webhook_automation.ab_test import prepare_mapping_ab_config
                try:
                    safe_ab_config = prepare_mapping_ab_config(
                        getattr(mapping, 'ab_test_config', None), db=db, client_id=x_client_id
                    )
                except ValueError as e_ab:
                    raise HTTPException(status_code=400, detail=str(e_ab))
                if safe_ab_config and not safe_template_name:
                    safe_template_name = safe_ab_config["variants"][0]["template_name"]

                db_mapping = models.WebhookEventMapping(
                    integration_id=uuid_obj,
                    event_type=mapping.event_type,
                    template_id=safe_template_id,
                    template_name=safe_template_name,
                    ab_test_config=safe_ab_config,
                    abort_on_utility_to_marketing=bool(getattr(mapping, 'abort_on_utility_to_marketing', True)),
                    template_language=getattr(mapping, 'template_language', 'pt_BR'),
                    template_components=getattr(mapping, 'template_components', []),
                    funnel_id=getattr(mapping, 'funnel_id', None),
                    delay_minutes=mapping.delay_minutes,
                    delay_seconds=mapping.delay_seconds,
                    variables_mapping=mapping.variables_mapping,
                    private_note=mapping.private_note,
                    cancel_events=mapping.cancel_events,
                    cancel_pending_on_trigger=mapping.cancel_pending_on_trigger,
                    cancel_event_types=mapping.cancel_event_types,
                    chatwoot_label=mapping_labels(mapping),  # campo único: junta as etiquetas internas legadas
                    internal_tags=None,
                    publish_external_event=mapping.publish_external_event,
                    send_as_free_message=getattr(mapping, 'send_as_free_message', False),
                    trigger_once=getattr(mapping, 'trigger_once', False),
                    manychat_active=getattr(mapping, 'manychat_active', False),
                    manychat_name=getattr(mapping, 'manychat_name', None),
                    manychat_phone=getattr(mapping, 'manychat_phone', None),
                    manychat_tag=getattr(mapping, 'manychat_tag', None),
                    manychat_tag_automation=getattr(mapping, 'manychat_tag_automation', False),
                    manychat_tag_include_date=getattr(mapping, 'manychat_tag_include_date', True),
                    manychat_tag_prefix=getattr(mapping, 'manychat_tag_prefix', None),
                    manychat_tag_rotation_time=getattr(mapping, 'manychat_tag_rotation_time', "08:00"),
                    manychat_tag_rotation_day=getattr(mapping, 'manychat_tag_rotation_day', 0),
                    manychat_start_date=getattr(mapping, 'manychat_start_date', None),
                    manychat_tag_alternative=getattr(mapping, 'manychat_tag_alternative', None),
                    product_name=getattr(mapping, 'product_name', None),
                    is_active=active_status,
                    followup_active=getattr(mapping, 'followup_active', False),
                    followup_template_id=safe_followup_template_id,
                    followup_template_name=followup_template_name,
                    followup_delay_value=getattr(mapping, 'followup_delay_value', 0),
                    followup_delay_unit=getattr(mapping, 'followup_delay_unit', 'minutes'),
                    followup_variables_mapping=getattr(mapping, 'followup_variables_mapping', []),
                    followup_business_hours_active=getattr(mapping, 'followup_business_hours_active', False),
                    followup_business_hours_start=getattr(mapping, 'followup_business_hours_start', '08:00'),
                    followup_business_hours_end=getattr(mapping, 'followup_business_hours_end', '18:00'),
                    followup_business_hours_days=getattr(mapping, 'followup_business_hours_days', [0, 1, 2, 3, 4]),
                    update_contact_on_trigger=getattr(mapping, 'update_contact_on_trigger', True),
                    contact_save_fields=getattr(mapping, 'contact_save_fields', None),
                    button_actions=getattr(mapping, 'button_actions', None),
                    feedback_filter=getattr(mapping, 'feedback_filter', None),
                    auto_create_invite=getattr(mapping, 'auto_create_invite', False),
                    invite_role=getattr(mapping, 'invite_role', 'aluno'),
                    invite_duration_hours=getattr(mapping, 'invite_duration_hours', 0),
                    invite_course_access=getattr(mapping, 'invite_course_access', []),
                    mcp_actions=getattr(mapping, 'mcp_actions', []) or [],
                    mcp_fallback_template_id=safe_mcp_fallback_template_id,
                    mcp_fallback_template_name=mcp_fallback_template_name,
                    mcp_fallback_variables_mapping=getattr(mapping, 'mcp_fallback_variables_mapping', []) or [],
                    mcp_fallback_button_actions=getattr(mapping, 'mcp_fallback_button_actions', None),
                    mcp_fallback_email_template_id=getattr(mapping, 'mcp_fallback_email_template_id', None),
                    mcp_fallback_email_subject=getattr(mapping, 'mcp_fallback_email_subject', None),
                    **extract_bussola_mapping_fields(mapping),
                    kanban_active=getattr(mapping, 'kanban_active', False),
                    kanban_pipeline_id=getattr(mapping, 'kanban_pipeline_id', None),
                    kanban_stage_id=getattr(mapping, 'kanban_stage_id', None),
                    kanban_product_name=getattr(mapping, 'kanban_product_name', None),
                    kanban_value=getattr(mapping, 'kanban_value', 0.0),
                    kanban_lost_reason=getattr(mapping, 'kanban_lost_reason', None),
                    email_active=getattr(mapping, 'email_active', False),
                    email_template_id=getattr(mapping, 'email_template_id', None),
                    email_funnel_id=getattr(mapping, 'email_funnel_id', None),
                    email_subject=getattr(mapping, 'email_subject', None),
                    lucroads_active=bool(getattr(mapping, 'lucroads_active', False)),
                    is_pinned=bool(getattr(mapping, 'is_pinned', False)),
                    pinned_at=getattr(mapping, 'pinned_at', None) if bool(getattr(mapping, 'is_pinned', False)) else None
                )
                db.add(db_mapping)

        db.commit()
        db.expire_all()
        
        updated_integration = db.query(models.WebhookIntegration).options(
            joinedload(models.WebhookIntegration.mappings)
        ).filter(models.WebhookIntegration.id == uuid_obj).first()
        
        return updated_integration
    except Exception as e:
        db.rollback()
        logger.error(f"ERROR updating integration: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Erro interno ao atualizar: {str(e)}")

@router.delete("/{integration_id}", summary="Excluir integração")
def delete_webhook_integration(
    integration_id: str,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    try:
        uuid_obj = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")

    db_integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id
    ).first()
    
    if not db_integration:
        raise HTTPException(status_code=404, detail="Integration not found")
    
    try:
        # Deleta explicitamente mapeamentos e histórico associados para evitar problemas com chave estrangeira no banco
        db.query(models.WebhookEventMapping).filter(
            models.WebhookEventMapping.integration_id == uuid_obj
        ).delete(synchronize_session='fetch')
        
        db.query(models.WebhookHistory).filter(
            models.WebhookHistory.integration_id == uuid_obj
        ).delete(synchronize_session='fetch')
        
        db.delete(db_integration)
        db.commit()
        return {"message": "Integration deleted successfully"}
    except Exception as delete_err:
        db.rollback()
        logger.error(f"ERROR deleting integration {integration_id}: {str(delete_err)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao excluir integração do banco de dados: {str(delete_err)}"
        )

@router.patch("/{integration_id}/pin", response_model=schemas.WebhookIntegration, summary="Fixar ou desafixar integração no topo (máximo 5)")
def toggle_pin_webhook_integration(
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

    if integration.is_pinned:
        integration.is_pinned = False
        integration.pinned_at = None
        db.commit()
        db.refresh(integration)
        logger.info(f"📌 [WEBHOOKS] Integração {integration.id} desafixada do topo.")
    else:
        pinned_count = db.query(models.WebhookIntegration).filter(
            models.WebhookIntegration.client_id == x_client_id,
            models.WebhookIntegration.is_pinned == True,
            models.WebhookIntegration.id != uuid_obj
        ).count()

        if pinned_count >= 5:
            raise HTTPException(
                status_code=400,
                detail="Você já atingiu o limite de 5 integrações fixadas no topo."
            )

        from datetime import datetime, timezone
        integration.is_pinned = True
        integration.pinned_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(integration)
        logger.info(f"📌 [WEBHOOKS] Integração {integration.id} fixada no topo com sucesso ({pinned_count + 1}/5).")

    cnt = db.query(func.count(models.WebhookHistory.id)).filter(
        models.WebhookHistory.integration_id == integration.id
    ).scalar()
    integration.history_count = cnt or 0

    return integration

@router.patch("/{integration_id}/mappings/{mapping_id}/pin", response_model=schemas.WebhookEventMapping, summary="Fixar ou desafixar gatilho no topo da lista")
def toggle_pin_webhook_mapping(
    integration_id: str,
    mapping_id: int,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    from datetime import datetime, timezone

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

    mapping = db.query(models.WebhookEventMapping).filter(
        models.WebhookEventMapping.id == mapping_id,
        models.WebhookEventMapping.integration_id == uuid_obj
    ).first()
    if not mapping:
        raise HTTPException(status_code=404, detail="Gatilho não encontrado")

    if mapping.is_pinned:
        mapping.is_pinned = False
        mapping.pinned_at = None
        logger.info(f"📌 [WEBHOOKS] Gatilho #{mapping.id} (integração {integration_id}) desafixado do topo.")
    else:
        mapping.is_pinned = True
        mapping.pinned_at = datetime.now(timezone.utc)
        logger.info(f"📌 [WEBHOOKS] Gatilho #{mapping.id} (integração {integration_id}) fixado no topo.")

    db.commit()
    db.refresh(mapping)
    return mapping

@router.patch("/{integration_id}/custom-fields-mapping", summary="Atualizar apenas o mapeamento de campos customizados")
def update_custom_fields_mapping(
    integration_id: str,
    mapping: dict,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    try:
        uuid_obj = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")

    db_integration = db.query(models.WebhookIntegration).filter(
        models.WebhookIntegration.id == uuid_obj,
        models.WebhookIntegration.client_id == x_client_id
    ).first()
    
    if not db_integration:
        raise HTTPException(status_code=404, detail="Integration not found")

    try:
        db_integration.custom_fields_mapping = mapping
        db.flush()
        
        from services.webhooks_utils import apply_custom_mapping_to_parsed_data, extract_nested_custom_fields, parse_webhook_payload
        from services.leads import upsert_webhook_lead
        
        histories = db.query(models.WebhookHistory).filter(
            models.WebhookHistory.integration_id == db_integration.id
        ).all()
        
        for history in histories:
            if not history.payload:
                continue
            try:
                parsed_data = parse_webhook_payload(db_integration.platform, history.payload)
                final_vars = apply_custom_mapping_to_parsed_data(history.payload, parsed_data, mapping)
                custom_vars = extract_nested_custom_fields(history.payload, mapping) if mapping else {}
                
                # Atualiza processed_data
                processed_dict = dict(history.processed_data or {})
                processed_dict.update(final_vars)
                processed_dict["custom_fields"] = custom_vars
                processed_dict["name"] = final_vars.get("name")
                processed_dict["phone"] = final_vars.get("phone")
                processed_dict["email"] = final_vars.get("email")
                processed_dict["product_name"] = final_vars.get("product_name")
                processed_dict["price"] = final_vars.get("price")
                processed_dict["payment_method"] = final_vars.get("payment_method")
                
                history.processed_data = processed_dict
                
                # Se o status era erro por falta de telefone e agora tem telefone, resolve!
                if history.status == "error" and history.error_message and "Telefone" in str(history.error_message) and final_vars.get("phone"):
                    history.status = "processed"
                    history.error_message = None
                
                # Atualiza na base de contatos (leads) se houver telefone
                if final_vars.get("phone"):
                    upsert_webhook_lead(
                        db, db_integration.client_id, db_integration.platform, final_vars,
                        event_time=history.created_at, force_time=True, contact_save_fields=None
                    )
            except Exception as re_err:
                logger.error(f"Error reprocessing history {history.id} on mapping update: {re_err}")
        
        db.commit()
        return {"status": "success", "custom_fields_mapping": mapping}
    except Exception as err:
        db.rollback()
        logger.error(f"Error updating custom fields mapping: {err}")
        raise HTTPException(status_code=500, detail="Erro interno ao salvar mapeamento")


DEFAULT_BUSSOLA_SAMPLE_MESSAGE = (
    "Olá, Aryaraj! Aqui está a sua leitura da Bússola Astrológica:\n\n"
    "*ÁREA:* Dinheiro e Prosperidade\n"
    "*MOMENTO ATUAL:* Momento de grande expansão e quebra de padrões limitantes.\n\n"
    "Suas configurações astrais apontam que o alinhamento com seu propósito trará resultados concretos "
    "nas próximas semanas. A autoconfiança é a chave para destravar seu potencial máximo.\n\n"
    "*CONSELHO DO ORÁCULO:* Valorize suas conquistas e avance sem hesitar!"
)


@router.get("/{integration_id}/bussola-quiz/sample-data", summary="Obter dados de exemplo ou último payload para prévia do PDF da Bússola")
def get_bussola_quiz_sample_data(
    integration_id: str,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    lead_name = "Aryaraj Alves Fernandes"
    birth_date = "20/05/1995 às 14:30"
    message_text = DEFAULT_BUSSOLA_SAMPLE_MESSAGE

    try:
        uuid_obj = uuid.UUID(integration_id)
        db_integration = db.query(models.WebhookIntegration).filter(
            models.WebhookIntegration.id == uuid_obj,
            models.WebhookIntegration.client_id == x_client_id
        ).first()

        if db_integration:
            last_history = db.query(models.WebhookHistory).filter(
                models.WebhookHistory.integration_id == db_integration.id
            ).order_by(models.WebhookHistory.created_at.desc()).first()

            if last_history and last_history.payload:
                from services.webhooks_utils import parse_webhook_payload
                parsed = parse_webhook_payload(db_integration.platform, last_history.payload)
                if parsed.get("name"):
                    lead_name = parsed.get("name")
                if parsed.get("nascimento_completo"):
                    birth_date = parsed.get("nascimento_completo")
                elif parsed.get("nascimento_data"):
                    birth_date = parsed.get("nascimento_data")
                if parsed.get("mensagem"):
                    message_text = parsed.get("mensagem")
    except Exception:
        pass

    from services.bussola_pdf_service import format_bussola_display_filename
    display_filename, _ = format_bussola_display_filename(lead_name)

    return {
        "lead_name": lead_name,
        "birth_date": birth_date,
        "message_text": message_text,
        "display_filename": display_filename
    }


@router.post("/{integration_id}/bussola-quiz/preview-pdf", summary="Renderizar PDF de prévia da leitura da Bússola")
def preview_bussola_quiz_pdf(
    integration_id: str,
    body: schemas.BussolaPdfPreviewRequest = None,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    lead_name = (body.lead_name if body and body.lead_name else None) or "Aryaraj Alves Fernandes"
    birth_date = (body.birth_date if body and body.birth_date else None) or "20/05/1995 às 14:30"
    message_text = (body.message_text if body and body.message_text else None) or DEFAULT_BUSSOLA_SAMPLE_MESSAGE

    from services.bussola_pdf_service import generate_bussola_pdf_bytes
    try:
        pdf_bytes = generate_bussola_pdf_bytes(
            lead_name=lead_name,
            birth_date=birth_date,
            message_text=message_text
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": "inline; filename=preview_bussola.pdf"}
        )
    except Exception as e:
        logger.error(f"Erro ao gerar prévia de PDF da Bússola: {e}")
        raise HTTPException(status_code=500, detail="Falha ao gerar o PDF de prévia")


@router.post("/{integration_id}/bussola-quiz/preview-cover", summary="Renderizar Imagem de Capa (1200x630) de prévia da Bússola")
def preview_bussola_quiz_cover(
    integration_id: str,
    body: schemas.BussolaPdfPreviewRequest = None,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    lead_name = (body.lead_name if body and body.lead_name else None) or "Aryaraj Alves Fernandes"
    birth_date = (body.birth_date if body and body.birth_date else None) or "20/05/1995 às 14:30"
    message_text = (body.message_text if body and body.message_text else None) or DEFAULT_BUSSOLA_SAMPLE_MESSAGE

    from services.bussola_pdf_service import generate_bussola_cover_image_bytes
    try:
        img_bytes = generate_bussola_cover_image_bytes(
            lead_name=lead_name,
            birth_date=birth_date,
            message_text=message_text
        )
        return Response(
            content=img_bytes,
            media_type="image/png",
            headers={"Content-Disposition": "inline; filename=preview_capa_bussola.png"}
        )
    except Exception as e:
        logger.error(f"Erro ao gerar prévia de Capa da Bússola: {e}")
        raise HTTPException(status_code=500, detail="Falha ao gerar a imagem de capa de prévia")


