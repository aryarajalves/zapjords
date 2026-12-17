import asyncio
import models
from core.logger import setup_logger
from datetime import datetime, timezone, timedelta
from sqlalchemy import text, or_
from services.discovery import discover_or_create_chatwoot_conversation
from config_loader import get_setting
from core.utils import robust_extract_labels
from services.utils.contact_name_helpers import is_generic_or_phone_name, find_best_contact_name_for_phone, resolve_and_update_conversation_name

# Access attributes via the main namespace module to support unit test patching
import core.worker.handlers.whatsapp as wah

logger = setup_logger("Worker.WhatsAppStatus")
_DEFERRED_POST_DELIVERY_SEMAPHORE = asyncio.Semaphore(4)

async def handle_deferred_post_delivery(trigger_id, message_id, status, msg_id, phone):
    """Processa ações pós-entrega com semáforo de pool e delay reduzido para sincronização imediata."""
    await asyncio.sleep(0.5)
    async with _DEFERRED_POST_DELIVERY_SEMAPHORE:
        await _run_deferred_post_delivery(trigger_id, message_id, status, msg_id, phone)

async def _run_deferred_post_delivery(trigger_id, message_id, status, msg_id, phone):
    db = None
    try:
        db = wah.SessionLocal()
        message_record = db.query(models.MessageStatus).get(message_id)
        if not message_record:
            logger.warning(f"⚠️ [DEFERRED_POST_DELIVERY] MessageStatus {message_id} não encontrado.")
            return
            
        trigger = db.query(models.ScheduledTrigger).get(trigger_id) if trigger_id else None
        
        # Garantir número de telefone canônico e normalizado com 9º dígito para a sincronização
        from services.utils.phone_utils import normalize_phone
        canonical_phone = (message_record.phone_number if message_record and message_record.phone_number else None) or (trigger.contact_phone if trigger and trigger.contact_phone else None) or phone
        phone = normalize_phone(canonical_phone) or canonical_phone
        
        # --- CRIAR CONVERSA E SALVAR TEMPLATE NO CHAT LOCAL APÓS ENTREGA ---
        template_name = message_record.template_name or (trigger.template_name if trigger else None)
        if not template_name and message_record.content and message_record.content.startswith("[Template: "):
            template_name = message_record.content.replace("[Template: ", "").replace("]", "")

        is_template_msg = (
            message_record.message_type == 'TEMPLATE' or
            bool(template_name and str(template_name).strip())
        )

        if is_template_msg:
            try:
                # Tentar extrair o client_id
                client_id = trigger.client_id if trigger else (int(message_record.var1) if message_record.var1 else None)
                if not client_id:
                    logger.warning(f"⚠️ [DEFERRED_POST_DELIVERY] client_id não encontrado para salvar chat local ({phone}).")
                    return

                # Reconstruir metadados do template (independente se nova ou existente)
                record_status = message_record.status or status or "sent"
                sent_time = message_record.timestamp.isoformat() if message_record.timestamp else datetime.now(timezone.utc).isoformat()
                updated_time = message_record.updated_at.isoformat() if message_record.updated_at else sent_time
                meta_data = {
                    "is_template": True,
                    "template_name": template_name or "Desconhecido",
                    "language": "pt_BR",
                    "header": None,
                    "buttons": [],
                    "status": record_status,
                    "sent_at": sent_time,
                    "is_mock": bool(msg_id and "MOCK_" in str(msg_id))
                }
                if record_status in ('delivered', 'read'):
                    meta_data["delivered_at"] = updated_time
                if record_status == 'read':
                    meta_data["read_at"] = updated_time
                if template_name:
                    tpl_cache = db.query(models.WhatsAppTemplateCache).filter(
                        models.WhatsAppTemplateCache.client_id == client_id,
                        models.WhatsAppTemplateCache.name == template_name
                    ).first()
                    if tpl_cache:
                        meta_data["language"] = tpl_cache.language
                        if tpl_cache.components:
                            header_comp = next((c for c in tpl_cache.components if c.get("type") == "HEADER"), None)
                            if header_comp:
                                meta_data["header"] = {
                                    "format": header_comp.get("format"),
                                    "text": header_comp.get("text")
                                }
                            btn_comp = next((c for c in tpl_cache.components if c.get("type") == "BUTTONS"), None)
                            if btn_comp and btn_comp.get("buttons"):
                                meta_data["buttons"] = [b.get("text") for b in btn_comp["buttons"]]

                # 1. Verificar se a mensagem de chat local já existe (busca tolerante com ou sem prefixo wamid.)
                clean_id = msg_id.replace("wamid.", "") if msg_id else ""
                wamid_full = f"wamid.{clean_id}" if clean_id and not msg_id.startswith("wamid.") else msg_id
                existing_chat_msg = db.query(models.ChatMessage).filter(
                    or_(
                        models.ChatMessage.wa_message_id == msg_id,
                        models.ChatMessage.wa_message_id == clean_id,
                        models.ChatMessage.wa_message_id == wamid_full
                    )
                ).first()

                clean_phone = "".join(filter(str.isdigit, str(phone)))
                suffix8 = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
                suffix9 = clean_phone[-9:] if len(clean_phone) >= 9 else clean_phone
                chat_convo = db.query(models.ChatConversation).filter(
                    models.ChatConversation.client_id == client_id,
                    or_(
                        models.ChatConversation.phone == clean_phone,
                        models.ChatConversation.phone.like(f"%{suffix8}"),
                        models.ChatConversation.phone.like(f"%{suffix9}")
                    )
                ).order_by(models.ChatConversation.id.desc()).first()

                from rabbitmq_client import rabbitmq

                if not existing_chat_msg:
                    is_new_convo = False
                    if not chat_convo:
                        convo_labels = robust_extract_labels(trigger.chatwoot_label) if (trigger and trigger.chatwoot_label) else []
                        cand_name = (trigger.contact_name if trigger else None) or message_record.contact_name
                        init_name = cand_name if not is_generic_or_phone_name(cand_name) else find_best_contact_name_for_phone(db, client_id, clean_phone)
                        chat_convo = models.ChatConversation(
                            client_id=client_id, phone=clean_phone,
                            contact_name=init_name or cand_name or clean_phone,
                            status="open", unread_count=0, labels=convo_labels
                        )
                        db.add(chat_convo)
                        db.flush()
                        is_new_convo = True
                        logger.info(f"🆕 [CHAT-LOCAL-POST-DELIVERY] Criada nova conversa local para {clean_phone} com etiquetas {convo_labels} (Client: {client_id})")
                    else:
                        resolve_and_update_conversation_name(db, chat_convo, candidate_name=(trigger.contact_name if trigger else None) or message_record.contact_name)
                        if trigger and trigger.chatwoot_label:
                            new_labels = robust_extract_labels(trigger.chatwoot_label)
                            if new_labels:
                                current_labels = list(chat_convo.labels or [])
                                current_lower = [l.lower() for l in current_labels]
                                for nl in new_labels:
                                    if nl.lower() not in current_lower:
                                        current_labels.append(nl)
                                        current_lower.append(nl.lower())
                                chat_convo.labels = current_labels
                                logger.info(f"🏷️ [CHAT-LOCAL-POST-DELIVERY] Mescladas etiquetas {new_labels} na conversa local existente {chat_convo.id}")

                    # Registrar a nova mensagem de template
                    chat_message = models.ChatMessage(
                        conversation_id=chat_convo.id,
                        sender_type="user",
                        user_id=None,  # Sempre None para automações exibirem badge 'Automação'
                        message_type="template",
                        content=message_record.content,
                        wa_message_id=msg_id,
                        status=record_status,
                        media_url=message_record.var5,
                        meta_data=meta_data
                    )
                    db.add(chat_message)
                    chat_convo.last_message_content = message_record.content
                    chat_convo.unread_count = 0
                    chat_convo.last_message_at = datetime.now(timezone.utc)
                    db.commit()
                    logger.info(f"💾 [CHAT-LOCAL-POST-DELIVERY] Mensagem de template #{msg_id} salva localmente (Convo ID: {chat_convo.id})")

                    if is_new_convo:
                        payload_ws_convo = {
                            "id": chat_convo.id,
                            "client_id": trigger.client_id if trigger else client_id,
                            "phone": chat_convo.phone,
                            "contact_name": chat_convo.contact_name,
                            "status": chat_convo.status,
                            "unread_count": chat_convo.unread_count,
                            "last_message_content": chat_convo.last_message_content,
                            "last_message_at": chat_convo.last_message_at.isoformat() if chat_convo.last_message_at else None
                        }
                        await rabbitmq.publish_event("conversation_created", payload_ws_convo)

                    payload_ws = {
                        "id": chat_message.id,
                        "conversation_id": chat_message.conversation_id,
                        "sender_type": chat_message.sender_type,
                        "message_type": chat_message.message_type,
                        "content": chat_message.content,
                        "media_url": chat_message.media_url,
                        "status": chat_message.status,
                        "read_at": meta_data.get("read_at"),
                        "delivered_at": meta_data.get("delivered_at"),
                        "sent_at": meta_data.get("sent_at"),
                        "meta_data": chat_message.meta_data,
                        "timestamp": chat_message.timestamp.isoformat() if chat_message.timestamp else datetime.now(timezone.utc).isoformat(),
                        "wa_message_id": chat_message.wa_message_id,
                        "client_id": trigger.client_id if trigger else client_id
                    }
                    await rabbitmq.publish_event("new_message", payload_ws)
                else:
                    # Mensagem já existia localmente: garantir que os metadados do template e status sejam atualizados
                    cur_meta = dict(existing_chat_msg.meta_data or {})
                    cur_meta.update(meta_data)
                    existing_chat_msg.meta_data = cur_meta
                    existing_chat_msg.status = record_status
                    existing_chat_msg.message_type = "template"
                    if not existing_chat_msg.user_id:
                        existing_chat_msg.sender_type = "user"
                    db.commit()
                    logger.info(f"🔄 [CHAT-LOCAL-POST-DELIVERY] Template #{existing_chat_msg.id} ({msg_id}) atualizado com metadados de template no chat.")

                    if trigger and trigger.chatwoot_label:
                        from services.chat_label_service import apply_webhook_labels
                        apply_webhook_labels(
                            db=db,
                            client_id=client_id,
                            phone=phone,
                            raw_labels=trigger.chatwoot_label,
                            source="Webhook / Disparo",
                            contact_name=trigger.contact_name
                        )

                    payload_ws_update = {
                        "id": existing_chat_msg.id,
                        "conversation_id": existing_chat_msg.conversation_id,
                        "sender_type": existing_chat_msg.sender_type,
                        "message_type": existing_chat_msg.message_type,
                        "content": existing_chat_msg.content,
                        "media_url": existing_chat_msg.media_url,
                        "status": existing_chat_msg.status,
                        "read_at": cur_meta.get("read_at"),
                        "delivered_at": cur_meta.get("delivered_at"),
                        "sent_at": cur_meta.get("sent_at"),
                        "meta_data": existing_chat_msg.meta_data,
                        "timestamp": existing_chat_msg.timestamp.isoformat() if existing_chat_msg.timestamp else datetime.now(timezone.utc).isoformat(),
                        "wa_message_id": existing_chat_msg.wa_message_id,
                        "client_id": trigger.client_id if trigger else client_id
                    }
                    await rabbitmq.publish_event("message_updated", payload_ws_update)

            except Exception as e_chat_sync:
                logger.error(f"❌ [CHAT-LOCAL-POST-DELIVERY] Erro ao sincronizar template localmente pós-entrega: {e_chat_sync}")

        is_bulk = False
        if trigger and trigger.is_bulk:
            is_bulk = True
        elif trigger and trigger.parent_id:
            parent_trigger = db.query(models.ScheduledTrigger).get(trigger.parent_id)
            if parent_trigger and parent_trigger.is_bulk:
                is_bulk = True

        # Garante aplicação de etiquetas do contato pós-entrega
        if trigger and getattr(trigger, "contact_labels", None):
            try:
                from services.contact_label_service import apply_contact_labels_locally
                apply_contact_labels_locally(
                    db=db, client_id=trigger.client_id, phone=phone,
                    raw_labels=trigger.contact_labels, contact_name=trigger.contact_name
                )
            except Exception as e_cl:
                logger.error(f"❌ [POST_DELIVERY] Erro ao aplicar etiquetas no contato: {e_cl}")

        if is_bulk:
            logger.info(f"⏭️ [DEFERRED_POST_DELIVERY] Trigger #{trigger_id} é um disparo em massa. Ignorando envio de nota privada.")
            return

        note_text = message_record.pending_private_note
        has_pending_note = bool(note_text and not message_record.private_note_posted)
        has_chatwoot_labels = bool(trigger and trigger.chatwoot_label)

        if (has_pending_note or has_chatwoot_labels):
            logger.info(f"📝 [DEFERRED_POST_DELIVERY] Sincronizando Chatwoot para {phone} pós-entrega (Trigger {trigger_id})")
            
            disc = await discover_or_create_chatwoot_conversation(
                client_id=trigger.client_id if trigger else (int(message_record.var1) if message_record.var1 else None),
                phone=phone,
                name=(trigger.contact_name if trigger else None) or message_record.contact_name or phone
            )
            
            if disc and disc.get("conversation_id"):
                conversation_id = disc["conversation_id"]
                cw = wah.ChatwootClient(client_id=trigger.client_id if trigger else (int(message_record.var1) if message_record.var1 else None))
                # 1. Enviar nota privada se pendente
                if has_pending_note:
                    try:
                        await cw.send_private_note(conversation_id, note_text)
                        message_record.private_note_posted = True
                        message_record.chatwoot_conversation_id = conversation_id
                        message_record.chatwoot_account_id = disc.get("account_id")
                        if trigger:
                            trigger.conversation_id = conversation_id
                        db.commit()
                        logger.info(f"✅ [DEFERRED_POST_DELIVERY] Nota privada postada com sucesso na conversa Chatwoot {conversation_id}")
                    except Exception as cw_err:
                        logger.error(f"❌ [DEFERRED_POST_DELIVERY] Erro ao enviar nota privada para a conversa Chatwoot {conversation_id}: {cw_err}")
                # 2. Aplicar etiquetas no Chatwoot se existirem
                if has_chatwoot_labels:
                    try:
                        clean_labels = robust_extract_labels(trigger.chatwoot_label)
                        if clean_labels:
                            await cw.add_label_to_conversation(conversation_id, clean_labels)
                            if trigger:
                                trigger.conversation_id = conversation_id
                            db.commit()
                            logger.info(f"🏷️ [DEFERRED_POST_DELIVERY] Etiquetas {clean_labels} aplicadas na conversa Chatwoot {conversation_id}")
                    except Exception as cw_lbl_err:
                        logger.error(f"❌ [DEFERRED_POST_DELIVERY] Erro ao aplicar etiquetas no Chatwoot {conversation_id}: {cw_lbl_err}")
            else:
                logger.warning(f"⚠️ [DEFERRED_POST_DELIVERY] Não foi possível encontrar/criar conversa no Chatwoot para {phone}")
                
    except Exception as e:
        logger.error(f"❌ Erro no processamento adiado (Trigger {trigger_id}): {e}")
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                pass

async def handle_whatsapp_statuses(db, statuses: list, value: dict):
    """
    Processa atualizações de status brutas da Meta
    """
    for status_data in statuses:
        msg_id = status_data.get("id")
        status = status_data.get("status")
        recipient = status_data.get("recipient_id")
        if msg_id:
            clean_id = msg_id.replace("wamid.", "")
            has_pg_lock = False
            if hasattr(db, 'bind') and db.bind is not None:
                dialect = getattr(db.bind, 'dialect', None)
                if dialect is not None and getattr(dialect, 'name', None) == 'postgresql':
                    has_pg_lock = True
            if has_pg_lock:
                db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": f"status_{clean_id}"})
            
            message_record = db.query(models.MessageStatus).filter(
                (models.MessageStatus.message_id == clean_id) |
                (models.MessageStatus.message_id == msg_id)
            ).first()
            
            if not message_record and recipient:
                recipient_norm = wah.normalize_phone_inbound(recipient)
                message_record = db.query(models.MessageStatus).filter(
                    models.MessageStatus.phone_number == recipient_norm,
                    models.MessageStatus.status == 'sent'
                ).order_by(models.MessageStatus.id.desc()).first()
                if message_record:
                    logger.info(f"🔄 [STATUS_MATCH] Associando wamid {clean_id} ao MessageStatus ID {message_record.id} (anteriormente {message_record.message_id})")
                    message_record.message_id = clean_id
            
            if message_record:
                trigger = db.query(models.ScheduledTrigger).get(message_record.trigger_id) if message_record.trigger_id else None
                old_status = message_record.status
                status_priority = {'sent': 1, 'delivered': 2, 'read': 3, 'failed': 0}
                if status_priority.get(status, 0) > status_priority.get(old_status, 0) or status == 'failed':
                    message_record.status = status
                    message_record.updated_at = datetime.now(timezone.utc)
                    trigger_delivered = False
                    is_first_charge = False
                    if status == 'failed':
                        meta_errors = status_data.get("errors", [])
                        reason = "Erro desconhecido da Meta"
                        if meta_errors:
                            err = meta_errors[0]
                            reason = f"Erro Meta {err.get('code')}: {err.get('title') or err.get('message') or 'Erro desconhecido'}"
                        message_record.failure_reason = reason
                        target_cid_fail = trigger.client_id if trigger else (int(message_record.var1) if message_record.var1 and str(message_record.var1).isdigit() else None)

                        from services.meta_failure_policy import apply_meta_failure_policy
                        policy_action = apply_meta_failure_policy(
                            db, message_record, trigger, reason, client_id=target_cid_fail
                        )

                        if trigger and policy_action != "retrying":
                            trigger.failure_reason = message_record.failure_reason or reason
                            # Disparo em massa: falha individual de um contato NUNCA derruba o disparo inteiro
                            # (o status final é decidido pela reconciliação ao processar todos os contatos).
                            if (
                                not getattr(trigger, 'is_bulk', False)
                                and (trigger.total_delivered or 0) == 0
                                and trigger.status != 'cancelled'
                            ):
                                trigger.status = 'failed'
                        
                        # Limpar bloqueio de ContactTemplateHistory para permitir reenvio imediato após falha da Meta
                        try:
                            clean_p_fail = ''.join(filter(str.isdigit, str(message_record.phone_number)))
                            p_suffix_fail = clean_p_fail[-10:] if len(clean_p_fail) >= 10 else clean_p_fail
                            target_cid_fail = trigger.client_id if trigger else (int(message_record.var1) if message_record.var1 else None)
                            del_history = db.query(models.ContactTemplateHistory).filter(
                                models.ContactTemplateHistory.template_name == message_record.template_name,
                                or_(
                                    models.ContactTemplateHistory.phone == clean_p_fail,
                                    models.ContactTemplateHistory.phone.like(f"%{p_suffix_fail}")
                                )
                            )
                            if target_cid_fail:
                                del_history = del_history.filter(models.ContactTemplateHistory.client_id == target_cid_fail)
                            del_history.delete(synchronize_session=False)
                        except Exception as e_clean_hist:
                            logger.warning(f"⚠️ [FAILED_CLEANUP] Erro ao limpar histórico de template na falha: {e_clean_hist}")

                        # Sincronizar falha com o Chat local para exibir alerta e botão de redisparo
                        try:
                            clean_p_fail = ''.join(filter(str.isdigit, str(message_record.phone_number)))
                            p_suffix_fail = clean_p_fail[-8:] if len(clean_p_fail) >= 8 else clean_p_fail
                            target_cid_fail = trigger.client_id if trigger else (int(message_record.var1) if message_record.var1 and str(message_record.var1).isdigit() else None)

                            chat_msg_fail = db.query(models.ChatMessage).filter(
                                models.ChatMessage.wa_message_id == msg_id
                            ).first()

                            if chat_msg_fail:
                                cur_meta = dict(chat_msg_fail.meta_data or {})
                                cur_meta["status"] = "failed"
                                cur_meta["failure_reason"] = reason
                                cur_meta["can_retry"] = True
                                if message_record.template_name:
                                    cur_meta["template_name"] = message_record.template_name
                                chat_msg_fail.meta_data = cur_meta
                                db.commit()

                                from rabbitmq_client import rabbitmq
                                payload_fail_ws = {
                                    "id": chat_msg_fail.id,
                                    "conversation_id": chat_msg_fail.conversation_id,
                                    "sender_type": chat_msg_fail.sender_type,
                                    "message_type": chat_msg_fail.message_type,
                                    "content": chat_msg_fail.content,
                                    "meta_data": chat_msg_fail.meta_data,
                                    "timestamp": chat_msg_fail.timestamp.isoformat() if chat_msg_fail.timestamp else datetime.now(timezone.utc).isoformat(),
                                    "client_id": target_cid_fail
                                }
                                await rabbitmq.publish_event("new_message", payload_fail_ws)
                        except Exception as e_fail_chat:
                            logger.error(f"❌ [CHAT-FAIL-SYNC] Erro ao sincronizar falha de template no chat: {e_fail_chat}")

                        if trigger and policy_action != "retrying":
                            # Cancelar follow-ups agendados caso o disparo pai tenha falhado definitivamente
                            try:
                                pending_fu = db.query(models.ScheduledTrigger).filter(
                                    models.ScheduledTrigger.parent_id == trigger.id,
                                    models.ScheduledTrigger.status.in_(["queued", "pending"])
                                ).all()
                                for fu in pending_fu:
                                    fu.status = "cancelled"
                                    fu.failure_reason = f"Disparo pai #{trigger.id} falhou na entrega ({reason})"
                                    logger.info(f"🚫 [FOLLOW-UP-AUTO-CANCEL] Follow-up #{fu.id} cancelado pois disparo pai #{trigger.id} falhou.")
                            except Exception as e_fu_cancel:
                                logger.warning(f"⚠️ [FOLLOW-UP-AUTO-CANCEL] Erro ao cancelar follow-ups: {e_fu_cancel}")
                            is_bsud = str(message_record.phone_number).startswith("BR.")
                            if not is_bsud:
                                try:
                                    clean_phone = ''.join(filter(str.isdigit, str(message_record.phone_number)))
                                    suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
                                    lead = db.query(models.WebhookLead).filter(
                                        models.WebhookLead.client_id == trigger.client_id,
                                        or_(
                                            models.WebhookLead.phone == clean_phone,
                                            models.WebhookLead.phone.like(f"%{suffix}")
                                        )
                                    ).first()
                                    if lead and lead.bsud:
                                        # Verificar se já tentamos o BSUD neste trigger
                                        already_tried = db.query(models.MessageStatus).filter(
                                            models.MessageStatus.trigger_id == trigger.id,
                                            models.MessageStatus.phone_number == lead.bsud
                                        ).first()
                                        if not already_tried:
                                            target_template_name = (trigger.template_name if trigger else None) or (message_record.template_name if message_record else None)
                                            if target_template_name:
                                                logger.info(f"🔄 [BSUD-FALLBACK-ASYNC] Falha no envio para o número normal {clean_phone}. Tentando BSUD '{lead.bsud}' com template '{target_template_name}'...")
                                                # Agendar o envio em background
                                                async def send_async_fallback(tid, client_id, bsud_id, t_name, lang, components):
                                                    try:
                                                        from chatwoot_client import ChatwootClient
                                                        from database import SessionLocal
                                                        cw = ChatwootClient(client_id=client_id)
                                                        fallback_res = await cw.send_template(
                                                            contact_phone=bsud_id,
                                                            template_name=t_name,
                                                            template_language=lang or "pt_BR",
                                                            template_components=components
                                                        )
                                                        if fallback_res and not fallback_res.get("error"):
                                                            new_wamid = (fallback_res.get("messages", [{}])[0].get("id") or fallback_res.get("id", "")).replace("wamid.", "")
                                                            db_fallback = SessionLocal()
                                                            new_ms = models.MessageStatus(
                                                                trigger_id=tid,
                                                                message_id=new_wamid,
                                                                phone_number=bsud_id,
                                                                contact_name=trigger.contact_name,
                                                                status='sent',
                                                                message_type='TEMPLATE',
                                                                content=message_record.content,
                                                                template_name=t_name
                                                            )
                                                            db_fallback.add(new_ms)
                                                            db_fallback.commit()
                                                            db_fallback.close()
                                                            logger.info(f"✅ [BSUD-FALLBACK-ASYNC] Fallback enviado com sucesso para {bsud_id}")
                                                    except Exception as ex:
                                                        logger.error(f"❌ [BSUD-FALLBACK-ASYNC] Erro ao disparar fallback: {ex}")
                                                
                                                asyncio.create_task(send_async_fallback(
                                                    trigger.id, 
                                                    trigger.client_id, 
                                                    lead.bsud, 
                                                    target_template_name, 
                                                    trigger.template_language,
                                                    trigger.template_components or []
                                                ))
                                            else:
                                                logger.warning(f"⚠️ [BSUD-FALLBACK-ASYNC] Ignorando envio BSUD '{lead.bsud}': nome do template não definido.")
                                except Exception as e_fallback:
                                    logger.error(f"❌ Erro no fluxo de fallback BSUD assíncrono: {e_fallback}")
                    
                    if status == 'delivered' and not message_record.delivered_counted:
                        message_record.delivered_counted = True
                        trigger_delivered = True
                        # Só é a primeira cobrança se nunca tivermos atribuído um preço a esta mensagem
                        if message_record.meta_price_brl is None:
                            is_first_charge = True
                    
                    if status == 'read' and not message_record.read_counted:
                        message_record.read_counted = True
                        if not message_record.delivered_counted:
                            message_record.delivered_counted = True
                            trigger_delivered = True
                            if message_record.meta_price_brl is None:
                                is_first_charge = True
                    
                    if is_first_charge:
                        # Extrair pricing da Meta
                        pricing = status_data.get("pricing", {})
                        category = pricing.get("category")
                        
                        if pricing:
                            from routers.webhooks.dispatches import META_CATEGORY_PRICES_BRL
                            price_brl = META_CATEGORY_PRICES_BRL.get(category, 0.0)
                            if not pricing.get("billable", True) or category == "service":
                                price_brl = 0.0
                            message_record.meta_price_category = category
                            message_record.meta_price_brl = price_brl
                            if trigger and str(category or "").strip().lower() == "marketing":
                                try:
                                    from services.bulk_utility_guard import handle_meta_pricing_marketing_detected
                                    handle_meta_pricing_marketing_detected(db, trigger, message_record, category)
                                except Exception as e_ug:
                                    logger.warning(f"⚠️ [UTILITY_GUARD] Erro na verificação em tempo real de pricing: {e_ug}")
                        else:
                            if trigger and not trigger.is_free_message:
                                price_brl = trigger.cost_per_unit or 0.35
                                message_record.meta_price_brl = price_brl
                                message_record.meta_price_category = "marketing"
                            else:
                                price_brl = 0.0
                                message_record.meta_price_brl = 0.0
                                message_record.meta_price_category = "service"
                                
                        if trigger:
                            cost_to_add = price_brl
                            paid_increment = 1 if price_brl > 0 else 0
                            
                            db.execute(
                                text("UPDATE scheduled_triggers SET total_cost = COALESCE(total_cost, 0) + :cost, total_paid_templates = COALESCE(total_paid_templates, 0) + :paid WHERE id = :tid"),
                                {"cost": cost_to_add, "paid": paid_increment, "tid": trigger.id}
                            )
                            if trigger.parent_id:
                                db.execute(
                                    text("UPDATE scheduled_triggers SET total_cost = COALESCE(total_cost, 0) + :cost, total_paid_templates = COALESCE(total_paid_templates, 0) + :paid WHERE id = :pid"),
                                    {"cost": cost_to_add, "paid": paid_increment, "pid": trigger.parent_id}
                                )
 
                    db.flush()
                    if trigger:
                        # Recalcular as estatísticas de contatos únicos
                        from services.triggers_service import reconcile_trigger_stats_logic
                        await reconcile_trigger_stats_logic(trigger.id, trigger.client_id, db)
                        if trigger.parent_id:
                            await reconcile_trigger_stats_logic(trigger.parent_id, trigger.client_id, db)
 
                    # Disparar webhook de memória para qualquer template entregue.
                    # A verificação de URL configurada fica no próprio serviço ai_memory,
                    # eliminando a dependência das flags is_bulk/publish_external_event.
                    if trigger_delivered:
                        target_cid = trigger.client_id if trigger else (int(message_record.var1) if (message_record and message_record.var1) else None)
                        if target_cid:
                            import services.ai_memory
                            from services.document_memory_service import resolve_document_details
                            doc_info = await resolve_document_details(trigger=trigger, message_record=message_record)
                            asyncio.create_task(services.ai_memory.notify_agent_memory_webhook(
                                client_id=target_cid,
                                phone=message_record.phone_number,
                                name=(trigger.contact_name if trigger else None) or message_record.contact_name or message_record.phone_number,
                                template_name=message_record.template_name or (trigger.template_name if trigger else None) or "Mensagem",
                                content=message_record.content or "",
                                trigger_id=trigger.id if trigger else None,
                                internal_contact_id=message_record.id,
                                media_url=doc_info.get("media_url"),
                                filename=doc_info.get("filename"),
                                document_content=doc_info.get("document_content")
                            ))
 
                    db.commit()
                    logger.info(f"✅ [STATUS_UPDATE] Msg {clean_id} atualizada para {status} (Trigger {trigger.id if trigger else 'None'})")
                    
                    # Publicar progresso de bulk via WebSocket em tempo real
                    if trigger:
                        trigger_to_notify = trigger
                        if trigger.parent_id:
                            parent_trigger = db.query(models.ScheduledTrigger).get(trigger.parent_id)
                            if parent_trigger and parent_trigger.is_bulk:
                                trigger_to_notify = parent_trigger
                                
                        if trigger_to_notify.is_bulk:
                            try:
                                db.refresh(trigger_to_notify)
                                if trigger_to_notify.status in ['completed', 'failed', 'cancelled', 'aborted', 'processed']:
                                    ws_queue_count = 0
                                else:
                                    # Calcular queue_count via SQL real (consistente com o modal de fila)
                                    try:
                                        from sqlalchemy import func as sqlfunc, select
                                        ttn_id = trigger_to_notify.id
                                        base_queue_q = db.query(models.MessageStatus).filter(
                                            models.MessageStatus.trigger_id == ttn_id,
                                            models.MessageStatus.status == 'sent',
                                            models.MessageStatus.delivered_counted == False,
                                            models.MessageStatus.read_counted == False
                                        )
                                        if trigger_to_notify.is_bulk:
                                            subq = base_queue_q.with_entities(
                                                sqlfunc.max(models.MessageStatus.id).label("max_id")
                                            ).group_by(models.MessageStatus.phone_number).subquery()
                                            ws_queue_count = db.query(models.MessageStatus).filter(
                                                models.MessageStatus.id.in_(select(subq.c.max_id))
                                            ).count()
                                        else:
                                            ws_queue_count = base_queue_q.count()
                                    except Exception:
                                        ws_queue_count = max(0, (trigger_to_notify.total_sent or 0) - (trigger_to_notify.total_delivered or 0) - (trigger_to_notify.total_failed or 0))
                                await wah.rabbitmq.publish_event("bulk_progress", {
                                    "trigger_id": trigger_to_notify.id,
                                    "status": trigger_to_notify.status,
                                    "sent": trigger_to_notify.total_sent or 0,
                                    "total_sent": trigger_to_notify.total_sent or 0,
                                    "failed": trigger_to_notify.total_failed or 0,
                                    "total_failed": trigger_to_notify.total_failed or 0,
                                    "total_contacts": trigger_to_notify.total_contacts or 0,
                                    "total": trigger_to_notify.total_contacts or 0,
                                    "delivered": trigger_to_notify.total_delivered or 0,
                                    "total_delivered": trigger_to_notify.total_delivered or 0,
                                    "read": trigger_to_notify.total_read or 0,
                                    "total_read": trigger_to_notify.total_read or 0,
                                    "interactions": trigger_to_notify.total_interactions or 0,
                                    "total_interactions": trigger_to_notify.total_interactions or 0,
                                    "blocked": trigger_to_notify.total_blocked or 0,
                                    "total_blocked": trigger_to_notify.total_blocked or 0,
                                    "cost": float(trigger_to_notify.total_cost) if trigger_to_notify.total_cost else 0.0,
                                    "total_cost": float(trigger_to_notify.total_cost) if trigger_to_notify.total_cost else 0.0,
                                    "total_paid_templates": trigger_to_notify.total_paid_templates or 0,
                                    "queue_count": ws_queue_count
                                })
                            except Exception as ws_err:
                                logger.error(f"⚠️ Erro ao publicar bulk_progress via WS: {ws_err}")
 
                    is_template_msg = message_record.message_type == 'TEMPLATE' or (message_record.template_name and str(message_record.template_name).strip())
                    if (trigger or is_template_msg) and status in ('delivered', 'read'):
                        from services.utils.phone_utils import normalize_phone
                        target_sync_p = (message_record.phone_number if message_record and message_record.phone_number else None) or (trigger.contact_phone if trigger and trigger.contact_phone else None) or recipient
                        sync_phone = normalize_phone(target_sync_p) or target_sync_p
                        asyncio.create_task(wah.handle_deferred_post_delivery(trigger.id if trigger else None, message_record.id, status, msg_id, sync_phone))
                        if trigger and trigger.status == 'paused_waiting_delivery':
                            # Cenário A: Gatilho de Template com Funil ZapVoice Pendente
                            if trigger.template_name is not None and trigger.funnel_id is not None:
                                child_exists = db.query(models.ScheduledTrigger).filter(
                                    models.ScheduledTrigger.parent_id == trigger.id
                                ).first()
                                
                                if not child_exists:
                                    logger.info(f"🚀 [FUNIL-ZAPVOICE] Confirmação de entrega recebida para o trigger pai #{trigger.id}. Criando trigger do Funil ZapVoice...")
                                    # Prioridade: usar dados do MessageStatus individual (contato real do bulk)
                                    # O trigger pai num bulk tem contact_phone/contact_name do trigger pai, não do contato individual
                                    individual_phone = message_record.phone_number if message_record else trigger.contact_phone
                                    individual_name = (getattr(message_record, 'contact_name', None) if message_record else None) or trigger.contact_name or individual_phone
                                    child_trigger = models.ScheduledTrigger(
                                        client_id=trigger.client_id,
                                        funnel_id=trigger.funnel_id,
                                        contact_phone=individual_phone,
                                        contact_name=individual_name,
                                        conversation_id=trigger.conversation_id,
                                        chatwoot_account_id=trigger.chatwoot_account_id,
                                        chatwoot_contact_id=trigger.chatwoot_contact_id,
                                        chatwoot_inbox_id=trigger.chatwoot_inbox_id,
                                        status='processing',
                                        scheduled_time=datetime.now(timezone.utc),
                                        is_bulk=False,
                                        parent_id=trigger.id,
                                        product_name="HIDDEN_CHILD",
                                        chatwoot_label=trigger.chatwoot_label,
                                        skip_block_check=True
                                    )
                                    db.add(child_trigger)
                                    db.commit()
                                    db.refresh(child_trigger)
                                    
                                    await wah.rabbitmq.publish("zapvoice_funnel_executions", {
                                        "trigger_id": child_trigger.id,
                                        "funnel_id": trigger.funnel_id,
                                        "conversation_id": child_trigger.conversation_id,
                                        "contact_phone": child_trigger.contact_phone,
                                        "chatwoot_contact_id": child_trigger.chatwoot_contact_id,
                                        "chatwoot_account_id": child_trigger.chatwoot_account_id,
                                        "chatwoot_inbox_id": child_trigger.chatwoot_inbox_id
                                    })
                                    logger.info(f"📤 [FUNIL-ZAPVOICE] Funil ZapVoice #{trigger.funnel_id} iniciado para {individual_phone} ({individual_name}) via trigger filho #{child_trigger.id}")
                                
                                trigger.status = 'completed'
                                db.commit()
                                
                            # Cenário B: Nó de Funil que estava pausado aguardando entrega
                            elif trigger.funnel_id is not None and trigger.current_node_id is not None:
                                logger.info(f"🔄 [RESUME] Mensagem entregue. Retomando Funil ZapVoice #{trigger.funnel_id} para {recipient}...")
                                
                                # Log de conclusão do nó atual
                                current_node = trigger.current_node_id
                                from core.engine.logging import log_node_execution
                                log_node_execution(db, trigger, current_node, 'completed', "Mensagem entregue.")
                                
                                # Registrar estabilização
                                target_time = (datetime.now(timezone.utc) + timedelta(seconds=10)).isoformat()
                                log_node_execution(db, trigger, "STABILIZATION", "processing", "Estabilizando...", {"target_time": target_time})
                                
                                # Buscar o próximo nó do grafo
                                funnel_obj = trigger.funnel
                                if funnel_obj and funnel_obj.steps:
                                    from core.engine.utils import get_next_node
                                    graph_data = funnel_obj.steps
                                    edges = graph_data.get("edges", [])
                                    next_node_id = get_next_node(current_node, edges)
                                    
                                    if next_node_id:
                                        trigger.current_node_id = next_node_id
                                        trigger.status = 'processing'
                                        db.commit()
                                        
                                        # Função auxiliar para retomar após 10s
                                        async def resume_funnel_after_delay(trigger_id, funnel_id, conversation_id, phone, delay=10):
                                            await asyncio.sleep(delay)
                                            db_res = wah.SessionLocal()
                                            try:
                                                t_res = db_res.query(models.ScheduledTrigger).get(trigger_id)
                                                if t_res and t_res.status == 'processing':
                                                    from core.engine.logging import log_node_execution
                                                    log_node_execution(db_res, t_res, "STABILIZATION", "completed", "Estabilização concluída.")
                                                    
                                                    await wah.rabbitmq.publish("zapvoice_funnel_executions", {
                                                        "trigger_id": trigger_id,
                                                        "funnel_id": funnel_id,
                                                        "conversation_id": conversation_id,
                                                        "contact_phone": phone
                                                    })
                                                    logger.info(f"📤 [RESUME] Funil ZapVoice {funnel_id} retomado no nó {next_node_id} para {phone}")
                                            except Exception as e_res:
                                                logger.error(f"❌ [RESUME] Erro ao retomar funil: {e_res}")
                                            finally:
                                                db_res.close()
                                        
                                        asyncio.create_task(resume_funnel_after_delay(
                                            trigger.id, funnel_obj.id, trigger.conversation_id, message_record.phone_number
                                        ))
                                    else:
                                        # Fim do funil
                                        trigger.status = 'completed'
                                        db.commit()
                                        logger.info(f"🏁 [RESUME] Fim do Funil ZapVoice alcançado para {recipient}")
                                else:
                                    trigger.status = 'completed'
                                    db.commit()
                                    
                            # Cenário C: Envio de template direto sem Funil associado (Logs de compatibilidade com testes)
                            else:
                                current_node = trigger.current_node_id or 'DELIVERY'
                                from core.engine.logging import log_node_execution
                                log_node_execution(db, trigger, current_node, 'completed', "Mensagem entregue.")
                                
                                target_time = (datetime.now(timezone.utc) + timedelta(seconds=10)).isoformat()
                                log_node_execution(db, trigger, "STABILIZATION", "processing", "Estabilizando...", {"target_time": target_time})
                                
                                trigger.status = 'completed'
                                db.commit()
                                logger.info(f"✅ [RESUME] Envio de template direto concluído para {recipient}")

        # --- SINCRONIZAÇÃO DE STATUS COM CHAT LOCAL (ChatMessage) ---
        if msg_id:
            try:
                chat_msg = db.query(models.ChatMessage).filter(
                    (models.ChatMessage.wa_message_id == clean_id) |
                    (models.ChatMessage.wa_message_id == msg_id) |
                    (models.ChatMessage.wa_message_id == f"wamid.{clean_id}")
                ).first()

                if chat_msg:
                    status_priority = {'sent': 1, 'delivered': 2, 'read': 3, 'failed': 0}
                    current_chat_status = getattr(chat_msg, 'status', None) or (chat_msg.meta_data.get('status') if chat_msg.meta_data else 'sent')
                    
                    if status_priority.get(status, 0) >= status_priority.get(current_chat_status, 0) or status == 'failed':
                        chat_msg.status = status
                        cur_meta = dict(chat_msg.meta_data or {})
                        cur_meta["status"] = status

                        meta_raw_ts = status_data.get("timestamp")
                        event_time = None
                        if meta_raw_ts:
                            try:
                                event_time = datetime.fromtimestamp(float(meta_raw_ts), tz=timezone.utc).isoformat()
                            except Exception:
                                event_time = datetime.now(timezone.utc).isoformat()
                        else:
                            event_time = datetime.now(timezone.utc).isoformat()

                        if status == 'read':
                            cur_meta["read_at"] = event_time
                            if "delivered_at" not in cur_meta:
                                cur_meta["delivered_at"] = event_time
                        elif status == 'delivered':
                            cur_meta["delivered_at"] = event_time
                        elif status == 'sent':
                            cur_meta["sent_at"] = event_time

                        if not cur_meta.get("sent_at") and chat_msg.timestamp:
                            cur_meta["sent_at"] = chat_msg.timestamp.isoformat()

                        from sqlalchemy.orm.attributes import flag_modified
                        chat_msg.meta_data = cur_meta
                        flag_modified(chat_msg, "meta_data")
                        db.commit()

                        # Obter client_id para WebSocket
                        chat_convo = chat_msg.conversation or db.query(models.ChatConversation).get(chat_msg.conversation_id)
                        c_id = chat_convo.client_id if chat_convo else None

                        payload_ws_status = {
                            "conversation_id": chat_msg.conversation_id,
                            "message_id": chat_msg.id,
                            "wa_message_id": chat_msg.wa_message_id,
                            "status": status,
                            "meta_data": chat_msg.meta_data,
                            "read_at": cur_meta.get("read_at"),
                            "delivered_at": cur_meta.get("delivered_at"),
                            "sent_at": cur_meta.get("sent_at"),
                            "client_id": c_id
                        }
                        await wah.rabbitmq.publish_event("message_status_updated", payload_ws_status)
                        logger.info(f"👁️ [CHAT_STATUS_SYNC] Status '{status}' sincronizado para ChatMessage #{chat_msg.id} (Convo: {chat_msg.conversation_id}, read_at: {cur_meta.get('read_at')})")
            except Exception as e_chat_status:
                logger.warning(f"⚠️ [CHAT_STATUS_SYNC] Erro ao sincronizar status com ChatMessage: {e_chat_status}")

