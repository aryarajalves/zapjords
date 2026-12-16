"""
Junção automática (uma vez por cliente) das etiquetas de contato com as etiquetas
de conversa num cadastro único.

- Idempotente: grava a marca LABELS_UNIFIED_AT em app_config ao terminar e,
  mesmo se rodar de novo, o resultado é o mesmo (união de conjuntos).
- Nada se perde: cada contato/conversa fica com TODAS as etiquetas que tinha,
  mais as do outro lado (mesmo telefone, últimos 8 dígitos).
- Nomes iguais ignorando maiúsculas/acentos viram uma etiqueta só; a grafia e a
  cor do cadastro de etiquetas de conversa (ChatLabel) prevalecem.
- O valor anterior de cada linha alterada é copiado para label_unification_backups.
"""
import json
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.logger import logger

from .helpers import (
    DEFAULT_LABEL_COLOR,
    UNIFIED_MARKER_KEY,
    add_names,
    clean_conversation_labels,
    join_lead_tags,
    label_key,
    parse_lead_tags,
    phone_suffix,
)
from .sync import SKIP_SYNC_FLAG

_ADVISORY_LOCK_NAMESPACE = 724001
_WRITE_CHUNK = 1000


def is_client_unified(db: Session, client_id: int) -> bool:
    import models

    return db.query(models.AppConfig.id).filter(
        models.AppConfig.client_id == client_id,
        models.AppConfig.key == UNIFIED_MARKER_KEY,
    ).first() is not None


def _try_lock(db: Session, client_id: int) -> bool:
    """Evita duas réplicas da API unificando o mesmo cliente ao mesmo tempo (PostgreSQL)."""
    if db.bind is None or db.bind.dialect.name != "postgresql":
        return True
    return bool(db.execute(
        text("SELECT pg_try_advisory_xact_lock(:ns, :cid)"),
        {"ns": _ADVISORY_LOCK_NAMESPACE, "cid": client_id},
    ).scalar())


def _canonical(names: List[str], canonical: Dict[str, str]) -> List[str]:
    """Troca cada nome pela grafia oficial; nomes inéditos passam a ser oficiais."""
    result: List[str] = []
    for name in names:
        key = label_key(name)
        if not key:
            continue
        canonical.setdefault(key, name)
        result = add_names(result, [canonical[key]])
    return result


def _backup(client_id: int, entity_type: str, entity_id: int, value) -> dict:
    return {
        "client_id": client_id,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "original_value": json.dumps(value, ensure_ascii=False, default=str),
    }


def _write_chunks(db: Session, model, rows: List[dict]):
    for i in range(0, len(rows), _WRITE_CHUNK):
        db.bulk_update_mappings(model, rows[i:i + _WRITE_CHUNK])


def unify_client_labels(db: Session, client_id: int) -> Optional[dict]:
    """Executa a junção de um cliente. Retorna estatísticas ou None se já estava feita."""
    import models

    if is_client_unified(db, client_id):
        return None
    if not _try_lock(db, client_id):
        logger.info(f"⏭️ [ETIQUETAS] Junção do cliente {client_id} já está rodando em outra instância.")
        db.rollback()
        return None
    if is_client_unified(db, client_id):  # outra instância terminou antes de pegarmos o lock
        db.rollback()
        return None

    logger.info(f"🏷️ [ETIQUETAS] Iniciando junção de etiquetas de contato e conversa do cliente {client_id}")
    previous_flag = db.info.get(SKIP_SYNC_FLAG)
    db.info[SKIP_SYNC_FLAG] = True
    backups: List[dict] = []
    try:
        # 1. Cadastro de etiquetas de conversa: define grafia e cor oficiais
        canonical: Dict[str, str] = {}
        registered = db.query(models.ChatLabel).filter(
            models.ChatLabel.client_id == client_id
        ).order_by(models.ChatLabel.created_at.asc(), models.ChatLabel.id.asc()).all()
        duplicates = 0
        for label in registered:
            key = label_key(label.name)
            if not key:
                continue
            if key in canonical:
                backups.append(_backup(client_id, "chat_label", label.id, {"name": label.name, "color": label.color}))
                db.delete(label)
                duplicates += 1
            else:
                canonical[key] = label.name.strip()
        registered_keys = set(canonical)

        # 2. Conversas antes dos contatos: em nome repetido, a grafia da conversa vence
        convo_rows = db.query(
            models.ChatConversation.id, models.ChatConversation.phone, models.ChatConversation.labels
        ).filter(models.ChatConversation.client_id == client_id).all()
        lead_rows = db.query(
            models.WebhookLead.id, models.WebhookLead.phone, models.WebhookLead.tags
        ).filter(models.WebhookLead.client_id == client_id).all()

        union_by_suffix: Dict[str, List[str]] = {}
        convo_names = {}
        for cid, phone, labels in convo_rows:
            names = _canonical(clean_conversation_labels(labels), canonical)
            convo_names[cid] = names
            suf = phone_suffix(phone)
            if suf and names:
                union_by_suffix[suf] = add_names(union_by_suffix.get(suf, []), names)
        lead_names = {}
        for lid, phone, tags in lead_rows:
            names = _canonical(parse_lead_tags(tags), canonical)
            lead_names[lid] = names
            suf = phone_suffix(phone)
            if suf and names:
                union_by_suffix[suf] = add_names(union_by_suffix.get(suf, []), names)

        # 3. Cada lado recebe a união do mesmo telefone
        convo_updates = []
        for cid, phone, labels in convo_rows:
            final = add_names(convo_names[cid], union_by_suffix.get(phone_suffix(phone), []))
            if final != (labels if isinstance(labels, list) else []):
                backups.append(_backup(client_id, "conversation", cid, labels))
                convo_updates.append({"id": cid, "labels": final})
        lead_updates = []
        for lid, phone, tags in lead_rows:
            final = join_lead_tags(add_names(lead_names[lid], union_by_suffix.get(phone_suffix(phone), [])))
            if final != tags and not (final is None and not tags):
                backups.append(_backup(client_id, "lead", lid, tags))
                lead_updates.append({"id": lid, "tags": final})

        # 4. Todo nome passa a existir no cadastro único
        new_labels = [
            models.ChatLabel(client_id=client_id, name=name[:100], color=DEFAULT_LABEL_COLOR)
            for key, name in canonical.items() if key not in registered_keys
        ]

        if backups:
            for i in range(0, len(backups), _WRITE_CHUNK):
                db.bulk_insert_mappings(models.LabelUnificationBackup, backups[i:i + _WRITE_CHUNK])
        _write_chunks(db, models.ChatConversation, convo_updates)
        _write_chunks(db, models.WebhookLead, lead_updates)
        db.add_all(new_labels)
        db.add(models.AppConfig(
            client_id=client_id, key=UNIFIED_MARKER_KEY, value=datetime.now(timezone.utc).isoformat()
        ))
        db.commit()

        stats = {
            "client_id": client_id,
            "conversations_updated": len(convo_updates),
            "leads_updated": len(lead_updates),
            "labels_registered": len(new_labels),
            "duplicate_labels_merged": duplicates,
            "backups": len(backups),
        }
        logger.info(f"✅ [ETIQUETAS] Junção concluída: {stats}")
        return stats
    except Exception as e:
        db.rollback()
        logger.error(f"❌ [ETIQUETAS] Erro na junção de etiquetas do cliente {client_id}: {e}")
        raise
    finally:
        if previous_flag is None:
            db.info.pop(SKIP_SYNC_FLAG, None)
        else:
            db.info[SKIP_SYNC_FLAG] = previous_flag


def unify_all_pending_clients() -> int:
    """Roda a junção para todo cliente que ainda não foi unificado. Seguro para o startup."""
    import models
    from database import SessionLocal

    db = SessionLocal()
    done = 0
    try:
        client_ids = [cid for (cid,) in db.query(models.Client.id).order_by(models.Client.id).all()]
        for client_id in client_ids:
            try:
                if unify_client_labels(db, client_id):
                    done += 1
            except Exception:
                continue  # já logado; segue para o próximo cliente
        if done:
            logger.info(f"🏷️ [ETIQUETAS] Junção automática aplicada em {done} cliente(s).")
        return done
    finally:
        db.close()
