"""
Backfill (17/12/2026): conversas criadas sem herdar as etiquetas do contato.

Até a correção do sync.py, a conversa criada pela primeira vez (disparo,
mensagem recebida, gatilho) não puxava as etiquetas que o contato já tinha.
Aqui cada conversa recebe as etiquetas dos contatos do mesmo telefone
(últimos 8 dígitos, mesmo cliente). Só adiciona, nunca remove. Idempotente.
O valor anterior de cada conversa alterada vai para label_unification_backups.
"""
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from core.logger import logger

from .helpers import add_names, clean_conversation_labels, parse_lead_tags, phone_suffix
from .merge import _backup, _write_chunks, _WRITE_CHUNK
from .sync import SKIP_SYNC_FLAG

BACKUP_ENTITY = "conversation"


def backfill_client_conversation_labels(db: Session, client_id: int, dry_run: bool = False) -> dict:
    """Copia as etiquetas do contato para as conversas do cliente. Faz commit (salvo dry_run)."""
    import models

    lead_rows = db.query(models.WebhookLead.phone, models.WebhookLead.tags).filter(
        models.WebhookLead.client_id == client_id, models.WebhookLead.tags.isnot(None)
    ).all()
    tags_by_suffix: Dict[str, List[str]] = {}
    for phone, tags in lead_rows:
        suf = phone_suffix(phone)
        names = parse_lead_tags(tags)
        if suf and names:
            tags_by_suffix[suf] = add_names(tags_by_suffix.get(suf, []), names)

    updates, backups = [], []
    if tags_by_suffix:
        convo_rows = db.query(
            models.ChatConversation.id, models.ChatConversation.phone, models.ChatConversation.labels
        ).filter(models.ChatConversation.client_id == client_id).all()
        for cid, phone, labels in convo_rows:
            extra = tags_by_suffix.get(phone_suffix(phone))
            if not extra:
                continue
            current = clean_conversation_labels(labels)
            final = add_names(current, extra)
            if final != current:
                backups.append(_backup(client_id, BACKUP_ENTITY, cid, labels))
                updates.append({"id": cid, "labels": final})

    stats = {"client_id": client_id, "conversations_updated": len(updates), "dry_run": dry_run}
    if dry_run or not updates:
        return stats

    previous_flag = db.info.get(SKIP_SYNC_FLAG)
    db.info[SKIP_SYNC_FLAG] = True
    try:
        for i in range(0, len(backups), _WRITE_CHUNK):
            db.bulk_insert_mappings(models.LabelUnificationBackup, backups[i:i + _WRITE_CHUNK])
        _write_chunks(db, models.ChatConversation, updates)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"❌ [ETIQUETAS] Erro no backfill de etiquetas das conversas do cliente {client_id}: {e}")
        raise
    finally:
        if previous_flag is None:
            db.info.pop(SKIP_SYNC_FLAG, None)
        else:
            db.info[SKIP_SYNC_FLAG] = previous_flag
    logger.info(f"✅ [ETIQUETAS] Backfill de etiquetas nas conversas concluído: {stats}")
    return stats


def backfill_all_conversation_labels(dry_run: bool = False, client_id: Optional[int] = None) -> List[dict]:
    """Roda o backfill para um cliente ou para todos."""
    import models
    from database import SessionLocal

    db = SessionLocal()
    try:
        if client_id:
            client_ids = [client_id]
        else:
            client_ids = [cid for (cid,) in db.query(models.Client.id).order_by(models.Client.id).all()]
        logger.info(f"🏷️ [ETIQUETAS] Iniciando backfill de etiquetas nas conversas ({len(client_ids)} cliente(s))")
        return [backfill_client_conversation_labels(db, cid, dry_run=dry_run) for cid in client_ids]
    finally:
        db.close()
