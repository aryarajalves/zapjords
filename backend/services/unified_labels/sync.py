"""
Sincronia automática do cadastro único de etiquetas.

Qualquer gravação via ORM em WebhookLead.tags (etiqueta do contato) ou em
ChatConversation.labels (etiqueta da conversa) é espelhada no outro lado, para o
mesmo telefone (últimos 8 dígitos) dentro do mesmo cliente. Nomes novos entram
automaticamente no cadastro de etiquetas (ChatLabel) do cliente.

Para operações em massa que já cuidam dos dois lados, marque
`db.info[SKIP_SYNC_FLAG] = True` durante a operação.
"""
from typing import Dict, List, Optional, Set, Tuple

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from core.logger import logger

from .helpers import (
    DEFAULT_LABEL_COLOR,
    add_names,
    clean_conversation_labels,
    join_lead_tags,
    keys_of,
    label_key,
    parse_lead_tags,
    phone_suffix,
    remove_keys,
)
from .crm_trigger import queue_crm_tag_events
from .lookup import find_by_suffix

SKIP_SYNC_FLAG = "skip_unified_label_sync"

# Diferença por (client_id, sufixo): (nomes adicionados, chaves removidas)
_Diff = Dict[Tuple[int, str], Tuple[List[str], Set[str]]]


def _fetch_old_values(session: Session, model, column, ids: List[int]) -> Dict[int, object]:
    if not ids:
        return {}
    with session.no_autoflush:
        rows = session.query(model.id, column).filter(model.id.in_(ids)).all()
    return {row_id: value for row_id, value in rows}


def _collect_changes(session: Session, model, attr: str):
    """Separa objetos novos e alterados no atributo de etiquetas."""
    new_objs, dirty_objs = [], []
    for obj in session.new:
        if isinstance(obj, model) and getattr(obj, attr):
            new_objs.append(obj)
    for obj in session.dirty:
        if not isinstance(obj, model) or obj in session.deleted:
            continue
        state = inspect(obj)
        if state.persistent and state.attrs[attr].history.has_changes():
            dirty_objs.append(obj)
    return new_objs, dirty_objs


def _register_diff(diffs: _Diff, client_id, phone, old_names, new_names):
    suf = phone_suffix(phone)
    if not client_id or not suf:
        return
    old_keys, new_keys = keys_of(old_names), keys_of(new_names)
    added = [n for n in new_names if label_key(n) not in old_keys]
    removed = old_keys - new_keys
    if not added and not removed:
        return
    cur_added, cur_removed = diffs.setdefault((client_id, suf), ([], set()))
    cur_added.extend(added)
    cur_removed.update(removed)


def _find_targets(session: Session, model, client_id: int, suffixes: Set[str]):
    """Busca no banco e inclui objetos ainda pendentes (criados neste mesmo flush)."""
    with session.no_autoflush:
        found = find_by_suffix(session, model, client_id, suffixes)
    for obj in session.new:
        if isinstance(obj, model) and obj.client_id == client_id:
            suf = phone_suffix(obj.phone)
            if suf in suffixes and obj not in found.get(suf, []):
                found.setdefault(suf, []).append(obj)
    return found


def _apply_to_targets(session, diffs: _Diff, target_model, getter, setter):
    by_client: Dict[int, Set[str]] = {}
    for client_id, suf in diffs:
        by_client.setdefault(client_id, set()).add(suf)
    for client_id, suffixes in by_client.items():
        targets = _find_targets(session, target_model, client_id, suffixes)
        for suf, objs in targets.items():
            added, removed = diffs[(client_id, suf)]
            for obj in objs:
                current = getter(obj)
                updated = add_names(remove_keys(current, removed - keys_of(added)), added)
                if updated != current:
                    setter(obj, updated)


def _pull_existing(session, new_objs, source_model, source_getter, getter, setter):
    """Objeto recém-criado herda as etiquetas já existentes do outro lado."""
    by_client: Dict[int, Set[str]] = {}
    for obj in new_objs:
        suf = phone_suffix(obj.phone)
        if obj.client_id and suf:
            by_client.setdefault(obj.client_id, set()).add(suf)
    for client_id, suffixes in by_client.items():
        sources = _find_targets(session, source_model, client_id, suffixes)
        for obj in new_objs:
            if obj.client_id != client_id:
                continue
            extra: List[str] = []
            for src in sources.get(phone_suffix(obj.phone), []):
                extra.extend(source_getter(src))
            if extra:
                current = getter(obj)
                updated = add_names(current, extra)
                if updated != current:
                    setter(obj, updated)


def _set_lead_tags(lead, names):
    lead.tags = join_lead_tags(names)


def _set_convo_labels(convo, names):
    convo.labels = list(names)
    flag_modified(convo, "labels")


def _lead_names(lead):
    return parse_lead_tags(lead.tags)


def _convo_names(convo):
    return clean_conversation_labels(convo.labels)


def register_label_names(session: Session, client_id: int, names: List[str], color: Optional[str] = None):
    """Garante que cada nome exista no cadastro único (ChatLabel) do cliente."""
    import models

    names = [n for n in names if label_key(n)]
    if not client_id or not names:
        return
    with session.no_autoflush:
        existing = session.query(models.ChatLabel.name).filter(
            models.ChatLabel.client_id == client_id
        ).all()
    known = {label_key(n) for (n,) in existing}
    for obj in session.new:
        if isinstance(obj, models.ChatLabel) and obj.client_id == client_id:
            known.add(label_key(obj.name))
    for name in names:
        key = label_key(name)
        if key not in known:
            known.add(key)
            session.add(models.ChatLabel(
                client_id=client_id, name=name.strip()[:100], color=color or DEFAULT_LABEL_COLOR
            ))


def sync_bulk_lead_tag_changes(session: Session, client_id: int, changes) -> None:
    """
    Para gravações em massa (bulk_insert/update_mappings), que não passam pelo
    before_flush: `changes` é uma lista de (telefone, tags_antes, tags_depois).
    Espelha nas conversas do mesmo telefone e registra nomes novos. Não faz commit.
    """
    import models

    diffs: _Diff = {}
    for phone, old_raw, new_raw in changes or []:
        _register_diff(diffs, client_id, phone, parse_lead_tags(old_raw), parse_lead_tags(new_raw))
        old_keys = keys_of(parse_lead_tags(old_raw))
        added_now = [n for n in parse_lead_tags(new_raw) if label_key(n) not in old_keys]
        queue_crm_tag_events(session, client_id, phone, None, added_now)
    if not diffs:
        return
    previous_flag = session.info.get(SKIP_SYNC_FLAG)
    session.info[SKIP_SYNC_FLAG] = True
    try:
        _apply_to_targets(session, diffs, models.ChatConversation, _convo_names, _set_convo_labels)
        added = [n for (added_names, _) in diffs.values() for n in added_names]
        register_label_names(session, client_id, added)
        session.flush()
    finally:
        if previous_flag is None:
            session.info.pop(SKIP_SYNC_FLAG, None)
        else:
            session.info[SKIP_SYNC_FLAG] = previous_flag


def _run(session: Session):
    import models

    Lead, Convo = models.WebhookLead, models.ChatConversation
    new_leads, dirty_leads = _collect_changes(session, Lead, "tags")
    new_convos, dirty_convos = _collect_changes(session, Convo, "labels")
    # Herança: todo cadastro novo, mesmo sem etiqueta (conversa sempre nasce vazia)
    pull_leads = [o for o in session.new if isinstance(o, Lead) and o.phone]
    pull_convos = [o for o in session.new if isinstance(o, Convo) and o.phone]
    if not (new_leads or dirty_leads or new_convos or dirty_convos or pull_leads or pull_convos):
        return

    old_tags = _fetch_old_values(session, Lead, Lead.tags, [o.id for o in dirty_leads])
    old_labels = _fetch_old_values(session, Convo, Convo.labels, [o.id for o in dirty_convos])

    lead_diffs: _Diff = {}
    for lead in new_leads + dirty_leads:
        _register_diff(lead_diffs, lead.client_id, lead.phone,
                       parse_lead_tags(old_tags.get(lead.id)), _lead_names(lead))
    convo_diffs: _Diff = {}
    for convo in new_convos + dirty_convos:
        _register_diff(convo_diffs, convo.client_id, convo.phone,
                       clean_conversation_labels(old_labels.get(convo.id)), _convo_names(convo))

    # Novos cadastros herdam o que o outro lado já tem
    _pull_existing(session, pull_leads, Convo, _convo_names, _lead_names, _set_lead_tags)
    _pull_existing(session, pull_convos, Lead, _lead_names, _convo_names, _set_convo_labels)

    if lead_diffs:
        _apply_to_targets(session, lead_diffs, Convo, _convo_names, _set_convo_labels)
    if convo_diffs:
        _apply_to_targets(session, convo_diffs, Lead, _lead_names, _set_lead_tags)

    added_by_client: Dict[int, List[str]] = {}
    for (client_id, _), (added, _) in list(lead_diffs.items()) + list(convo_diffs.items()):
        added_by_client.setdefault(client_id, []).extend(added)
    for client_id, names in added_by_client.items():
        register_label_names(session, client_id, names)


@event.listens_for(Session, "before_flush")
def _sync_labels_before_flush(session, flush_context, instances):
    if session.info.get(SKIP_SYNC_FLAG):
        return
    try:
        _run(session)
    except Exception as e:
        logger.error(f"❌ [ETIQUETAS] Falha ao sincronizar etiqueta do contato com a conversa: {e}")
