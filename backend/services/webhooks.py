"""
ZapVoice - Orquestrador de Automação de Webhooks.
Módulo modularizado para processamento de regras, integrações, disparos de WhatsApp e E-mail.
Sub-módulos especializados localizados em `services/webhook_automation/`.
"""

from datetime import datetime, timedelta, timezone
from core.logger import logger
from rabbitmq_client import rabbitmq

# Reexportação de utilitários compatíveis com versões anteriores
from services.webhooks_utils import (
    compute_dynamic_manychat_tag,
    extract_mapped_variables,
    extract_nested_custom_fields,
    get_brasilia_now,
    normalize_event_type,
    parse_webhook_payload,
    replace_variables_in_string,
)

# Sub-módulos especializados de automação
from services.webhook_automation import (
    check_idempotency,
    check_24h_and_duplicity,
    handle_smart_interruption,
    generate_platform_and_bussola_invites,
    process_crm_kanban,
    handle_auto_skip,
    process_webhook_email_actions,
    build_and_schedule_whatsapp_trigger,
    schedule_followup_trigger,
)
from services.webhook_automation.ab_variables import (
    build_ab_components_by_variant,
    get_template_header_format,
    get_variant_variables_mapping,
)


async def process_webhook_automation(client_id: int, mapping: any, variables: dict, history_id: int):
    """
    Processa a automação principal do webhook:
    - Validação de idempotência e advisory lock
    - Interrupção Inteligente e bloqueios de 24h
    - Geração de convites e CRM Kanban
    - Disparos de E-mail Marketing e WhatsApp com Follow-up
    """
    from database import SessionLocal
    import models

    db = SessionLocal()
    history = None
    try:
        history = db.query(models.WebhookHistory).filter(models.WebhookHistory.id == history_id).first()
        if not history:
            logger.error(f"AUTO_PROCESS | Webhook #{history_id} não encontrado no banco.")
            return

        integration = db.query(models.WebhookIntegration).filter_by(id=mapping.integration_id).first()
        payload = history.payload or {}
        phone = variables.get("phone")

        # 1. Idempotência e Advisory Lock
        if check_idempotency(db, client_id, mapping, history, phone):
            return

        # 2. Resolução do nome do template / funil
        template_name = getattr(mapping, 'template_name', None)
        funnel_id = getattr(mapping, 'funnel_id', None)
        if mapping.template_id:
            tpl_cache = db.query(models.WhatsAppTemplateCache).filter(
                models.WhatsAppTemplateCache.id == mapping.template_id
            ).first()
            if tpl_cache:
                template_name = tpl_cache.name

        # 3. Validação de Unicidade / 24h Block
        if check_24h_and_duplicity(db, client_id, mapping, history, phone, template_name, funnel_id, variables):
            return

        # 4. Interrupção Inteligente (Cancelamento de pendentes e bloqueio de funis)
        await handle_smart_interruption(db, client_id, mapping, history, phone, variables)

        # 5. Geração Automática de Convites (ZapVoice e Bússola Astrológica)
        await generate_platform_and_bussola_invites(mapping, variables, history_id, client_id)

        # 5.5. Execução de Ações MCP Externas (Streamable HTTP, zero LLM)
        # Se falhar, lança McpExecutionError que marca o history como 'failed' e bloqueia o disparo.
        from services.mcp_client_service import (
            execute_mapping_mcp_actions,
            resolve_mcp_fallback_email,
            resolve_mcp_fallback_template,
        )
        await execute_mapping_mcp_actions(db, client_id, mapping, variables)

        effective_template_id = mapping.template_id
        fallback_variables_override = None
        used_mcp_fallback_template = False
        email_template_id = getattr(mapping, "email_template_id", None)
        email_subject_override = getattr(mapping, "email_subject", None)
        used_mcp_fallback_email = False
        if variables.get("_mcp_fallback_used"):
            template_name, effective_template_id, fb_vars, used_mcp_fallback_template = resolve_mcp_fallback_template(
                db=db,
                mapping=mapping,
                variables=variables,
                template_name=template_name,
                template_id=mapping.template_id,
                variables_mapping=mapping.variables_mapping,
            )
            email_template_id, email_subject_override, used_mcp_fallback_email = resolve_mcp_fallback_email(
                db=db,
                client_id=client_id,
                mapping=mapping,
                variables=variables,
                email_template_id=email_template_id,
                email_subject=email_subject_override,
            )
            if used_mcp_fallback_template:
                fallback_variables_override = fb_vars
                logger.info(
                    f"🔄 [MCP_FALLBACK_TPL] Webhook #{history_id} usará template alternativo '{template_name}' "
                    f"(conta já existente no MCP)."
                )
            if used_mcp_fallback_email:
                logger.info(
                    f"📧 [MCP_FALLBACK_EMAIL] Webhook #{history_id} usará template de e-mail alternativo "
                    f"#{email_template_id} (conta já existente no MCP)."
                )
            pdata_fb = dict(history.processed_data or {})
            pdata_fb["mcp_fallback_used"] = True
            pdata_fb["mcp_fallback_details"] = variables.get("_mcp_fallback_details") or []
            if used_mcp_fallback_template:
                pdata_fb["mcp_fallback_template_name"] = template_name
            if used_mcp_fallback_email:
                pdata_fb["mcp_fallback_email_template_id"] = email_template_id
            history.processed_data = pdata_fb
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(history, "processed_data")
            db.flush()

        # 6. Ação no CRM / Kanban de Vendas
        process_crm_kanban(db, client_id, mapping, phone, variables, integration, history_id, payload=payload)

        # 7. Validação de ações ativas (WhatsApp e E-mail Marketing)
        mapping_ab_cfg = getattr(mapping, "ab_test_config", None)
        has_ab_templates = bool(
            isinstance(mapping_ab_cfg, dict)
            and mapping_ab_cfg.get("enabled")
            and len(mapping_ab_cfg.get("variants") or []) >= 2
        )
        has_whatsapp_action = bool(template_name or funnel_id or has_ab_templates)
        email_funnel_id = getattr(mapping, "email_funnel_id", None)
        has_email_action = bool(email_template_id or email_funnel_id)

        if not has_whatsapp_action and not has_email_action:
            handle_auto_skip(db, client_id, mapping, history, phone, variables, integration)
            return

        # 7.1. Seleção de Variante A/B (se Teste A/B estiver ativo no gatilho e não estiver em template alternativo MCP)
        selected_ab_variant = None
        if has_ab_templates and not used_mcp_fallback_template:
            from services.webhook_automation.ab_test import select_webhook_ab_variant
            selected_ab_variant = select_webhook_ab_variant(db, mapping, client_id)
            if not selected_ab_variant:
                logger.error(
                    f"🛑 [WEBHOOK_AB] Todas as variantes do gatilho #{mapping.id} estão bloqueadas/reclassificadas."
                )
                history.status = "failed"
                history.error_message = (
                    "🛡️ Todos os templates do Teste A/B deste gatilho estão bloqueados ou foram reclassificados para Marketing."
                )
                db.commit()
                return
            template_name = selected_ab_variant["template_name"]
            variables["_ab_variant"] = selected_ab_variant["key"]
            variables["webhook_mapping_id"] = mapping.id
            if isinstance(history.processed_data, dict):
                hp = dict(history.processed_data)
                hp["ab_variant"] = selected_ab_variant["key"]
                hp["ab_template_name"] = template_name
                history.processed_data = hp
                from sqlalchemy.orm.attributes import flag_modified
                flag_modified(history, "processed_data")
                db.flush()

        # 8. Execução de E-mail Marketing (Template ou Funil)
        is_email_only = await process_webhook_email_actions(
            db=db,
            client_id=client_id,
            mapping=mapping,
            history=history,
            phone=phone,
            variables=variables,
            has_email_action=has_email_action,
            email_template_id=email_template_id,
            email_funnel_id=email_funnel_id,
            has_whatsapp_action=has_whatsapp_action,
            email_subject_override=email_subject_override,
            use_template_subject_if_override_empty=used_mcp_fallback_email,
        )
        if is_email_only:
            return

        # 9. Extração de variáveis e Formato de Header do WhatsApp
        header_format = None
        # No fallback MCP com template alternativo, usa o mapeamento de variáveis do template alternativo;
        # no A/B, cada variante tem o próprio template e o próprio mapeamento de variáveis.
        if used_mcp_fallback_template:
            active_variables_mapping = fallback_variables_override
        else:
            active_variables_mapping = get_variant_variables_mapping(mapping, selected_ab_variant)
        if selected_ab_variant:
            header_format = get_template_header_format(db, client_id, template_name)
        elif effective_template_id:
            try:
                tpl = db.query(models.WhatsAppTemplateCache).filter(
                    models.WhatsAppTemplateCache.id == effective_template_id
                ).first()
                if tpl and isinstance(tpl.components, list) and len(tpl.components) > 0:
                    header_comp = next((c for c in tpl.components if str(c.get("type", "")).upper() == "HEADER"), None)
                    if header_comp:
                        header_format = header_comp.get("format")
                    else:
                        header_format = "NONE"
            except Exception as e:
                logger.error(f"Erro ao obter header_format para mapping {mapping.id}: {e}")

        # Geração automática de PDF para a Bússola Quiz se aplicável
        integration_platform = getattr(integration, "platform", "").lower() if integration else ""
        has_bussola_pdf = False
        v_map = active_variables_mapping or []
        if isinstance(v_map, list):
            for v in v_map:
                if v.get("value") in ["bussola_pdf_auto", "bussola_pdf_url"] or v.get("custom_value") == "bussola_pdf_auto":
                    has_bussola_pdf = True
                    break
        elif isinstance(v_map, dict):
            if any(str(val) in ["bussola_pdf_auto", "bussola_pdf_url"] for val in v_map.values()):
                has_bussola_pdf = True

        if has_bussola_pdf or (integration_platform in ["bussola_quiz", "quiz_bussola", "landing_page_bussola_quiz"] and header_format == "DOCUMENT"):
            bussola_msg = variables.get("mensagem") or payload.get("mensagem")
            if bussola_msg:
                try:
                    from services.bussola_pdf_service import generate_and_upload_bussola_pdf
                    lead_name = variables.get("name") or "Consulente"
                    birth_date = variables.get("nascimento_completo") or variables.get("nascimento_data") or ""
                    pdf_url, display_filename = generate_and_upload_bussola_pdf(
                        lead_name=lead_name,
                        birth_date=birth_date,
                        message_text=bussola_msg
                    )
                    variables["bussola_pdf_url"] = pdf_url
                    variables["bussola_pdf_filename"] = display_filename
                    variables["document_content"] = bussola_msg
                    variables["media_url"] = pdf_url
                    variables["filename"] = display_filename
                    logger.info(f"📄 [WEBHOOK_AUTO_PDF] PDF da Bússola gerado: {pdf_url} ({display_filename})")
                except Exception as pdf_err:
                    logger.error(f"❌ [WEBHOOK_AUTO_PDF] Erro ao gerar PDF da Bússola: {pdf_err}")

        components = extract_mapped_variables(payload, variables, active_variables_mapping or {}, header_format)
        if selected_ab_variant:
            # Guarda os parâmetros de todas as variantes para o failover imediato usar os da variante de resgate
            variables["_ab_components_by_variant"] = build_ab_components_by_variant(
                db, client_id, mapping, payload, variables
            )
            logger.info(
                f"🧪 [WEBHOOK_AB_VARS] Gatilho #{mapping.id}: variante {selected_ab_variant['key']} "
                f"({template_name}) com {len(components)} componente(s) de variáveis."
            )

        private_msg_text = "true"
        mapping_note = getattr(mapping, "private_note", None)
        if mapping_note and mapping_note.lower() not in ("true", "false", ""):
            private_msg_text = mapping_note

        # Cálculo de Delay
        delay_min = mapping.delay_minutes or 0
        delay_seconds_map = mapping.delay_seconds or 0
        total_delay_sec = (delay_min * 60) + delay_seconds_map

        scheduled_time = datetime.now(timezone.utc)
        if total_delay_sec > 0:
            scheduled_time = scheduled_time + timedelta(seconds=total_delay_sec)
            status = "queued"
        else:
            status = "processing"

        # Checagem de Blacklist
        from services.blocked_contacts_service import is_contact_blocked
        is_contact_blacklisted = is_contact_blocked(db, client_id, phone)
        if is_contact_blacklisted:
            status = "cancelled"
            logger.info(f"🚫 [WEBHOOK_BLOCKED] Contato {phone} está na Blacklist. Disparo agendado como cancelado.")

        # 10. Criação do ScheduledTrigger principal de WhatsApp
        st, webhook_conversation_id = build_and_schedule_whatsapp_trigger(
            db=db,
            client_id=client_id,
            mapping=mapping,
            history=history,
            variables=variables,
            phone=phone,
            template_name=template_name,
            funnel_id=funnel_id,
            payload=payload,
            total_delay_sec=total_delay_sec,
            scheduled_time=scheduled_time,
            status=status,
            is_contact_blacklisted=is_contact_blacklisted,
            components=components,
            private_msg_text=private_msg_text,
            button_actions_override=(
                getattr(mapping, "mcp_fallback_button_actions", None)
                if used_mcp_fallback_template
                else None
            ),
        )

        # 11. Agendamento do Gatilho de Follow-up
        schedule_followup_trigger(
            db=db,
            client_id=client_id,
            mapping=mapping,
            st=st,
            payload=payload,
            variables=variables,
            total_delay_sec=total_delay_sec,
            is_contact_blacklisted=is_contact_blacklisted
        )

        # 12. Execução Imediata via RabbitMQ (se sem delay e não bloqueado)
        if total_delay_sec <= 0 and not is_contact_blacklisted:
            await rabbitmq.publish("zapvoice_funnel_executions", {
                "trigger_id": st.id,
                "funnel_id": funnel_id,
                "conversation_id": webhook_conversation_id,
                "contact_phone": phone,
                "contact_name": variables.get("name")
            })

        history.status = "processed"
        pdata = dict(history.processed_data or {})
        pdata["trigger_id"] = st.id
        history.processed_data = pdata
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(history, "processed_data")
        db.commit()
        logger.info(f"✅ AUTO_SUCCESS | Webhook #{history_id} processado com sucesso. Trigger ID: {st.id}")

        try:
            await rabbitmq.publish_event("webhook_history_update", {
                "history_id": int(history.id),
                "integration_id": str(history.integration_id),
                "client_id": int(client_id),
                "event_type": history.event_type,
                "status": "processed",
                "processed_data": history.processed_data,
                "duplicate_count": history.duplicate_count or 0,
                "is_new": False
            })
        except Exception as ws_err:
            logger.warning(f"Erro ao emitir evento WS de webhook processed: {ws_err}")

    except Exception as e:
        logger.error(f"❌ AUTO_ERROR | Falha ao processar automação #{history_id}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        if history:
            try:
                history.status = "failed"
                history.error_message = str(e)
                db.commit()
                await rabbitmq.publish_event("webhook_history_update", {
                    "history_id": int(history.id),
                    "integration_id": str(history.integration_id),
                    "client_id": int(client_id),
                    "event_type": history.event_type,
                    "status": "failed",
                    "error_message": str(e),
                    "processed_data": history.processed_data,
                    "duplicate_count": history.duplicate_count or 0,
                    "is_new": False
                })
            except Exception as ws_err:
                logger.warning(f"Erro ao emitir evento WS de webhook failed: {ws_err}")
    finally:
        db.close()
