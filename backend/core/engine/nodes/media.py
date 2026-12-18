import asyncio
from datetime import datetime, timezone, timedelta
import models
from core.logger import setup_logger
from ..utils import validate_media_url, apply_vars
from ..logging import log_node_execution
from ..events import publish_node_external_event
from ..business_hours import is_within_business_hours, get_next_business_hour_start

logger = setup_logger("FunnelEngine.Nodes.Media")

async def handle_media_node(db, trigger, node, chatwoot, conversation_id, contact_phone, apply_vars_func, funnel, chatwoot_contact_id=None):
    data = node.get("data", {})
    current_node_id = node["id"]
    
    if data.get("onlyBusinessHours") and not is_within_business_hours(funnel):
        trigger.status = 'queued'
        trigger.scheduled_time = get_next_business_hour_start(funnel)
        trigger.current_node_id = current_node_id
        db.commit()
        return "stop"

    from storage import storage
    raw_file_url = data.get("mediaUrl") or data.get("url") or ""
    file_url = apply_vars_func(raw_file_url) if raw_file_url else ""

    # Se o nó de mídia do funil solicitar o PDF da Bússola (via variável ou chave automática) e ainda não existir
    p_data = dict(trigger.processed_data or {}) if getattr(trigger, "processed_data", None) else {}
    if raw_file_url in ("{{bussola_pdf_url}}", "bussola_pdf_auto") or "{{bussola_pdf_url}}" in file_url:
        if not p_data.get("bussola_pdf_url"):
            b_msg = p_data.get("mensagem")
            if b_msg:
                try:
                    from services.bussola_pdf_service import generate_and_upload_bussola_pdf
                    l_name = trigger.contact_name or p_data.get("name") or "Consulente"
                    b_date = p_data.get("nascimento_completo") or p_data.get("nascimento_data") or ""
                    pdf_url, disp_fn = generate_and_upload_bussola_pdf(lead_name=l_name, birth_date=b_date, message_text=b_msg)
                    p_data["bussola_pdf_url"] = pdf_url
                    p_data["bussola_pdf_filename"] = disp_fn
                    trigger.processed_data = p_data
                    db.commit()
                    file_url = pdf_url
                except Exception as e_pdf:
                    logger.error(f"Erro ao gerar PDF da Bússola no nó de mídia do funil: {e_pdf}")
        else:
            file_url = p_data.get("bussola_pdf_url")

    if file_url:
        file_url = storage.get_public_url(file_url)
    
    media_type = data.get("mediaType", "image")
    caption = data.get("caption", "")
    raw_filename = data.get("fileName") or p_data.get("bussola_pdf_filename") or ""
    if file_url:
        import re
        uuid_file_re = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.[a-z0-9]+$', re.IGNORECASE)
        if not raw_filename or raw_filename == "documento" or uuid_file_re.match(str(raw_filename).strip()):
            try:
                url_base = file_url.split("/")[-1].split("?")[0]
                up_rec = db.query(models.UploadedMedia).filter(
                    models.UploadedMedia.client_id == trigger.client_id,
                    (models.UploadedMedia.url == file_url) | (models.UploadedMedia.unique_name == url_base)
                ).first()
                if up_rec and up_rec.filename:
                    raw_filename = up_rec.filename
            except Exception as e_up_fn:
                logger.warning(f"⚠️ Erro ao resolver nome original em UploadedMedia para nó de mídia: {e_up_fn}")
    raw_filename = raw_filename or "documento"
    resolved_filename = apply_vars_func(raw_filename)
    
    if not file_url: return "continue"

    is_valid, err_msg = await validate_media_url(file_url)
    if not is_valid:
        trigger.status = 'failed'
        trigger.failure_reason = err_msg
        db.commit()
        log_node_execution(db, trigger, current_node_id, "failed", err_msg)
        return "abort"

    caption_processed = apply_vars_func(caption)
    log_node_execution(db, trigger, current_node_id, "processing", "📁 Processando Mídia...")
    log_node_execution(db, trigger, current_node_id, "started", None, {
        "media_type": media_type, "media_url": file_url, "media_file": resolved_filename, "caption": caption_processed
    })
    
    # Envio sempre via Meta Direto (Chatwoot foi desativado)
    res = None
    if media_type == "image":
        res = await chatwoot.send_image_official(contact_phone, file_url, caption=caption_processed)
    elif media_type == "video":
        res = await chatwoot.send_video_official(contact_phone, file_url, caption=caption_processed)
    elif media_type == "audio":
        res = await chatwoot.send_audio_official(contact_phone, file_url)
    elif media_type in ["document", "file"]:
        res = await chatwoot.send_document_official(contact_phone, file_url, caption=caption_processed, filename=resolved_filename)
    else:
        logger.warning(f"⚠️ Tipo de mídia '{media_type}' não suportado no envio oficial direto.")
        return "continue"

    if res and not res.get("error"):
        msg_id = res.get("messages", [{}])[0].get("id", "direct_meta")
        
        # Criar o MessageStatus imediatamente para que os webhooks de status possam localizá-lo e atualizá-lo
        msg_id_clean = str(msg_id).replace("wamid.", "")
        db.add(models.MessageStatus(
            trigger_id=trigger.id, message_id=msg_id_clean, phone_number=contact_phone,
            status='sent', message_type='FREE_MESSAGE', content=f"[{media_type.capitalize()}: {file_url}]",
            publish_external_event=data.get("publishExternalEvent", False)
        ))
        db.commit()

        # --- SINCRONIZAR COM O CHAT LOCAL ---
        try:
            from core.engine.sync_utils import sync_message_to_local_chat
            await sync_message_to_local_chat(
                db=db,
                client_id=trigger.client_id,
                phone=contact_phone,
                contact_name=trigger.contact_name,
                content=caption_processed,
                message_type=media_type,
                media_url=file_url,
                wa_message_id=msg_id_clean,
                meta_data={"filename": resolved_filename} if media_type in ["document", "file"] else None
            )
        except Exception as e_local:
            logger.error(f"❌ [CHAT-LOCAL] Erro ao sincronizar mídia localmente (Meta path): {e_local}")

        if not getattr(trigger, 'is_interaction', False): await asyncio.sleep(10)
    else:
        trigger.status = 'failed'
        trigger.failure_reason = f"Meta API (Media): {res.get('error') if res else 'Unknown'}"
        db.commit()
        return "abort"

    await publish_node_external_event(db, trigger, data, f"[{media_type.capitalize()}: {file_url}] {caption_processed}", contact_phone, node_id=current_node_id, event_type=f"funnel_{media_type}_sent")
    log_node_execution(db, trigger, current_node_id, "completed", "Mídia enviada e sincronizada.")
    return {"status": "continue", "conversation_id": conversation_id}
