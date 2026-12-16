from typing import Any, Dict

from core.logger import logger


LIVEFLOW_EVENT_MAP: Dict[str, str] = {
    "lead_registered": "lead_registered",
    "inscrito": "lead_registered",
    "saw_offer": "saw_offer",
    "viu_a_oferta": "saw_offer",
    "clicked_offer": "clicked_offer",
    "clicou_na_oferta": "clicked_offer",
    "clicked_whatsapp": "clicked_whatsapp",
    "clicou_no_whatsapp": "clicked_whatsapp",
    "watched_end": "watched_end",
    "assistiu_ate_o_final": "watched_end",
    "sent_chat_message": "sent_chat_message",
    "enviou_mensagem_chat": "sent_chat_message",
}

LIVEFLOW_LABEL_MAP: Dict[str, str] = {
    "lead_registered": "Novo inscrito",
    "saw_offer": "Viu a oferta",
    "clicked_offer": "Clicou na oferta",
    "clicked_whatsapp": "Clicou no WhatsApp",
    "watched_end": "Chegou ao final do vídeo",
    "sent_chat_message": "Enviou mensagem no chat",
}


def _to_bool(value: Any) -> bool:
    """Converte valores booleanos/string vindos do JSON com segurança."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "sim")
    if isinstance(value, (int, float)):
        return bool(value)
    return False


def _format_bool_pt(value: Any) -> str:
    """Formata flag booleana em português para uso em templates."""
    return "Sim" if _to_bool(value) else "Não"


def parse_liveflow(payload: dict, result: dict) -> None:
    """
    Parser dedicado para webhooks da plataforma de webinário LiveFlow.
    Suporta os eventos: lead_registered, saw_offer, clicked_offer,
    clicked_whatsapp, watched_end e sent_chat_message.
    """
    lead = payload.get("lead") if isinstance(payload.get("lead"), dict) else {}
    webinar = payload.get("webinar") if isinstance(payload.get("webinar"), dict) else {}
    extra = payload.get("extra") if isinstance(payload.get("extra"), dict) else {}

    # 1. Dados do Lead
    name = lead.get("name") or payload.get("name")
    email = lead.get("email") or payload.get("email")
    phone = lead.get("phone") or payload.get("phone")

    if name:
        result["name"] = str(name).strip()
    if email:
        result["email"] = str(email).strip()
    if phone:
        result["phone"] = str(phone).strip()

    if lead.get("utm_source"):
        result["utm_source"] = str(lead.get("utm_source")).strip()
    if lead.get("utm_medium"):
        result["utm_medium"] = str(lead.get("utm_medium")).strip()
    if lead.get("utm_campaign"):
        result["utm_campaign"] = str(lead.get("utm_campaign")).strip()

    # 2. Dados do Webinário (mapeado como product_name para filtro de produtos e CRM)
    webinar_id = webinar.get("id")
    webinar_slug = str(webinar.get("slug") or "").strip()
    webinar_title = str(webinar.get("title") or "").strip()

    result["product_name"] = webinar_title or webinar_slug or "Webinário LiveFlow"
    result["webinar_id"] = str(webinar_id) if webinar_id is not None else ""
    result["webinar_slug"] = webinar_slug
    result["webinar_title"] = webinar_title

    # 3. Evento e Status
    raw_event = str(payload.get("event") or "").strip().lower()
    raw_status = str(payload.get("status") or "").strip().lower()
    status_label = str(payload.get("status_label") or "").strip()

    canonical_event = (
        LIVEFLOW_EVENT_MAP.get(raw_event)
        or LIVEFLOW_EVENT_MAP.get(raw_status)
        or raw_event
        or raw_status
        or "outros"
    )
    result["event_type"] = canonical_event
    result["raw_status"] = status_label or LIVEFLOW_LABEL_MAP.get(canonical_event) or canonical_event
    result["status_label"] = result["raw_status"]

    # 4. Timestamp
    timestamp = payload.get("timestamp")
    if timestamp:
        result["event_time"] = str(timestamp).strip()

    # 5. Variáveis dinâmicas do lead e interação no webinário
    lead_id = lead.get("id")
    result["lead_id"] = str(lead_id) if lead_id is not None else ""

    watch_seconds = lead.get("watch_time_seconds")
    result["watch_time_seconds"] = str(watch_seconds) if watch_seconds is not None else ""
    result["watch_time_formatted"] = str(lead.get("watch_time_formatted") or "").strip()

    if "saw_offer" in lead:
        result["saw_offer"] = _format_bool_pt(lead.get("saw_offer"))
    if "clicked_offer" in lead:
        result["clicked_offer"] = _format_bool_pt(lead.get("clicked_offer"))
    if "clicked_whatsapp" in lead:
        result["clicked_whatsapp"] = _format_bool_pt(lead.get("clicked_whatsapp"))

    chat_message = extra.get("chat_message")
    result["chat_message"] = str(chat_message).strip() if chat_message is not None else ""

    # 6. Flag de webhook de teste (test: true -> ignorar disparo e apenas registrar no histórico)
    is_test = _to_bool(payload.get("test"))
    result["is_test"] = is_test

    logger.info(
        f"🎥 [LIVEFLOW_PARSER] Evento '{canonical_event}' parseado | "
        f"Webinário: '{result['product_name']}' | Teste: {is_test}"
    )
