import random
from core.logger import setup_logger
import asyncio
from datetime import datetime, timezone, timedelta
import models
from ..utils import BRAZIL_TZ, apply_vars
from ..logging import log_node_execution
from ..events import publish_node_external_event
from ..business_hours import is_within_business_hours, get_next_business_hour_start

logger = setup_logger("FunnelEngine.Nodes.Message")

async def handle_message_node(db, trigger, node, chatwoot, conversation_id, contact_phone, apply_vars_func, funnel):
    data = node.get("data", {})
    current_node_id = node["id"]
    
    # Horário Comercial
    if data.get("onlyBusinessHours"):
        if not is_within_business_hours(funnel):
            next_run = get_next_business_hour_start(funnel)
            trigger.status = 'queued'
            trigger.scheduled_time = next_run
            trigger.current_node_id = current_node_id
            db.commit()
            return "stop"

    content = data.get("content", "")
    variations = data.get("variations", [])
    options = [content] if content else []
    options.extend([v for v in variations if v.strip()])
    
    if not options:
        logger.warning(f"⚠️ Message Node {current_node_id} vazio.")
        return "continue"

    log_node_execution(db, trigger, current_node_id, "processing", "📩 Enviando mensagem...")
    final_content = apply_vars_func(random.choice(options))
    log_node_execution(db, trigger, current_node_id, "started", None, {
        "content": final_content,
        "conversation_id": str(conversation_id) if conversation_id else None,
        "account_id": str(trigger.chatwoot_account_id) if trigger.chatwoot_account_id else None,
    })
    db.refresh(trigger)

    # Envio sempre via Meta Direto (Chatwoot foi desativado)
    buttons = [b.strip() for b in data.get("buttons", []) if b.strip()]
    if buttons:
        logger.info(f"📤 [MSG-NODE] Enviando interativo com botões para {contact_phone} (trigger={trigger.id})")
        res = await chatwoot.send_interactive_buttons(contact_phone, final_content, buttons)
        logger.info(f"📨 [MSG-NODE] Resposta Meta (botões) para {contact_phone}: {str(res)[:300]}")
        if res and not res.get("error"):
            msg_id = res.get("messages", [{}])[0].get("id", "direct_meta")
            msg_id_clean = str(msg_id).replace("wamid.", "")
            
            db.add(models.MessageStatus(
                trigger_id=trigger.id,
                message_id=msg_id_clean,
                phone_number=contact_phone,
                status='sent',
                message_type='FREE_MESSAGE',
                content=final_content,
                publish_external_event=data.get("publishExternalEvent", False)
            ))
            trigger.total_sent = (trigger.total_sent or 0) + 1

            trigger.status = 'suspended'
            trigger.current_node_id = current_node_id
            db.commit()
            
            await publish_node_external_event(db, trigger, data, final_content, contact_phone, node_id=current_node_id)
            log_node_execution(db, trigger, current_node_id, "suspended", "Mensagem com botões enviada (Meta Direto). Funil suspenso.")
            return "stop"
        else:
            trigger.status = 'failed'
            trigger.failure_reason = f"Meta API: {res.get('error') if res else 'Unknown'}"
            db.commit()
            return "abort"
    else:
        logger.info(f"📤 [MSG-NODE] Enviando via Meta Direto para {contact_phone} (trigger={trigger.id})")
        res = await chatwoot.send_text_official(contact_phone, final_content)
        logger.info(f"📨 [MSG-NODE] Resposta Meta para {contact_phone}: {str(res)[:300]}")
        if not getattr(trigger, 'is_interaction', False):
            await asyncio.sleep(10)

        if res and not res.get("error"):
            msg_id = res.get("messages", [{}])[0].get("id", "direct_meta")
        else:
            trigger.status = 'failed'
            trigger.failure_reason = f"Meta API: {res.get('error') if res else 'Unknown'}"
            db.commit()
            return "abort"

    if msg_id:
        msg_id_clean = str(msg_id).replace("wamid.", "")
        existing_ms = db.query(models.MessageStatus).filter_by(message_id=msg_id_clean).first()
        if not existing_ms:
            db.add(models.MessageStatus(
                trigger_id=trigger.id,
                message_id=msg_id_clean,
                phone_number=contact_phone,
                status='sent',
                message_type='FREE_MESSAGE',
                content=final_content,
                publish_external_event=data.get("publishExternalEvent", False)
            ))
            trigger.total_sent = (trigger.total_sent or 0) + 1
            db.commit()

        # --- SINCRONIZAR COM O CHAT LOCAL ---
        try:
            from core.engine.sync_utils import sync_message_to_local_chat
            buttons = [b.strip() for b in data.get("buttons", []) if b.strip()]
            formatted_text = final_content
            if buttons:
                formatted_text += "\n\n🔘 [Botões]: " + ", ".join([f"[{b}]" for b in buttons])
            
            await sync_message_to_local_chat(
                db=db,
                client_id=trigger.client_id,
                phone=contact_phone,
                contact_name=trigger.contact_name,
                content=formatted_text,
                message_type="text",
                wa_message_id=msg_id_clean
            )
        except Exception as e_local:
            logger.error(f"❌ [CHAT-LOCAL] Erro ao sincronizar mensagem local no final do nó: {e_local}")

    await publish_node_external_event(db, trigger, data, final_content, contact_phone, node_id=current_node_id)
    log_node_execution(db, trigger, current_node_id, "completed", "Mensagem enviada e sincronizada.", {"content": final_content})
    return {"status": "continue", "conversation_id": conversation_id}
