from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_

import models
from core.logger import setup_logger
from database import SessionLocal

logger = setup_logger(__name__)

QUEUE_FALLBACK_HOURS = 24
REASON_DEADLINE = "Ultrapassou a data/hora limite configurada sem confirmação de entrega no WhatsApp (aparelho offline/sem internet) — disparo abortado."
_last_run_minute = None  # o loop do scheduler gira a cada 2s; a checagem roda 1x por minuto
REASON_24H = "Ultrapassou 24 horas ainda na fila da Meta (WhatsApp) sem confirmação de entrega — disparo abortado."


def _as_utc(dt):
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _expired_queued_filter(now_utc):
    return and_(
        models.ScheduledTrigger.status == 'queued',
        models.ScheduledTrigger.max_dispatch_time.isnot(None),
        models.ScheduledTrigger.max_dispatch_time < now_utc,
    )


def _stuck_meta_queue_filter(now_utc):
    return and_(
        models.MessageStatus.status == 'sent',
        models.MessageStatus.delivered_counted == False,  # noqa: E712
        models.MessageStatus.read_counted == False,  # noqa: E712
        or_(
            models.MessageStatus.timestamp < now_utc - timedelta(hours=QUEUE_FALLBACK_HOURS),
            and_(
                models.ScheduledTrigger.max_dispatch_time.isnot(None),
                models.ScheduledTrigger.max_dispatch_time < now_utc,
            ),
        ),
    )


def _abort_expired_queued(db, now_utc) -> int:
    """Disparos agendados (queued) cujo prazo limite venceu antes de começarem."""
    expired = db.query(models.ScheduledTrigger).filter(
        _expired_queued_filter(now_utc)
    ).with_for_update(skip_locked=True).all()
    for tr in expired:
        logger.warning(f"🧟 [PRAZO] Abortando disparo agendado #{tr.id}: prazo limite ({tr.max_dispatch_time}) já expirou.")
        tr.status = 'aborted'
        tr.failure_reason = "Prazo limite de envio atingido antes do início do disparo agendado."
        db.commit()
        try:
            from services.engine import log_node_execution
            log_node_execution(db, tr, node_id=tr.current_node_id or 'DELIVERY', status="failed", details=tr.failure_reason)
        except Exception as e:
            logger.error(f"❌ [PRAZO] Erro ao registrar log do disparo #{tr.id} abortado: {e}")
    return len(expired)


def _fail_stuck_meta_queue(db, now_utc) -> int:
    """Mensagens enviadas à Meta sem confirmação de entrega após o prazo limite ou 24h."""
    stuck = db.query(models.MessageStatus).join(
        models.ScheduledTrigger, models.ScheduledTrigger.id == models.MessageStatus.trigger_id
    ).filter(_stuck_meta_queue_filter(now_utc)).all()
    if not stuck:
        return 0

    parents = {}
    failed_per_trigger = {}
    for ms in stuck:
        if ms.trigger_id not in parents:
            parents[ms.trigger_id] = db.query(models.ScheduledTrigger).get(ms.trigger_id)
        parent = parents[ms.trigger_id]
        deadline = _as_utc(parent.max_dispatch_time) if parent else None
        ms.status = 'failed'
        ms.failure_reason = REASON_DEADLINE if deadline and now_utc > deadline else REASON_24H
        failed_per_trigger[ms.trigger_id] = failed_per_trigger.get(ms.trigger_id, 0) + 1

    for trigger_id, count in failed_per_trigger.items():
        tr = parents.get(trigger_id)
        if tr:
            tr.total_failed = (tr.total_failed or 0) + count
    db.commit()
    logger.warning(f"🧟 [PRAZO] {len(stuck)} mensagem(ns) presa(s) na fila da Meta marcada(s) como falha (prazo limite ou 24h).")
    return len(stuck)


async def run_dispatch_deadline_check(db_session=None) -> dict:
    """
    Checagem de prazo limite dos disparos, chamada a cada minuto pelo scheduler.
    Antes de qualquer trabalho, faz uma consulta leve (LIMIT 1) para saber se existe
    algo vencido; se não houver, sai sem fazer nada.
    """
    global _last_run_minute
    result = {"queued_aborted": 0, "messages_failed": 0}
    now_utc = datetime.now(timezone.utc)
    minute_key = now_utc.strftime("%Y-%m-%d %H:%M")
    if db_session is None:
        if _last_run_minute == minute_key:
            return result
        _last_run_minute = minute_key
    db = db_session if db_session is not None else SessionLocal()
    try:
        has_expired_queued = db.query(models.ScheduledTrigger.id).filter(
            _expired_queued_filter(now_utc)
        ).first() is not None
        has_stuck_messages = db.query(models.MessageStatus.id).join(
            models.ScheduledTrigger, models.ScheduledTrigger.id == models.MessageStatus.trigger_id
        ).filter(_stuck_meta_queue_filter(now_utc)).first() is not None

        if not has_expired_queued and not has_stuck_messages:
            return result

        if has_expired_queued:
            result["queued_aborted"] = _abort_expired_queued(db, now_utc)
        if has_stuck_messages:
            result["messages_failed"] = _fail_stuck_meta_queue(db, now_utc)
        return result
    except Exception as e:
        logger.error(f"❌ [PRAZO] Erro na checagem de prazo limite dos disparos: {e}")
        db.rollback()
        return result
    finally:
        if db_session is None:
            db.close()
