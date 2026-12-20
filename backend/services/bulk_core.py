import asyncio
from datetime import datetime, timezone, timedelta
import zoneinfo
from core.logger import setup_logger
from services.utils.bulk_helpers import render_template_body, sanitize_template_components

logger = setup_logger(__name__)
BRAZIL_TZ = zoneinfo.ZoneInfo("America/Sao_Paulo")
_BULK_DB_SEMAPHORE = asyncio.Semaphore(5)


def _extract_header_media(components: list):
    """Extrai (media_type, media_url) do componente header de um template, ou None."""
    for comp in components or []:
        if str(comp.get("type", "")).lower() == "header":
            for param in comp.get("parameters", []):
                for media_type in ["video", "image", "document"]:
                    if param.get("type") == media_type:
                        media_data = param.get(media_type, {})
                        url = media_data.get("link") or media_data.get("url")
                        if url:
                            return (media_type, url)
    return None


async def send_smart_message(
    chatwoot,
    phone: str,
    trigger_id: int,
    template_name: str,
    language: str,
    components: list = None,
    direct_message: str = None,
    direct_message_params: dict = None,
    last_interaction: datetime = None,
    template_body_cache: str = None,
    template_btn_info: dict = None,
    contact_name: str = None,
    chatwoot_label: list = None,
    contact_labels: list = None,
    conversation_id: int = None,
    contact_vars: dict = None,
    is_bulk: bool = None
):
    try:
        effective_components = components
        clean_components = sanitize_template_components(
            effective_components or [],
            contact_name=contact_name,
            contact_phone=phone,
            contact_vars=contact_vars,
            template_body=template_body_cache
        )

        # Se o cliente ou sistema estiver em modo simulação (ou se for teste de estresse),
        # simula envio imediato e também uma taxa controlada de erros síncronos da Meta para exercitar o fluxo de falha (else)
        if getattr(chatwoot, "simulate", False) is True:
            import random
            sync_err_rate = float(getattr(chatwoot, "simulate_sync_error_rate", 0.0) or 0.0)
            if sync_err_rate > 0 and random.random() < sync_err_rate:
                simulated_sync_errors = (
                    "(#131026) Message undeliverable",
                    "(#131049) This message was not delivered to maintain healthy ecosystem engagement",
                    "(#131000) Something went wrong",
                )
                chosen_err = random.choice(simulated_sync_errors)
                logger.info(f"🤖 [MOCK Smart Send] Falha síncrona simulada para {phone}: {chosen_err}")
                return {"error": True, "detail": chosen_err, "type": "TEMPLATE", "success": False}

            sim_id = f"wamid.HBgL{phone}{random.randint(100000, 999999)}"
            logger.info(f"🤖 [MOCK Smart Send] Disparo simulado para {phone} (ID: {sim_id})")
            return {"result": {"messages": [{"id": sim_id}]}, "type": "TEMPLATE", "success": True}

        # 0. Verificação Global de 24h (Bloqueio Total do Template/Conteúdo nas últimas 24h)
        c_id_raw = getattr(chatwoot, "client_id", None)
        c_id = int(c_id_raw) if isinstance(c_id_raw, (int, float)) else None
        if template_name and c_id:
            from database import SessionLocal
            from services.template_history_service import (
                format_skip_24h_reason,
                get_last_template_sent_at,
                is_template_sent_in_last_24h,
                record_template_dispatch,
            )
            async with _BULK_DB_SEMAPHORE:
                with SessionLocal() as db_chk:
                    if is_template_sent_in_last_24h(db_chk, c_id, phone, template_name):
                        last_sent_at = get_last_template_sent_at(db_chk, c_id, phone, template_name)
                        skip_reason = format_skip_24h_reason(last_sent_at)
                        logger.info(f"⏭️ [24h Check] Ignorado para {phone}: {skip_reason}.")
                        return {
                            "error": True,
                            "detail": f"Pulado: {skip_reason}",
                            "skip_reason": skip_reason,
                            "skipped_24h": True,
                            "success": False,
                        }

        # 1. Verificação Local da Janela 24h
        can_use_smart_send = True
        if template_btn_info and template_btn_info.get("has_special_buttons"):
            can_use_smart_send = False
            logger.info(f"⏭️ [Smart Send] Ignorado para {phone}: Template contém botões de URL/Link.")

        if can_use_smart_send and last_interaction and (direct_message or template_body_cache):
            if last_interaction.tzinfo is None:
                last_interaction = last_interaction.replace(tzinfo=timezone.utc)

            now = datetime.now(timezone.utc)
            diff = now - last_interaction
            safety_limit = timedelta(hours=23, minutes=59)

            if diff < safety_limit:
                logger.info(f"🟢 [Smart Send] Janela ABERTA para {phone} (Última: {diff.total_seconds()/3600:.2f}h atrás).")

                free_text = render_template_body(direct_message, clean_components, contact_name=contact_name) if direct_message else None

                if not free_text and template_body_cache:
                    try:
                        free_text = render_template_body(template_body_cache, clean_components, contact_name=contact_name)
                        logger.info(f"📝 [Smart Send] Renderização Automática para {phone}: {free_text[:80]}...")
                    except Exception as render_err:
                        logger.warning(f"⚠️ [Smart Send] Falha na renderização automática: {render_err}. Tentando template oficial.")
                        free_text = None

                if free_text:
                    # Envia mídia do header do template como mensagem de sessão separada (gratuita)
                    header_media = _extract_header_media(effective_components)
                    if header_media:
                        media_type, media_url = header_media
                        logger.info(f"📤 [Smart Send] Janela aberta — enviando mídia do template ({media_type}) como sessão para {phone}...")
                        try:
                            if media_type == "video":
                                await chatwoot.send_video_official(phone, media_url)
                            elif media_type == "image":
                                await chatwoot.send_image_official(phone, media_url)
                            elif media_type == "document":
                                await chatwoot.send_document_official(phone, media_url)
                            logger.info(f"✅ [Smart Send] Mídia ({media_type}) enviada. Aguardando 2s antes do texto para {phone}...")
                            await asyncio.sleep(2)
                        except Exception as e_media:
                            logger.warning(f"⚠️ [Smart Send] Falha ao enviar mídia do header: {e_media}. Continuando com texto...")

                    btn_texts = []
                    if direct_message and direct_message_params:
                        buttons = direct_message_params if isinstance(direct_message_params, list) else direct_message_params.get("buttons", [])
                        for b in buttons:
                            btn_texts.append(b if isinstance(b, str) else b.get("text", "Botão"))

                    if not btn_texts and template_btn_info and template_btn_info.get("quick_replies"):
                        btn_texts = template_btn_info["quick_replies"][:3]

                    logger.info(f"📤 [Smart Send] Tentando Mensagem Livre (Sessão) para {phone}...")
                    res = await chatwoot.send_interactive_buttons(phone, free_text, btn_texts) if btn_texts else await chatwoot.send_text_direct(phone, free_text)

                    is_success = False
                    if isinstance(res, dict):
                        if res.get("messages") or res.get("id") or res.get("success") is True or (not res.get("error") and res.get("messaging_product") == "whatsapp"):
                            is_success = True

                    if is_success:
                        now_br = datetime.now(BRAZIL_TZ).strftime("%d/%m/%Y %H:%M:%S")
                        logger.info(f"🚀 [DISPARO] [Trigger {trigger_id}] [{now_br}] [{phone}] Tipo: LIVRE (Sessão) | Sucesso")
                        if template_name and getattr(chatwoot, "client_id", None):
                            from database import SessionLocal
                            from services.template_history_service import record_template_dispatch
                            async with _BULK_DB_SEMAPHORE:
                                with SessionLocal() as db_rec:
                                    record_template_dispatch(db_rec, chatwoot.client_id, phone, template_name, trigger_id)

                        return {"result": res, "type": "FREE_MESSAGE", "success": True}

                    err_msg = str(res.get("detail", "")).lower() if isinstance(res, dict) else str(res).lower()
                    if any(msg in err_msg for msg in ["within 24 hours", "window", "expired", "session"]):
                        logger.info(f"🔄 [Smart Send] Erro de janela detectado. Fazendo fallback para Template Oficial.")
                    else:
                        return {"error": True, "detail": f"Falha na Mensagem Livre: {err_msg}", "success": False}

        # 2. Envio Via Template Oficial
        if template_name:
            now_br = datetime.now(BRAZIL_TZ).strftime("%d/%m/%Y %H:%M:%S")
            logger.info(f"🚀 [DISPARO] [Trigger {trigger_id}] [{now_br}] [{phone}] Tipo: TEMPLATE ({template_name})")

            res = await chatwoot.send_template(phone, template_name, language, components=clean_components)
            if res and not res.get("error"):
                if getattr(chatwoot, "client_id", None):
                    from database import SessionLocal
                    from services.template_history_service import record_template_dispatch
                    async with _BULK_DB_SEMAPHORE:
                        with SessionLocal() as db_rec:
                            record_template_dispatch(db_rec, chatwoot.client_id, phone, template_name, trigger_id)

                return {"result": res, "type": "TEMPLATE"}


            return res

        return {"error": True, "detail": "Nenhum conteúdo configurado"}
    except Exception as e:
        logger.error(f"❌ [Smart Send CRITICAL] Exceção inesperada: {e}")
        return {"error": True, "detail": str(e), "success": False}
