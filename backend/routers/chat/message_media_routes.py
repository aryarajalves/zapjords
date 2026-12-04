import re
import math
import httpx
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from jose import jwt

import models
from core.deps import get_db, get_current_user
from core.logger import setup_logger
from core.security import SECRET_KEY, ALGORITHM
from config_loader import get_setting
from .common import get_client_id, mark_conversation_read_for_user, mark_conversation_read_for_all, get_user_display_name

logger = setup_logger("ChatRouter.Messages.Media")

router = APIRouter()


def _get_wa_client(*args, **kwargs):
    import routers.chat.message_routes as mr
    return mr._get_whatsapp_client(*args, **kwargs)


async def _upload_media(*args, **kwargs):
    import routers.chat.message_routes as mr
    return await mr.upload_media_to_meta_from_url(*args, **kwargs)


@router.get("/chat/conversations/{conversation_id}/media-and-docs", summary="Listar mídias, links e documentos de uma conversa")
async def list_conversation_media(
    conversation_id: int,
    tab: Optional[str] = Query(None, description="Aba específica: media, docs, links ou notes"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    client_id: int = Depends(get_client_id),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    page = max(1, page) if isinstance(page, int) else 1
    limit = max(1, min(limit, 100)) if isinstance(limit, int) else 20
    tab = tab.strip().lower() if isinstance(tab, str) and tab.strip() else None

    convo = db.query(models.ChatConversation).filter(
        models.ChatConversation.id == conversation_id,
        models.ChatConversation.client_id == client_id
    ).first()
    if not convo:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")

    # Contagem agregada no SQL sem carregar todas as mensagens de texto em RAM
    counts_rows = db.query(
        models.ChatMessage.sender_type,
        func.count(models.ChatMessage.id)
    ).filter(
        models.ChatMessage.conversation_id == conversation_id
    ).group_by(models.ChatMessage.sender_type).all()

    user_msgs_count = 0
    agent_msgs_count = 0
    system_msgs_count = 0
    total_messages_count = 0
    for s_type, cnt in counts_rows:
        c_int = int(cnt or 0)
        total_messages_count += c_int
        if s_type == "contact":
            user_msgs_count += c_int
        elif s_type in ("user", "agent"):
            agent_msgs_count += c_int
        elif s_type == "system":
            system_msgs_count += c_int

    candidate_messages = db.query(models.ChatMessage).filter(
        models.ChatMessage.conversation_id == conversation_id,
        or_(
            models.ChatMessage.media_url.isnot(None),
            models.ChatMessage.message_type.in_(["image", "video", "audio", "document", "ptt", "note", "private_note", "internal_note", "template"]),
            models.ChatMessage.content.ilike("%http%"),
            models.ChatMessage.content.ilike("%www.%"),
            models.ChatMessage.content.ilike("%Nota:%"),
            models.ChatMessage.content.ilike("%Anotação Privada:%"),
        )
    ).order_by(models.ChatMessage.timestamp.desc(), models.ChatMessage.id.desc()).yield_per(500)

    media_items = []
    doc_items = []
    link_items = []
    note_items = []

    template_cache_map = {}
    url_pattern = re.compile(r'https?://[^\s<>"]+|www\.[^\s<>"]+')
    pending_doc_lookups = []

    for m in candidate_messages:
        msg_time = m.timestamp.isoformat() if m.timestamp else None
        m_type = m.message_type or "text"

        if m.sender_type == "system" and m.content and ("Anotação Privada:" in m.content or "Nota:" in m.content):
            clean_text = m.content
            if "🔒 Anotação Privada: " in clean_text:
                clean_text = clean_text.split("🔒 Anotação Privada: ", 1)[1]
            elif "🔒 Anotação Privada:" in clean_text:
                clean_text = clean_text.split("🔒 Anotação Privada:", 1)[1]
            elif "🔒 Nota: " in clean_text:
                clean_text = clean_text.split("🔒 Nota: ", 1)[1]
            elif "Anotação Privada: " in clean_text:
                clean_text = clean_text.split("Anotação Privada: ", 1)[1]

            note_items.append({
                "id": m.id,
                "message_id": m.id,
                "content": clean_text.strip(),
                "raw_content": m.content,
                "timestamp": msg_time,
                "user_id": m.user_id,
                "sender_type": m.sender_type
            })
            continue

        media_url = m.media_url
        detected_type = m_type

        hdr = m.meta_data.get("header") if isinstance(m.meta_data, dict) else None
        hdr_format = hdr.get("format") if isinstance(hdr, dict) else None

        if not media_url and isinstance(hdr, dict):
            media_url = hdr.get("media_url") or hdr.get("url")

        if m_type == "template" or (isinstance(m.meta_data, dict) and m.meta_data.get("is_template")):
            if not media_url and isinstance(m.meta_data, dict) and m.meta_data.get("template_name"):
                tmpl_name = m.meta_data.get("template_name")
                if tmpl_name not in template_cache_map:
                    tmpl_obj = db.query(models.WhatsAppTemplateCache).filter(
                        models.WhatsAppTemplateCache.client_id == client_id,
                        models.WhatsAppTemplateCache.name == tmpl_name
                    ).first()
                    template_cache_map[tmpl_name] = tmpl_obj
                else:
                    tmpl_obj = template_cache_map[tmpl_name]

                if tmpl_obj and isinstance(tmpl_obj.components, list):
                    for comp in tmpl_obj.components:
                        if isinstance(comp, dict) and comp.get("type") == "HEADER":
                            hdr_format = hdr_format or comp.get("format")
                            ex = comp.get("example")
                            if isinstance(ex, dict) and ex.get("header_handle") and len(ex["header_handle"]) > 0:
                                media_url = ex["header_handle"][0]
                            elif comp.get("media_url"):
                                media_url = comp.get("media_url")
                            break

            if hdr_format:
                hdr_fmt_lower = str(hdr_format).lower()
                if hdr_fmt_lower in ["image", "video", "document", "audio"]:
                    detected_type = hdr_fmt_lower

        if media_url and detected_type in ["template", "text", None, ""]:
            clean_url = media_url.split("?")[0].lower()
            if any(clean_url.endswith(ext) for ext in [".mp4", ".mov", ".webm", ".m4v", ".mkv", ".avi"]):
                detected_type = "video"
            elif any(clean_url.endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp"]):
                detected_type = "image"
            elif any(clean_url.endswith(ext) for ext in [".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv"]):
                detected_type = "document"
            elif any(clean_url.endswith(ext) for ext in [".mp3", ".ogg", ".wav", ".m4a", ".aac", ".opus"]):
                detected_type = "audio"

        if media_url:
            resolved_doc_filename = m.meta_data.get("filename") if isinstance(m.meta_data, dict) else None
            url_base = media_url.split("/")[-1].split("?")[0]
            item_data = {
                "id": m.id,
                "message_id": m.id,
                "type": detected_type,
                "url": media_url,
                "timestamp": msg_time,
                "caption": m.content,
                "filename": resolved_doc_filename,
                "sender_type": m.sender_type
            }
            if detected_type == "document":
                if not resolved_doc_filename:
                    pending_doc_lookups.append((item_data, media_url, url_base))
                doc_items.append(item_data)
            else:
                media_items.append(item_data)

        if m.content:
            found_urls = url_pattern.findall(m.content)
            for raw_url in found_urls:
                full_url = raw_url if raw_url.startswith("http") else f"https://{raw_url}"
                link_items.append({
                    "id": f"{m.id}-{len(link_items)}",
                    "message_id": m.id,
                    "url": full_url,
                    "preview_text": m.content,
                    "timestamp": msg_time,
                    "sender_type": m.sender_type
                })

    total_media = len(media_items)
    total_docs = len(doc_items)
    total_links = len(link_items)
    total_notes = len(note_items)

    start_idx = (page - 1) * limit
    end_idx = start_idx + limit

    if tab == "media":
        media_items = media_items[start_idx:end_idx]
        doc_items, link_items, note_items = [], [], []
        tab_total = total_media
    elif tab == "docs":
        doc_items = doc_items[start_idx:end_idx]
        media_items, link_items, note_items = [], [], []
        tab_total = total_docs
    elif tab == "links":
        link_items = link_items[start_idx:end_idx]
        media_items, doc_items, note_items = [], [], []
        tab_total = total_links
    elif tab == "notes":
        note_items = note_items[start_idx:end_idx]
        media_items, doc_items, link_items = [], [], []
        tab_total = total_notes
    else:
        media_items = media_items[start_idx:end_idx]
        doc_items = doc_items[start_idx:end_idx]
        link_items = link_items[start_idx:end_idx]
        note_items = note_items[start_idx:end_idx]
        tab_total = max(total_media, total_docs, total_links, total_notes)

    # Resolver nomes de documentos apenas para os itens retornados na página (1 única query batch)
    visible_doc_ids = {id(d) for d in doc_items}
    visible_lookups = [(item, u, ub) for (item, u, ub) in pending_doc_lookups if id(item) in visible_doc_ids]
    if visible_lookups:
        lookup_urls = list({u for _, u, _ in visible_lookups if u})
        lookup_bases = list({ub for _, _, ub in visible_lookups if ub})
        up_docs = db.query(models.UploadedMedia).filter(
            models.UploadedMedia.client_id == client_id,
            or_(
                models.UploadedMedia.url.in_(lookup_urls),
                models.UploadedMedia.unique_name.in_(lookup_bases),
            )
        ).all()
        by_url = {u.url: u.filename for u in up_docs if u.url and u.filename}
        by_base = {u.unique_name: u.filename for u in up_docs if u.unique_name and u.filename}
        for item, u, ub in visible_lookups:
            item["filename"] = by_url.get(u) or by_base.get(ub) or ub

    total_pages = max(1, math.ceil(tab_total / limit)) if limit else 1

    return {
        "total_media": total_media,
        "total_docs": total_docs,
        "total_links": total_links,
        "total_notes": total_notes,
        "total_all": total_media + total_docs + total_links + total_notes,
        "user_messages_count": user_msgs_count,
        "agent_messages_count": agent_msgs_count,
        "system_messages_count": system_msgs_count,
        "total_messages": total_messages_count,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "media": media_items,
        "docs": doc_items,
        "links": link_items,
        "notes": note_items
    }


@router.get("/chat/media/{media_id}")
async def proxy_whatsapp_media(
    media_id: str,
    client_id: int,
    token: Optional[str] = None,
    db: Session = Depends(get_db)
):
    if not token:
        raise HTTPException(status_code=401, detail="Token de autenticação não fornecido.")

    is_valid = False
    if token.startswith("zv_live_"):
        # Validação centralizada (ativa, não expirada) + a chave só acessa mídia do próprio cliente
        from core.api_key_auth import validar_api_key, ApiKeyInvalida
        try:
            api_key_entry = validar_api_key(db, token, contexto="rest")
            if api_key_entry.client_id == client_id:
                is_valid = True
        except ApiKeyInvalida:
            is_valid = False
    elif token.startswith("mcpdl."):
        # Link assinado gerado pelo servidor MCP: vale só para esta mídia, esta empresa e por tempo limitado
        from services.mcp_servidor.links_midia import validar_token_download
        is_valid = validar_token_download(token, media_id, client_id)
    else:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            email = payload.get("sub")
            if email:
                is_valid = True
        except Exception:
            pass

    if not is_valid:
        raise HTTPException(status_code=401, detail="Token ou Chave de API inválida.")

    wa_token = get_setting("WA_ACCESS_TOKEN", "", client_id=client_id)
    if not wa_token:
        raise HTTPException(status_code=400, detail="WhatsApp Access Token não configurado.")

    async with httpx.AsyncClient() as client:
        meta_url = f"https://graph.facebook.com/v25.0/{media_id}"
        headers = {"Authorization": f"Bearer {wa_token}"}
        try:
            res = await client.get(meta_url, headers=headers)
            if res.status_code != 200:
                logger.error(f"❌ Erro na Meta API de mídia ({res.status_code}): {res.text}")
                raise HTTPException(status_code=res.status_code, detail="Erro ao obter metadados da mídia na Meta.")
            data = res.json()
            download_url = data.get("url")
            mime_type = data.get("mime_type", "application/octet-stream")

            if not download_url:
                raise HTTPException(status_code=404, detail="URL de download não encontrada.")

            media_res = await client.get(download_url, headers=headers)
            if media_res.status_code != 200:
                raise HTTPException(status_code=media_res.status_code, detail="Erro ao baixar mídia da Meta.")

            return StreamingResponse(
                content=media_res.iter_bytes(),
                media_type=mime_type
            )
        except Exception as e:
            logger.error(f"Erro no proxy de mídia: {e}")
            raise HTTPException(status_code=500, detail=str(e))


@router.post("/chat/conversations/{conversation_id}/media")
async def send_chat_media_message(
    conversation_id: int,
    payload: dict,
    client_id: int = Depends(get_client_id),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    convo = db.query(models.ChatConversation).filter(
        models.ChatConversation.id == conversation_id,
        models.ChatConversation.client_id == client_id
    ).first()
    if not convo:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")

    if convo.last_contact_message_at:
        last_msg_time = convo.last_contact_message_at
        if last_msg_time.tzinfo is None:
            last_msg_time = last_msg_time.replace(tzinfo=timezone.utc)
        now_utc = datetime.now(timezone.utc)
        diff = now_utc - last_msg_time
        if diff.total_seconds() > 24 * 3600:
            raise HTTPException(
                status_code=403,
                detail="Janela de 24 horas expirada. A API oficial do WhatsApp só permite enviar mensagens livres caso o cliente tenha interagido nas últimas 24 horas."
            )
    else:
        raise HTTPException(
            status_code=403,
            detail="Nenhuma mensagem recebida deste cliente. A janela de 24 horas precisa ser iniciada por uma mensagem de entrada do cliente."
        )

    media_url = payload.get("media_url")
    m_type = payload.get("message_type")
    caption = payload.get("caption", "")
    raw_filename = (payload.get("filename") or "").strip()
    quoted_wa_message_id = payload.get("quoted_wa_message_id")
    if not media_url or not m_type:
        raise HTTPException(status_code=400, detail="Mídia URL e Tipo de Mensagem são obrigatórios.")

    url_basename = media_url.split("/")[-1].split("?")[0] if "/" in media_url else ""
    if not raw_filename and url_basename:
        try:
            up_rec = db.query(models.UploadedMedia).filter(
                models.UploadedMedia.client_id == client_id,
                (models.UploadedMedia.url == media_url) | (models.UploadedMedia.unique_name == url_basename)
            ).first()
            if up_rec and up_rec.filename:
                raw_filename = up_rec.filename
        except Exception as e_up_lookup:
            logger.warning(f"⚠️ Erro ao buscar filename original em UploadedMedia: {e_up_lookup}")

    doc_filename = raw_filename or url_basename or "documento"

    wa_client = _get_wa_client(client_id=client_id)

    meta_media_id = None
    if m_type in ["image", "video", "document"]:
        meta_media_id = await _upload_media(wa_client, media_url, m_type)
        if meta_media_id is None:
            LIMIT_LABELS = {"image": "5 MB", "video": "16 MB", "document": "100 MB"}
            limit_label = LIMIT_LABELS.get(m_type, "16 MB")
            logger.error(f"❌ [CHAT_MEDIA] Falha no upload para Meta (arquivo muito grande ou erro de API) | tipo: {m_type}")
            raise HTTPException(
                status_code=400,
                detail=f"Não foi possível enviar a mídia. O arquivo pode ser muito grande para o WhatsApp (limite: {limit_label}) ou houve um erro na API da Meta."
            )

    try:
        if m_type == "image":
            if meta_media_id:
                json_payload = {
                    "messaging_product": "whatsapp",
                    "recipient_type": "individual",
                    "to": ''.join(filter(str.isdigit, convo.phone)),
                    "type": "image",
                    "image": {"id": meta_media_id, "caption": caption}
                }
                if quoted_wa_message_id:
                    json_payload["context"] = {"message_id": quoted_wa_message_id}
                response = await wa_client._meta_request("POST", "messages", json=json_payload)
            else:
                response = await wa_client.send_image_official(convo.phone, media_url, caption=caption)
        elif m_type == "video":
            if meta_media_id:
                json_payload = {
                    "messaging_product": "whatsapp",
                    "recipient_type": "individual",
                    "to": ''.join(filter(str.isdigit, convo.phone)),
                    "type": "video",
                    "video": {"id": meta_media_id, "caption": caption}
                }
                if quoted_wa_message_id:
                    json_payload["context"] = {"message_id": quoted_wa_message_id}
                response = await wa_client._meta_request("POST", "messages", json=json_payload)
            else:
                response = await wa_client.send_video_official(convo.phone, media_url, caption=caption)
        elif m_type in ["audio", "voice"]:
            response = await wa_client.send_audio_official(convo.phone, media_url)
        elif m_type == "document":
            if meta_media_id:
                json_payload = {
                    "messaging_product": "whatsapp",
                    "recipient_type": "individual",
                    "to": ''.join(filter(str.isdigit, convo.phone)),
                    "type": "document",
                    "document": {"id": meta_media_id, "caption": caption, "filename": doc_filename}
                }
                if quoted_wa_message_id:
                    json_payload["context"] = {"message_id": quoted_wa_message_id}
                response = await wa_client._meta_request("POST", "messages", json=json_payload)
            else:
                response = await wa_client.send_document_official(convo.phone, media_url, caption=caption, filename=doc_filename)
        else:
            raise HTTPException(status_code=400, detail=f"Tipo de mídia não suportado: {m_type}")

        if isinstance(response, dict) and response.get("error"):
            logger.error(f"❌ Erro de envio de WhatsApp: {response}")
            raise HTTPException(status_code=400, detail=response.get("detail") or "Erro ao enviar mídia pelo WhatsApp.")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Falha ao chamar a API do WhatsApp para mídia: {e}")
        raise HTTPException(status_code=500, detail=f"Erro de comunicação com o WhatsApp: {str(e)}")

    wa_msg_id = None
    if isinstance(response, dict) and "messages" in response:
        wa_msg_id = response["messages"][0].get("id")

    if m_type == "image":
        content_text = f"📷 {caption}" if caption else "📷 Imagem enviada"
    elif m_type == "video":
        content_text = f"🎬 {caption}" if caption else "🎬 Vídeo enviado"
    elif m_type in ["audio", "voice"]:
        content_text = f"🎵 {caption}" if caption else "🎵 Áudio enviado"
    else:
        content_text = caption if caption else "📄 Documento enviado"

    msg_meta_data = {"filename": doc_filename} if m_type == "document" else ({"filename": raw_filename} if raw_filename else None)

    new_message = models.ChatMessage(
        conversation_id=convo.id,
        sender_type="user",
        user_id=current_user.id,
        message_type=m_type,
        content=content_text,
        media_url=media_url,
        wa_message_id=wa_msg_id,
        quoted_message_id=quoted_wa_message_id,
        meta_data=msg_meta_data
    )
    db.add(new_message)

    convo.last_message_content = f"📄 {caption}" if (m_type == "document" and caption) else content_text
    mark_conversation_read_for_all(convo)
    convo.last_message_at = datetime.now(timezone.utc)
    db.commit()

    sender_name = get_user_display_name(current_user)

    try:
        from rabbitmq_client import rabbitmq
        payload_ws = {
            "id": new_message.id,
            "conversation_id": new_message.conversation_id,
            "sender_type": new_message.sender_type,
            "user_id": new_message.user_id,
            "sender_name": sender_name,
            "message_type": new_message.message_type,
            "content": new_message.content,
            "media_url": new_message.media_url,
            "meta_data": new_message.meta_data,
            "timestamp": new_message.timestamp.isoformat() if new_message.timestamp else datetime.now().isoformat(),
            "wa_message_id": new_message.wa_message_id,
            "status": "sent",
            "client_id": client_id
        }
        await rabbitmq.publish_event("new_message", payload_ws)

        try:
            await rabbitmq.publish_event("conversation_updated", {
                "id": convo.id,
                "client_id": client_id,
                "unread_count": 0,
                "user_read_states": {},
                "last_message_content": convo.last_message_content,
                "last_message_at": convo.last_message_at.isoformat() if convo.last_message_at else None
            })
        except Exception as e_up:
            logger.error(f"Erro no broadcast de conversation_updated na mídia: {e_up}")
    except Exception as e_ws:
        logger.error(f"Erro no broadcast de mídia enviada: {e_ws}")

    return {
        "id": new_message.id,
        "conversation_id": new_message.conversation_id,
        "sender_type": new_message.sender_type,
        "user_id": new_message.user_id,
        "sender_name": sender_name,
        "message_type": new_message.message_type,
        "content": new_message.content,
        "media_url": new_message.media_url,
        "meta_data": new_message.meta_data,
        "timestamp": new_message.timestamp.isoformat() if new_message.timestamp else datetime.now().isoformat(),
        "wa_message_id": new_message.wa_message_id,
        "status": "sent",
        "quoted_message_id": new_message.quoted_message_id
    }
