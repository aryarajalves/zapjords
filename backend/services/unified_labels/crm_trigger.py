"""
Gatilho de etiqueta do CRM para qualquer caminho de aplicação de etiqueta.

Toda etiqueta adicionada via ORM em WebhookLead.tags ou ChatConversation.labels
(manual, em massa, nó de funil, webhook de venda, MCP, worker...) é anotada na
sessão. Depois do commit, cada etiqueta nova passa por
`crm_service.process_tag_applied_for_crm`, que move/cria o lead na coluna do
Kanban com "Etiqueta da Aba de Contatos" igual a ela (e nos pipelines com
etiquetas associadas). Gravações em massa via bulk_*_mappings chamam
`queue_crm_tag_events` diretamente (ver `sync_bulk_lead_tag_changes`).
"""
from typing import Dict, List, Optional, Tuple

from sqlalchemy import event, func, inspect
from sqlalchemy.orm import Session

from core.logger import logger

from .helpers import clean_conversation_labels, keys_of, label_key, parse_lead_tags, phone_suffix

PENDING_KEY = "crm_tag_events"

# (client_id, sufixo do telefone, chave da etiqueta) -> (telefone, nome do contato, etiqueta)
_Events = Dict[Tuple[int, str, str], Tuple[str, Optional[str], str]]


def queue_crm_tag_events(session: Session, client_id: int, phone: str, name: Optional[str], tags: List[str]):
    """Anota etiquetas adicionadas a um contato para processar no CRM após o commit."""
    suf = phone_suffix(phone)
    if not client_id or not suf or not tags:
        return
    pending: _Events = session.info.setdefault(PENDING_KEY, {})
    for tag in tags:
        key = label_key(tag)
        if not key:
            continue
        cur = pending.get((client_id, suf, key))
        if cur is None or (not cur[1] and name):
            pending[(client_id, suf, key)] = (phone, name, tag.strip())


def _old_values(session: Session, model, column, ids: List[int]) -> Dict[int, object]:
    if not ids:
        return {}
    with session.no_autoflush:
        rows = session.query(model.id, column).filter(model.id.in_(ids)).all()
    return {row_id: value for row_id, value in rows}


def _collect(session: Session, model, attr: str, parse, column, name_attr: str):
    changed = []
    for obj in list(session.new) + list(session.dirty):
        if not isinstance(obj, model) or obj in session.deleted:
            continue
        state = inspect(obj)
        if state.persistent and not state.attrs[attr].history.has_changes():
            continue
        changed.append((obj, state.persistent))
    old = _old_values(session, model, column, [o.id for o, persistent in changed if persistent])
    for obj, persistent in changed:
        old_keys = keys_of(parse(old.get(obj.id)) if persistent else [])
        added = [n for n in parse(getattr(obj, attr)) if label_key(n) not in old_keys]
        if added:
            queue_crm_tag_events(session, obj.client_id, obj.phone, getattr(obj, name_attr, None), added)


def collect_crm_tag_events(session: Session):
    import models

    _collect(session, models.WebhookLead, "tags", parse_lead_tags, models.WebhookLead.tags, "name")
    _collect(session, models.ChatConversation, "labels", clean_conversation_labels,
             models.ChatConversation.labels, "contact_name")


def _clients_with_tag_triggers(db: Session, client_ids) -> Dict[int, List[str]]:
    """Etiquetas que podem disparar algo no CRM, por cliente (evita trabalho à toa)."""
    from models.crm import SalesPipeline, SalesPipelineStage

    result: Dict[int, List[str]] = {cid: [] for cid in client_ids}
    stages = db.query(SalesPipelineStage.client_id, SalesPipelineStage.contact_tag_trigger).filter(
        SalesPipelineStage.client_id.in_(client_ids),
        SalesPipelineStage.contact_tag_trigger.isnot(None),
        func.trim(SalesPipelineStage.contact_tag_trigger) != "",
    ).all()
    for cid, tag in stages:
        result[cid].append(tag)
    pipes = db.query(SalesPipeline.client_id, SalesPipeline.associated_tags).filter(
        SalesPipeline.client_id.in_(client_ids),
        SalesPipeline.associated_tags.isnot(None),
        func.trim(SalesPipeline.associated_tags) != "",
    ).all()
    for cid, tags in pipes:
        result[cid].append(tags)
    return result


def _may_trigger(tag: str, configured: List[str]) -> bool:
    tag_norm = tag.strip().lower()
    return any(tag_norm in (c or "").lower() for c in configured)


def process_pending_crm_tag_events(session: Session):
    """Processa no CRM as etiquetas anotadas, numa sessão própria (após o commit)."""
    pending: _Events = session.info.pop(PENDING_KEY, None) or {}
    if not pending:
        return
    from services.crm_service import process_tag_applied_for_crm

    db = Session(bind=session.get_bind())
    try:
        configured = _clients_with_tag_triggers(db, {cid for (cid, _, _) in pending})
        relevant = [(k, v) for k, v in pending.items() if _may_trigger(v[2], configured.get(k[0], []))]
        if not relevant:
            return
        logger.info(f"🏷️ [CRM ETIQUETA] Processando {len(relevant)} etiqueta(s) aplicada(s) com gatilho no CRM")
        for (client_id, _, _), (phone, name, tag) in relevant:
            try:
                process_tag_applied_for_crm(db=db, client_id=client_id, phone=phone, name=name, tag=tag)
            except Exception as e:
                db.rollback()
                logger.error(
                    f"❌ [CRM ETIQUETA] Falha ao aplicar gatilho da etiqueta '{tag}' "
                    f"(cliente {client_id}, telefone final {phone_suffix(phone)}): {e}"
                )
    except Exception as e:
        logger.error(f"❌ [CRM ETIQUETA] Falha ao processar gatilhos de etiqueta do CRM: {e}")
    finally:
        db.close()


@event.listens_for(Session, "before_flush")
def _collect_before_flush(session, flush_context, instances):
    try:
        collect_crm_tag_events(session)
    except Exception as e:
        logger.error(f"❌ [CRM ETIQUETA] Falha ao anotar etiquetas para o CRM: {e}")


@event.listens_for(Session, "after_commit")
def _process_after_commit(session):
    process_pending_crm_tag_events(session)


@event.listens_for(Session, "after_soft_rollback")
def _discard_after_rollback(session, previous_transaction):
    if not session.in_transaction():
        session.info.pop(PENDING_KEY, None)
