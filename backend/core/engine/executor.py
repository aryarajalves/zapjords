from core.logger import setup_logger
from datetime import datetime, timezone
import asyncio
import models
from chatwoot_client import ChatwootClient
from config_loader import get_setting
from .utils import apply_vars
from .logging import log_node_execution
from .graph_executor import execute_graph_funnel
from .legacy_executor import execute_legacy_funnel

logger = setup_logger("FunnelEngine.Orchestrator")

# ZapVoice-only: Chatwoot removido — sem necessidade de delay para aguardar conversa no Chatwoot.
CONVERSATION_LOOKUP_DELAY_SECONDS = 0

async def execute_funnel(
    funnel_id: int, 
    conversation_id: int, 
    trigger_id: int, 
    contact_phone: str, 
    db, 
    skip_block_check: bool = False,
    chatwoot_contact_id: int = None,
    chatwoot_account_id: int = None,
    chatwoot_inbox_id: int = None
):
    funnel = db.query(models.Funnel).get(funnel_id)
    trigger = db.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.id == trigger_id).with_for_update(skip_locked=True).first()

    if not funnel or not trigger: return
    if trigger.status == 'completed': return

    chatwoot = ChatwootClient(client_id=trigger.client_id, account_id=chatwoot_account_id)
    global_vars = db.query(models.GlobalVariable).filter(models.GlobalVariable.client_id == trigger.client_id).all()
    global_map = {v.name: v.value for v in global_vars}
    
    def apply_vars_func(text): return apply_vars(text, trigger, global_map)

    # Se o gatilho já estiver 'completed', não re-executa.
    if trigger.status == 'completed':
        logger.info(f"⏭️ [ENGINE] Trigger {trigger_id} já concluído. Pulando.")
        return

    # Garantir status 'processing'
    if trigger.status != 'processing':
        trigger.status = 'processing'
        trigger.updated_at = datetime.now(timezone.utc)
        db.commit()

    # NOTA: O sistema de bloqueio (BlockedContact / RestingContact) se aplica
    # EXCLUSIVAMENTE a disparos em massa (bulk sends).
    # Funis NÃO são bloqueados por esse sistema — contatos bloqueados ainda podem
    # receber funis via webhook, agendamento ou disparo manual pelo chat.
    clean_phone = ''.join(filter(str.isdigit, contact_phone))

    # Discovery Log
    resolved_account_id = chatwoot_account_id or trigger.chatwoot_account_id
    if not resolved_account_id:
        cw_acc_str = get_setting("CHATWOOT_ACCOUNT_ID", "1", client_id=trigger.client_id)
        if cw_acc_str:
            try:
                resolved_account_id = int(cw_acc_str)
            except ValueError:
                resolved_account_id = cw_acc_str
            # Persistir no banco de dados para consultas futuras
            trigger.chatwoot_account_id = resolved_account_id
            db.commit()

    client_name = get_setting("CLIENT_NAME", "ZAPVOICE", client_id=trigger.client_id)
    logger.info(f"🔍 [ENGINE] Iniciando orquestração para Trigger {trigger_id} (Funil {funnel_id})")
    log_node_execution(db, trigger, 'DISCOVERY', 'completed', f'{client_name}: Contexto Sincronizado', {
        "account_id": resolved_account_id,
        "conversation_id": conversation_id or trigger.conversation_id,
        "contact_id": chatwoot_contact_id or trigger.chatwoot_contact_id
    })

    # Apply Labels (Sync)
    target_convo_id = conversation_id or trigger.conversation_id
    
    if not target_convo_id:
        # ETAPA 1: Aguardar para permitir que a conversa criada pela mensagem do usuário
        # esteja disponível no Chatwoot antes de buscar/criar uma nova.
        logger.info(f"⏳ [ENGINE] conversation_id ausente para {contact_phone}. Aguardando {CONVERSATION_LOOKUP_DELAY_SECONDS}s antes de buscar conversa existente...")
        await asyncio.sleep(CONVERSATION_LOOKUP_DELAY_SECONDS)

        # ETAPA 2: Tentar recuperar via ContactWindow (cache local)
        try:
            window = db.query(models.ContactWindow).filter(
                models.ContactWindow.phone == clean_phone,
                models.ContactWindow.client_id == trigger.client_id
            ).first()
            if window and window.chatwoot_conversation_id:
                from datetime import timedelta
                now_utc = datetime.now(timezone.utc)

                # Valida inbox: se soubermos o inbox esperado, a conversa deve ser do mesmo inbox
                inbox_id_str_val = get_setting("CHATWOOT_SELECTED_INBOX_ID", client_id=trigger.client_id)
                expected_inbox = int(inbox_id_str_val) if inbox_id_str_val and str(inbox_id_str_val).isdigit() else None
                inbox_ok = (not expected_inbox) or (window.chatwoot_inbox_id == expected_inbox)

                # Valida janela de 24h: a última interação deve ter sido nas últimas 24h
                last_ia = window.last_interaction_at
                if last_ia and last_ia.tzinfo is None:
                    last_ia = last_ia.replace(tzinfo=timezone.utc)
                window_ok = last_ia is not None and (now_utc - last_ia) < timedelta(hours=24)

                if inbox_ok and window_ok:
                    target_convo_id = window.chatwoot_conversation_id
                    trigger.conversation_id = target_convo_id
                    conversation_id = target_convo_id
                    db.commit()
                    logger.info(f"🎯 [ENGINE] Conversa {target_convo_id} recuperada via ContactWindow para {clean_phone} (inbox={window.chatwoot_inbox_id}, última interação={last_ia})")
                else:
                    logger.warning(
                        f"⚠️ [ENGINE] ContactWindow ignorado para {clean_phone}: "
                        f"inbox_ok={inbox_ok} (esperado={expected_inbox}, atual={window.chatwoot_inbox_id}), "
                        f"window_ok={window_ok} (última interação={last_ia}). Buscando via API..."
                    )
        except Exception as e_win:
            logger.error(f"❌ [ENGINE] Erro ao recuperar conversa via ContactWindow: {e_win}")

        # ETAPA 3: Buscar ChatConversation local (ZapVoice-native, sem Chatwoot)
        if not target_convo_id:
            try:
                suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
                local_convo = db.query(models.ChatConversation).filter(
                    models.ChatConversation.client_id == trigger.client_id,
                    models.ChatConversation.phone.like(f"%{suffix}")
                ).first()
                if local_convo:
                    target_convo_id = local_convo.id
                    trigger.conversation_id = target_convo_id
                    conversation_id = target_convo_id
                    db.commit()
                    logger.info(f"✅ [ENGINE] ChatConversation local {target_convo_id} encontrada para {clean_phone}")
                else:
                    logger.warning(f"⚠️ [ENGINE] Nenhuma ChatConversation local encontrada para {clean_phone}.")
            except Exception as e_local:
                logger.error(f"❌ [ENGINE] Erro ao buscar ChatConversation local: {e_local}")
    
    # 1. Aplicar Etiquetas na conversa local (Chat Local)
    if trigger.chatwoot_label:
        try:
            from services.chat_label_service import apply_webhook_labels
            convo = apply_webhook_labels(
                db=db,
                client_id=trigger.client_id,
                phone=contact_phone,
                raw_labels=trigger.chatwoot_label,
                source="Webhook / Gatilho",
                contact_name=trigger.contact_name
            )
            if convo:
                trigger.conversation_id = convo.id
                conversation_id = convo.id
        except Exception as e_lbl:
            logger.error(f"❌ [ENGINE] Erro ao aplicar etiquetas localmente: {e_lbl}")


    # 2. Enviar Nota Privada na conversa local (Chat Local)
    if trigger.private_message:
        try:
            delay = trigger.private_message_delay or 0
            if delay > 0:
                logger.info(f"⏳ [ENGINE] Aguardando {delay}s para enviar nota privada...")
                await asyncio.sleep(delay)
            
            final_note = apply_vars_func(trigger.private_message)
            
            from phone_normalizer import normalize_phone
            clean_phone = normalize_phone(contact_phone)
            chat_convo = db.query(models.ChatConversation).filter(
                models.ChatConversation.client_id == trigger.client_id,
                models.ChatConversation.phone == clean_phone
            ).first()
            
            if not chat_convo:
                chat_convo = models.ChatConversation(
                    client_id=trigger.client_id,
                    phone=clean_phone,
                    contact_name=trigger.contact_name or clean_phone,
                    status="open",
                    unread_count=0
                )
                db.add(chat_convo)
                db.flush()

            chat_convo.private_note = final_note
            db.commit()

            chat_msg = models.ChatMessage(
                conversation_id=chat_convo.id,
                sender_type="system",
                message_type="text",
                content=f"📌 [Nota Privada]: {final_note}"
            )
            db.add(chat_msg)
            db.commit()

            try:
                from rabbitmq_client import rabbitmq
                payload_ws = {
                    "id": chat_msg.id,
                    "conversation_id": chat_msg.conversation_id,
                    "sender_type": chat_msg.sender_type,
                    "message_type": chat_msg.message_type,
                    "content": chat_msg.content,
                    "timestamp": chat_msg.timestamp.isoformat() if chat_msg.timestamp else datetime.now(timezone.utc).isoformat(),
                    "client_id": trigger.client_id
                }
                asyncio.create_task(rabbitmq.publish_event("new_message", payload_ws))
            except Exception as e_ws:
                logger.error(f"Erro no WebSocket ao enviar nota privada: {e_ws}")
                
            trigger.conversation_id = chat_convo.id
            conversation_id = chat_convo.id
        except Exception as e_note:
            logger.error(f"❌ [ENGINE] Erro ao enviar nota privada localmente: {e_note}")

    try:
        if isinstance(funnel.steps, list):
            logger.info(f"📜 [ENGINE] Executando Funil Legado (Steps: {len(funnel.steps)})")
            await execute_legacy_funnel(trigger, funnel.steps, chatwoot, conversation_id, contact_phone, db, apply_vars_func)
        else:
            logger.info(f"🕸️ [ENGINE] Executando Funil em Grafo")
            await execute_graph_funnel(trigger, funnel.steps, chatwoot, conversation_id, contact_phone, db, apply_vars_func, chatwoot_contact_id)
            
        db.refresh(trigger)
        logger.info(f"🏁 [ENGINE] Execução finalizada. Status final: {trigger.status}")
        if trigger.status not in ('queued', 'failed', 'cancelled', 'suspended'):
            trigger.status = 'completed'
            db.commit()
            
        if trigger.status == 'suspended':
            import os
            if os.getenv("SIMULATE_MESSAGING", "false").lower() in ("true", "1", "yes"):
                from core.engine.simulator import simulate_funnel_interaction
                asyncio.create_task(simulate_funnel_interaction(trigger.id))
            
        from rabbitmq_client import rabbitmq
        await rabbitmq.publish_event("trigger_updated", {
            "trigger_id": trigger.id,
            "status": trigger.status,
            "client_id": trigger.client_id
        })
    except Exception as e:
        logger.error(f"❌ Erro crítico no funil {trigger_id}: {e}")
        db.rollback()
        log_node_execution(db, trigger, "CRITICAL_ERROR", "failed", f"❌ ERRO CRÍTICO: {e}")
        trigger.status = 'failed'
        trigger.failure_reason = str(e)
        db.commit()
        
        try:
            from rabbitmq_client import rabbitmq
            loop = asyncio.get_running_loop()
            loop.create_task(rabbitmq.publish_event("trigger_updated", {
                "trigger_id": trigger.id,
                "status": trigger.status,
                "client_id": trigger.client_id
            }))
        except:
            pass
