import logging
import json
import random
from datetime import datetime, timezone
from sqlalchemy import text
from database import SessionLocal
import models
from core.engine.executor import execute_funnel
from chatwoot_client import ChatwootClient
from core.logger import setup_logger

logger = setup_logger("Worker.Funnel")

async def handle_funnel_execution(data: dict):
    """
    Handler para execução de funis (processamento de jobs do RabbitMQ)
    """
    trigger_id = data.get("trigger_id")
    if not trigger_id:
        logger.error("❌ Job de Funil sem trigger_id")
        return

    db = SessionLocal()
    
    # 1. Trava de Segurança (Advisory Lock) por Trigger ID
    # Usamos um namespace diferente (2000000 + ID) para evitar conflitos com outros locks
    lock_id = 2000000 + int(trigger_id)
    
    # Lock não-bloqueante para evitar travar o event loop do worker
    # Lock não-bloqueante: se outra thread/worker já estiver processando este Trigger, descarta a duplicata imediatamente
    if db.bind.dialect.name == 'postgresql':
        locked = db.execute(text("SELECT pg_try_advisory_xact_lock(:id)"), {"id": lock_id}).scalar()
        if not locked:
            logger.warning(f"⚠️ [FUNNEL_LOCK] Trigger {trigger_id} já está bloqueado por outro worker ativo. Descartando job duplicado.")
            return

    try:
        # Refresh do estado do trigger
        trigger = db.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.id == trigger_id).first()
        
        if not trigger:
            logger.warning(f"⚠️ Trigger {trigger_id} não encontrado.")
            return

        if trigger.status in ['completed', 'failed'] and not data.get("force"):
            logger.info(f"⏭️ Trigger {trigger_id} já está em estado final ({trigger.status}). Pulando.")
            return

        contact_phone = data.get("contact_phone") or trigger.contact_phone
        client_id = trigger.client_id
        
        logger.info(f"🎡 [WORKER] Recebido Job de Funil! Trigger ID: {trigger_id} | Phone: {contact_phone}")

        # Checagem de Blacklist (Contato Bloqueado)
        from services.blocked_contacts_service import is_contact_blocked
        if not getattr(trigger, 'skip_block_check', False) and is_contact_blocked(db, client_id, contact_phone):
            logger.warning(f"🚫 [BLOCKED_CONTACT] Contato {contact_phone} está bloqueado na Blacklist. Job #{trigger.id} cancelado.")
            trigger.status = 'cancelled'
            trigger.failure_reason = "Contato bloqueado na Blacklist (envios suspensos)"
            db.commit()
            return

        # Checagem de integridade de Follow-up (Disparo Pai)
        if getattr(trigger, 'is_followup', False) and trigger.parent_id and isinstance(trigger.parent_id, int):
            parent_trigger = db.query(models.ScheduledTrigger).get(trigger.parent_id)
            if parent_trigger:
                if parent_trigger.status in ['failed', 'cancelled'] or (parent_trigger.total_delivered or 0) == 0:
                    logger.warning(f"🚫 [FOLLOWUP_BLOCKED] Disparo pai #{parent_trigger.id} não foi entregue com sucesso (status={parent_trigger.status}, delivered={parent_trigger.total_delivered}). Follow-up #{trigger.id} cancelado.")
                    trigger.status = 'cancelled'
                    trigger.failure_reason = f"Disparo pai #{parent_trigger.id} não foi entregue com sucesso (status={parent_trigger.status})"
                    db.commit()
                    return

        try:
            # Marcar como processando antes de começar
            if trigger.status != 'processing':
                trigger.status = 'processing'
                trigger.updated_at = datetime.now(timezone.utc)
                db.commit()

            chatwoot_cl = ChatwootClient(client_id=client_id)
            
            # Inbox ID Efetivo (Trigger > Config Global)
            effective_inbox_id = trigger.chatwoot_inbox_id
            if not effective_inbox_id:
                from config_loader import get_setting
                inbox_id_str = get_setting("CHATWOOT_SELECTED_INBOX_ID", client_id=client_id)
                if inbox_id_str and str(inbox_id_str).isdigit():
                    effective_inbox_id = int(inbox_id_str)

            # CASO 1: TEMPLATE DIRETO (Sem Funil Grafo)
            if trigger.template_name:
                logger.info(f"📄 Gatilho de Template Direto: {trigger.template_name} para {contact_phone} | Inbox: {effective_inbox_id}")

                # DRY-RUN: Teste de Escala — simula o disparo sem enviar para a API do WhatsApp
                if getattr(trigger, 'is_stress_test', False):
                    logger.info(f"🧪 [STRESS_TEST] Disparo simulado (dry-run) para {contact_phone} | Template: {trigger.template_name}")
                    # Simula métricas aleatórias realistas
                    sim_delivered = 1 if random.random() < 0.92 else 0
                    sim_read = 1 if sim_delivered and random.random() < 0.72 else 0
                    sim_interaction = 1 if sim_read and random.random() < 0.25 else 0
                    trigger.status = 'completed'
                    trigger.failure_reason = None
                    trigger.total_sent = 1
                    trigger.total_delivered = sim_delivered
                    trigger.total_read = sim_read
                    trigger.total_interactions = sim_interaction
                    sim_pdata = trigger.processed_data if isinstance(trigger.processed_data, dict) else {}
                    db.add(models.MessageStatus(
                        trigger_id=trigger.id,
                        message_id=f"stress_test_{trigger.id}",
                        phone_number=contact_phone,
                        status='simulated',
                        message_type='TEMPLATE',
                        template_name=trigger.template_name,
                        ab_variant=sim_pdata.get("_ab_variant"),
                        content=f"[SIMULADO] Template: {trigger.template_name}",
                        delivered_counted=bool(sim_delivered),
                        read_counted=bool(sim_read),
                        interaction_counted=bool(sim_interaction),
                    ))
                    db.commit()
                    return

                # 0. Checagem de Trava de 24h (Deduplicação / Interrupção Inteligente)
                from services.template_history_service import is_template_sent_in_last_24h, record_template_dispatch
                if not getattr(trigger, 'skip_block_check', False) and is_template_sent_in_last_24h(db, client_id, contact_phone, trigger.template_name):
                    logger.warning(f"🚫 [24H_BLOCK] Template '{trigger.template_name}' bloqueado para {contact_phone} nas últimas 24h. Trigger #{trigger.id} cancelado.")
                    trigger.status = 'cancelled'
                    trigger.failure_reason = "Template bloqueado pela regra de 24h (Interrupção Inteligente ou envio recente)"
                    db.commit()
                    return

                # 0.5. Garantir que documento de cabeçalho (ex: PDF da Bússola) possua URL válida
                from services.bussola_pdf_service import ensure_trigger_document_link
                effective_components = ensure_trigger_document_link(db, trigger)
                if effective_components != trigger.template_components:
                    trigger.template_components = effective_components
                    db.commit()

                # 1. Enviar Template via Meta
                res = await chatwoot_cl.send_template(
                    contact_phone,
                    trigger.template_name,
                    trigger.template_language or "pt_BR",
                    effective_components
                )

                if res and not res.get("error"):
                    msg_id_raw = res.get("messages", [{}])[0].get("id") if res.get("messages") else "template_sent"
                    msg_id = str(msg_id_raw).replace("wamid.", "")

                    # Registrar envio no histórico de 24h
                    record_template_dispatch(db, client_id, contact_phone, trigger.template_name, trigger.id)

                    # Buscar o conteúdo real do template do cache para enviar no webhook de memória
                    from core.engine.utils import apply_vars
                    global_vars = db.query(models.GlobalVariable).filter(
                        models.GlobalVariable.client_id == client_id
                    ).all()
                    global_map = {v.name: v.value for v in global_vars}

                    template_cache = db.query(models.WhatsAppTemplateCache).filter(
                        models.WhatsAppTemplateCache.client_id == client_id,
                        models.WhatsAppTemplateCache.name == trigger.template_name
                    ).first()

                    if template_cache and template_cache.body:
                        real_content = apply_vars(template_cache.body, trigger, global_map)
                        logger.info(f"📄 [DIRECT] Conteúdo real do template resolvido: {real_content[:80]}...")
                    else:
                        real_content = f"[Template: {trigger.template_name}]"
                        logger.warning(f"⚠️ [DIRECT] Template '{trigger.template_name}' não encontrado no cache. Usando nome como fallback.")

                    tpl_media_url = None
                    if trigger.template_components:
                        for comp in trigger.template_components:
                            if str(comp.get("type", "")).lower() == "header":
                                params = comp.get("parameters", [])
                                for param in params:
                                    param_type = str(param.get("type", "")).lower()
                                    if param_type in ["image", "video", "document"]:
                                        media_data = param.get(param_type, {})
                                        if isinstance(media_data, dict):
                                            tpl_media_url = media_data.get("link") or media_data.get("url")

                    # 2. Preparar nota privada para envio pós-entrega (se configurada)
                    final_note = None
                    if trigger.private_message:
                        try:
                            from core.engine.utils import apply_vars
                            global_vars = db.query(models.GlobalVariable).filter(models.GlobalVariable.client_id == client_id).all()
                            global_map = {v.name: v.value for v in global_vars}

                            final_note = apply_vars(trigger.private_message, trigger, global_map)
                            if trigger.private_message == "true" or not final_note:
                                template_cache = db.query(models.WhatsAppTemplateCache).filter(
                                    models.WhatsAppTemplateCache.client_id == client_id,
                                    models.WhatsAppTemplateCache.name == trigger.template_name
                                ).first()
                                if template_cache and template_cache.body:
                                    final_note = apply_vars(template_cache.body, trigger, global_map)
                                else:
                                    final_note = f"[Template: {trigger.template_name}]"
                        except Exception as e_note_prep:
                            logger.error(f"⚠️ [DIRECT] Erro ao preparar nota privada: {e_note_prep}")

                    # Registrar no histórico de mensagens com o conteúdo real e pending_private_note
                    ab_var_key = (trigger.processed_data or {}).get("_ab_variant") if isinstance(trigger.processed_data, dict) else None
                    db.add(models.MessageStatus(
                        trigger_id=trigger.id,
                        message_id=msg_id,
                        phone_number=contact_phone,
                        status='sent',
                        message_type='TEMPLATE',
                        template_name=trigger.template_name,
                        ab_variant=ab_var_key,
                        content=real_content,
                        var5=tpl_media_url,
                        pending_private_note=final_note
                    ))
                    trigger.total_sent = (trigger.total_sent or 0) + 1
                    trigger.status = 'paused_waiting_delivery' if trigger.funnel_id else 'completed'
                    db.commit() # Commit IMEDIATO para liberar o message_id para o webhook de entrega
                    logger.info(f"✅ Template enviado para a fila da Meta para {contact_phone} (msg_id: {msg_id}). Conversa, etiquetas e notas só serão sincronizadas no chat após a confirmação de entrega (delivered).")

                    # 3. Se houver um Funil ZapVoice vinculado, aguardar confirmação de entrega
                    if trigger.funnel_id:
                        logger.info(f"⏳ [FUNIL-ZAPVOICE] Template enviado. Aguardando confirmação de entrega para iniciar o Funil {trigger.funnel_id}...")

                else:
                    err_reason = str(res.get("detail") if res else "Erro desconhecido na Meta API")
                    pdata_trig = trigger.processed_data if isinstance(trigger.processed_data, dict) else {}
                    ab_var_key = pdata_trig.get("_ab_variant")
                    wh_mapping_id = pdata_trig.get("webhook_mapping_id")

                    # Failover imediato no mesmo lead para Webhooks com Teste A/B ativo (#132015/#132016/#132001)
                    failover_succeeded = False
                    if ab_var_key and wh_mapping_id:
                        from services.bulk_ab_test import is_template_blocked_error
                        if is_template_blocked_error(err_reason):
                            from services.webhook_automation.ab_test import failover_webhook_ab_variant
                            next_var = failover_webhook_ab_variant(
                                db=db,
                                mapping_id=int(wh_mapping_id),
                                failed_variant_key=str(ab_var_key),
                                reason=err_reason,
                                client_id=client_id,
                            )
                            if next_var:
                                retry_tpl = next_var["template_name"]
                                retry_lang = next_var.get("language") or trigger.template_language or "pt_BR"
                                # Cada variante tem as próprias variáveis (montadas no recebimento do webhook)
                                comps_by_variant = pdata_trig.get("_ab_components_by_variant") or {}
                                retry_components = comps_by_variant.get(str(next_var["key"]).upper())
                                if retry_components is None:
                                    retry_components = trigger.template_components or []
                                retry_res = await chatwoot_cl.send_template(
                                    contact_phone,
                                    retry_tpl,
                                    retry_lang,
                                    retry_components,
                                )
                                if retry_res and not retry_res.get("error"):
                                    retry_raw = retry_res.get("result") or retry_res
                                    retry_msg_id = (retry_raw.get("messages", [{}])[0].get("id") or retry_raw.get("id", "")).replace("wamid.", "")
                                    if retry_msg_id:
                                        trigger.template_name = retry_tpl
                                        trigger.template_components = retry_components
                                        updated_pdata = dict(pdata_trig)
                                        updated_pdata["_ab_variant"] = next_var["key"]
                                        trigger.processed_data = updated_pdata
                                        from sqlalchemy.orm.attributes import flag_modified
                                        flag_modified(trigger, "processed_data")
                                        db.add(models.MessageStatus(
                                            trigger_id=trigger.id,
                                            message_id=retry_msg_id,
                                            phone_number=contact_phone,
                                            status='sent',
                                            message_type='TEMPLATE',
                                            template_name=retry_tpl,
                                            ab_variant=next_var["key"],
                                            content=f"[Template: {retry_tpl}]",
                                        ))
                                        trigger.total_sent = (trigger.total_sent or 0) + 1
                                        trigger.status = 'paused_waiting_delivery' if trigger.funnel_id else 'completed'
                                        failover_succeeded = True

                    if not failover_succeeded:
                        fail_msg = models.MessageStatus(
                            trigger_id=trigger.id,
                            phone_number=contact_phone,
                            contact_name=trigger.contact_name,
                            status='failed',
                            failure_reason=err_reason,
                            message_type='TEMPLATE',
                            template_name=trigger.template_name,
                            ab_variant=ab_var_key,
                        )
                        db.add(fail_msg)
                        from services.meta_failure_policy import apply_meta_failure_policy
                        policy_action = apply_meta_failure_policy(
                            db, fail_msg, trigger, err_reason, client_id=trigger.client_id
                        )
                        if policy_action != "retrying":
                            trigger.status = 'failed'
                            trigger.failure_reason = fail_msg.failure_reason or err_reason
                        logger.error(f"❌ Falha ao enviar template: {fail_msg.failure_reason or err_reason}")
                
                db.commit()

            # CASO 2: EXECUÇÃO DE FUNIL (Grafo ou Legado)
            elif trigger.funnel_id:
                # DRY-RUN: Teste de Escala — simula o funil sem executar nós reais
                if getattr(trigger, 'is_stress_test', False):
                    logger.info(f"🧪 [STRESS_TEST] Funil #{trigger.funnel_id} simulado (dry-run) para {contact_phone}")
                    sim_delivered = 1 if random.random() < 0.92 else 0
                    sim_read = 1 if sim_delivered and random.random() < 0.72 else 0
                    sim_interaction = 1 if sim_read and random.random() < 0.25 else 0
                    trigger.status = 'completed'
                    trigger.failure_reason = None
                    trigger.total_sent = 1
                    trigger.total_delivered = sim_delivered
                    trigger.total_read = sim_read
                    trigger.total_interactions = sim_interaction
                    db.commit()
                    return

                logger.info(f"🚀 Iniciando execução de Funil {trigger.funnel_id} para {contact_phone}")
                await execute_funnel(
                    funnel_id=trigger.funnel_id, 
                    conversation_id=trigger.conversation_id, 
                    trigger_id=trigger.id,
                    contact_phone=contact_phone, 
                    db=db, 
                    skip_block_check=getattr(trigger, 'skip_block_check', False),
                    chatwoot_contact_id=trigger.chatwoot_contact_id, 
                    chatwoot_account_id=trigger.chatwoot_account_id, 
                    chatwoot_inbox_id=effective_inbox_id
                )
                logger.info(f"✅ Execução de funil concluída para {contact_phone} (Trigger: {trigger_id})")
            
            else:
                logger.warning(f"⚠️ Job {trigger_id} sem ação definida (Sem Funil e Sem Template)")
                trigger.status = 'failed'
                trigger.failure_reason = "Sem ação definida (Funil ou Template)"
                db.commit()

        except Exception as e:
            logger.error(f"❌ Erro ao executar funil (Trigger {trigger_id}): {e}")
            trigger.status = 'failed'
            trigger.failure_reason = str(e)
            db.commit()

    finally:
        # pg_advisory_xact_lock libera automaticamente no commit/rollback
        db.commit()
        db.close()
