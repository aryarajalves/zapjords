import re
import unicodedata
from typing import Iterable, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

import models
from core.logger import setup_logger

logger = setup_logger("chat_auto_tag_service")

MAX_TAG_LENGTH = 25


def normalize_text(text: Optional[str]) -> str:
    """Remove acentos, normaliza espaços e converte para minúsculas."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(text))
    no_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", no_accents).strip().lower()


def message_matches_rule(message_text: Optional[str], rule: models.ChatAutoTagRule) -> bool:
    """Verifica se o texto da mensagem corresponde a alguma palavra/frase da regra."""
    norm_msg = normalize_text(message_text)
    if not norm_msg:
        return False

    match_type = (getattr(rule, "match_type", None) or "contains").lower()
    keywords = getattr(rule, "keywords", None) or []

    for kw in keywords:
        norm_kw = normalize_text(kw)
        if not norm_kw:
            continue
        if match_type == "exact" and norm_msg == norm_kw:
            return True
        if match_type == "starts_with" and norm_msg.startswith(norm_kw):
            return True
        if match_type == "contains" and norm_kw in norm_msg:
            return True
    return False


def _sanitize_tags(items: Optional[Iterable[str]]) -> List[str]:
    clean_list: List[str] = []
    seen = set()
    for raw in items or []:
        if not isinstance(raw, str):
            continue
        clean = raw.strip()[:MAX_TAG_LENGTH]
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            clean_list.append(clean)
    return clean_list


def _apply_conversation_labels(
    db: Session,
    client_id: int,
    convo: models.ChatConversation,
    labels_to_add: List[str],
) -> List[str]:
    clean_to_add = _sanitize_tags(labels_to_add)
    if not clean_to_add:
        return []

    current = list(convo.labels or [])
    existing_lower = {str(lbl).strip().lower() for lbl in current if isinstance(lbl, str)}
    added: List[str] = []

    for lbl in clean_to_add:
        if lbl.lower() not in existing_lower:
            current.append(lbl)
            existing_lower.add(lbl.lower())
            added.append(lbl)

    if added:
        convo.labels = current
        flag_modified(convo, "labels")
        for lbl in added:
            exists_def = (
                db.query(models.ChatLabel.id)
                .filter(
                    models.ChatLabel.client_id == client_id,
                    func.lower(models.ChatLabel.name) == lbl.lower(),
                )
                .first()
            )
            if not exists_def:
                db.add(models.ChatLabel(client_id=client_id, name=lbl, color="#3B82F6"))

    return added


def _apply_contact_tags(
    db: Session,
    client_id: int,
    phone: str,
    contact_name: Optional[str],
    tags_to_add: List[str],
) -> List[str]:
    clean_to_add = _sanitize_tags(tags_to_add)
    if not clean_to_add or not phone:
        return []

    suffix = phone[-8:] if len(phone) >= 8 else phone
    lead = (
        db.query(models.WebhookLead)
        .filter(
            models.WebhookLead.client_id == client_id,
            models.WebhookLead.phone.like(f"%{suffix}"),
        )
        .first()
    )

    if not lead:
        lead = models.WebhookLead(
            client_id=client_id,
            phone=phone,
            name=contact_name or "Contato",
            platform="chat_auto_tag",
            tags=",".join(clean_to_add),
        )
        db.add(lead)
        db.flush()
        return clean_to_add

    existing_tags = [t.strip() for t in (lead.tags or "").split(",") if t.strip()]
    existing_lower = {t.lower() for t in existing_tags}
    added: List[str] = []

    for tag in clean_to_add:
        if tag.lower() not in existing_lower:
            existing_tags.append(tag)
            existing_lower.add(tag.lower())
            added.append(tag)

    if added:
        lead.tags = ",".join(existing_tags)
    return added


def _apply_single_rule_to_convo(
    db: Session,
    client_id: int,
    convo: models.ChatConversation,
    rule: models.ChatAutoTagRule,
) -> bool:
    changed = False
    added_labels = _apply_conversation_labels(db, client_id, convo, rule.conversation_labels or [])
    if added_labels:
        changed = True

    added_tags = _apply_contact_tags(
        db,
        client_id,
        convo.phone,
        convo.contact_name,
        rule.contact_tags or [],
    )
    if added_tags:
        changed = True

    if rule.assign_user_id:
        can_assign = (not rule.assign_only_if_unassigned) or (convo.assigned_user_id is None)
        if can_assign and convo.assigned_user_id != rule.assign_user_id:
            convo.assigned_user_id = rule.assign_user_id
            changed = True

    return changed


def apply_rules_to_inbound_message(
    db: Session,
    client_id: int,
    convo: models.ChatConversation,
    message_text: Optional[str],
    is_first_message: bool = False,
) -> dict:
    """Avalia todas as regras ativas do cliente e aplica etiquetas/atendente quando corresponder."""
    if not message_text or not convo:
        return {"matched_rules": 0, "updated": False}

    rules = (
        db.query(models.ChatAutoTagRule)
        .filter(
            models.ChatAutoTagRule.client_id == client_id,
            models.ChatAutoTagRule.is_active.is_(True),
        )
        .order_by(models.ChatAutoTagRule.id.asc())
        .all()
    )
    if not rules:
        return {"matched_rules": 0, "updated": False}

    matched_rules = 0
    any_changed = False

    for rule in rules:
        if rule.trigger_scope == "first_message" and not is_first_message:
            continue
        if not message_matches_rule(message_text, rule):
            continue

        matched_rules += 1
        rule.triggered_count = int(rule.triggered_count or 0) + 1
        if _apply_single_rule_to_convo(db, client_id, convo, rule):
            any_changed = True

    if matched_rules > 0:
        db.commit()
        logger.info(
            f"🏷️ [AUTO_TAG] Convo #{convo.id} (client={client_id}): {matched_rules} regra(s) acionada(s), alterado={any_changed}"
        )

    return {"matched_rules": matched_rules, "updated": any_changed}


def apply_rule_retroactively(
    db: Session,
    client_id: int,
    rule: models.ChatAutoTagRule,
    max_conversations: int = 500,
) -> dict:
    """Aplica uma regra retroativamente nas conversas abertas do cliente."""
    convos = (
        db.query(models.ChatConversation)
        .filter(
            models.ChatConversation.client_id == client_id,
            models.ChatConversation.status == "open",
        )
        .order_by(models.ChatConversation.last_message_at.desc(), models.ChatConversation.id.desc())
        .limit(max_conversations)
        .all()
    )

    matched_conversations = 0
    updated_conversations = 0

    for convo in convos:
        msgs_q = db.query(models.ChatMessage).filter(
            models.ChatMessage.conversation_id == convo.id,
            models.ChatMessage.sender_type == "contact",
        )
        if rule.trigger_scope == "first_message":
            msgs = msgs_q.order_by(models.ChatMessage.timestamp.asc(), models.ChatMessage.id.asc()).limit(1).all()
        else:
            msgs = msgs_q.order_by(models.ChatMessage.timestamp.desc(), models.ChatMessage.id.desc()).limit(30).all()

        if any(message_matches_rule(m.content, rule) for m in msgs):
            matched_conversations += 1
            if _apply_single_rule_to_convo(db, client_id, convo, rule):
                updated_conversations += 1

    if matched_conversations > 0:
        rule.triggered_count = int(rule.triggered_count or 0) + matched_conversations
        db.commit()

    logger.info(
        f"🔄 [AUTO_TAG_RETRO] Regra #{rule.id} (client={client_id}): "
        f"varridas={len(convos)}, correspondências={matched_conversations}, atualizadas={updated_conversations}"
    )
    return {
        "scanned_conversations": len(convos),
        "matched_conversations": matched_conversations,
        "updated_conversations": updated_conversations,
    }
