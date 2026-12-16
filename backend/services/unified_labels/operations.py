"""Renomear/excluir uma etiqueta do cadastro único em contatos e conversas do cliente."""
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from core.logger import logger

from .helpers import (
    add_names,
    clean_conversation_labels,
    join_lead_tags,
    label_key,
    parse_lead_tags,
)
from .sync import SKIP_SYNC_FLAG


def _replace(names, old_key: str, new_name: Optional[str], keep_old: bool = False):
    keys = {label_key(n) for n in names}
    if old_key not in keys:
        return None
    if keep_old:
        return None if label_key(new_name or "") in keys else add_names(names, [new_name])
    kept = [n for n in names if label_key(n) != old_key]
    return add_names(kept, [new_name]) if new_name else kept


def replace_label_everywhere(
    db: Session, client_id: int, old_name: str, new_name: Optional[str] = None, keep_old: bool = False
) -> dict:
    """
    Troca `old_name` por `new_name` (ou remove, se new_name for None) em todas as
    conversas e contatos do cliente, inclusive contatos sem conversa.
    Com keep_old=True (transferência "copiar"), adiciona `new_name` mantendo a antiga.
    Não faz commit.
    """
    import models

    old_key = label_key(old_name)
    if not old_key:
        return {"conversations": 0, "leads": 0}

    previous_flag = db.info.get(SKIP_SYNC_FLAG)
    db.info[SKIP_SYNC_FLAG] = True  # os dois lados são tratados aqui mesmo
    try:
        convo_count = 0
        convos = db.query(models.ChatConversation).filter(
            models.ChatConversation.client_id == client_id,
            models.ChatConversation.labels.isnot(None),
        ).all()
        for convo in convos:
            updated = _replace(clean_conversation_labels(convo.labels), old_key, new_name, keep_old)
            if updated is not None:
                convo.labels = updated
                flag_modified(convo, "labels")
                convo_count += 1

        lead_count = 0
        leads = db.query(models.WebhookLead).filter(
            models.WebhookLead.client_id == client_id,
            models.WebhookLead.tags.isnot(None),
        ).all()
        for lead in leads:
            updated = _replace(parse_lead_tags(lead.tags), old_key, new_name, keep_old)
            if updated is not None:
                lead.tags = join_lead_tags(updated)
                lead_count += 1

        db.flush()
    finally:
        if previous_flag is None:
            db.info.pop(SKIP_SYNC_FLAG, None)
        else:
            db.info[SKIP_SYNC_FLAG] = previous_flag

    if keep_old:
        action = f"copiada para '{new_name}'"
    else:
        action = f"trocada por '{new_name}'" if new_name else "removida"
    logger.info(
        f"🏷️ [ETIQUETAS] Etiqueta '{old_name}' {action} em {convo_count} conversa(s) "
        f"e {lead_count} contato(s) do cliente {client_id}"
    )
    return {"conversations": convo_count, "leads": lead_count}
