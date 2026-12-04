from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

import models
from core.logger import logger
from services.bulk_errors import translate_meta_error

META_RETRY_MAX_ATTEMPTS = 3
META_RETRY_DELAY_MINUTES = 3
META_ECOSYSTEM_RESTING_HOURS = 48


def _clean_digits(phone: Optional[str]) -> str:
    return "".join(filter(str.isdigit, str(phone or "")))


def is_meta_server_error(reason: Optional[str]) -> bool:
    """Identifica falhas temporárias/de servidor da Meta elegíveis para fila de retry de 3 min."""
    if not reason:
        return False
    low = str(reason).lower()
    markers = (
        "131000",
        "(#2)",
        "131016",
        "something went wrong",
        "service temporarily unavailable",
        "temporariamente indisponível",
        "erro do servidor da meta",
        "bad gateway",
        "502",
        "503",
        "504",
        "timeout",
        "timed out",
    )
    return any(m in low for m in markers)


def is_meta_undeliverable_error(reason: Optional[str]) -> bool:
    """Identifica erro 131026/131030 (Mensagem não entregável / número inexistente) que exige bloqueio na blacklist."""
    if not reason:
        return False
    low = str(reason).lower()
    markers = (
        "131026",
        "131030",
        "undeliverable",
        "mensagem não entregável",
        "não existe",
        "not a valid whatsapp",
        "invalid phone",
    )
    return any(m in low for m in markers)


def is_meta_ecosystem_error(reason: Optional[str]) -> bool:
    """Identifica erro 131049 (Ecossistema saudável) que exige repouso temporário de 48h."""
    if not reason:
        return False
    low = str(reason).lower()
    return "131049" in low or "healthy ecosystem engagement" in low or "ecossistema saudável" in low


def _add_to_blacklist(db: Session, client_id: int, phone: str, contact_name: Optional[str], reason: str) -> None:
    """Adiciona o contato na Blacklist (BlockedContact) se ainda não estiver bloqueado."""
    clean_phone = _clean_digits(phone)
    if not clean_phone:
        return
    suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone

    filters = [models.BlockedContact.phone == clean_phone]
    if len(clean_phone) >= 8:
        filters.append(models.BlockedContact.phone.like(f"%{suffix}"))

    existing = db.query(models.BlockedContact).filter(
        models.BlockedContact.client_id == client_id,
        or_(*filters),
    ).first()

    if not existing:
        db.add(
            models.BlockedContact(
                client_id=client_id,
                phone=clean_phone,
                name=contact_name or "Bloqueio Automático",
                reason=reason,
            )
        )
        logger.info(
            f"🚫 [META_POLICY_131026] Contato {clean_phone} adicionado à Blacklist do cliente {client_id}."
        )


def _add_to_resting_48h(db: Session, client_id: int, phone: str, contact_name: Optional[str], reason: str) -> None:
    """Coloca ou estende o contato em repouso temporário (RestingContact) por 48 horas."""
    clean_phone = _clean_digits(phone)
    if not clean_phone:
        return
    suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
    now = datetime.now(timezone.utc)
    target_expires = now + timedelta(hours=META_ECOSYSTEM_RESTING_HOURS)

    filters = [models.RestingContact.phone == clean_phone]
    if len(clean_phone) >= 8:
        filters.append(models.RestingContact.phone.like(f"%{suffix}"))

    existing = db.query(models.RestingContact).filter(
        models.RestingContact.client_id == client_id,
        or_(*filters),
    ).first()

    if existing:
        existing_exp = existing.expires_at
        if existing_exp is not None and existing_exp.tzinfo is None:
            existing_exp = existing_exp.replace(tzinfo=timezone.utc)
        if existing_exp is None or existing_exp < target_expires:
            existing.expires_at = target_expires
            existing.reason = reason
    else:
        db.add(
            models.RestingContact(
                client_id=client_id,
                phone=clean_phone,
                name=contact_name or "Repouso Automático",
                reason=reason,
                expires_at=target_expires,
            )
        )

    logger.info(
        f"😴 [META_POLICY_131049] Contato {clean_phone} colocado em repouso por 48h (cliente {client_id})."
    )


def apply_meta_failure_policy(
    db: Session,
    message_record: models.MessageStatus,
    trigger: Optional[models.ScheduledTrigger],
    reason: Optional[str],
    client_id: Optional[int] = None,
) -> str:
    """
    Aplica a política automática de falhas da Meta sobre um MessageStatus:
    - Erro de servidor da Meta: agenda até 3 retentativas a cada 3 minutos (`retrying`).
    - 131026 (não entregável): bloqueia na Blacklist e marca `failure_resolution = 'blocked'`.
    - 131049 (ecossistema saudável): coloca em repouso por 48h e marca `failure_resolution = 'resting'`.
    """
    effective_client_id = client_id or (trigger.client_id if trigger else None)
    friendly = translate_meta_error(reason or "Erro desconhecido na Meta API")
    now = datetime.now(timezone.utc)

    if is_meta_server_error(reason) or is_meta_server_error(friendly):
        current_retries = int(getattr(message_record, "retry_count", 0) or 0)
        max_r = int(getattr(message_record, "max_retries", META_RETRY_MAX_ATTEMPTS) or META_RETRY_MAX_ATTEMPTS)

        if current_retries < max_r:
            next_attempt = current_retries + 1
            message_record.retry_count = next_attempt
            message_record.max_retries = max_r
            message_record.status = "retrying"
            message_record.next_retry_at = now + timedelta(minutes=META_RETRY_DELAY_MINUTES)
            message_record.failure_reason = f"{friendly} (Tentativa {next_attempt}/{max_r} agendada em 3 min)"

            if trigger and not getattr(trigger, "is_bulk", False):
                trigger.status = "retrying"
                trigger.failure_reason = message_record.failure_reason

            logger.info(
                f"🔁 [META_RETRY_QUEUE] Msg #{message_record.id} ({message_record.phone_number}) "
                f"agendada para tentativa {next_attempt}/{max_r} em {META_RETRY_DELAY_MINUTES} min."
            )
            return "retrying"

        message_record.status = "failed"
        message_record.next_retry_at = None
        message_record.failure_reason = f"{friendly} (Falhou após {current_retries}/{max_r} tentativas)"
        if trigger and not getattr(trigger, "is_bulk", False):
            trigger.status = "failed"
            trigger.failure_reason = message_record.failure_reason

        logger.warning(
            f"❌ [META_RETRY_EXHAUSTED] Msg #{message_record.id} ({message_record.phone_number}) "
            f"esgotou {current_retries}/{max_r} tentativas."
        )
        return "failed"

    if (is_meta_undeliverable_error(reason) or is_meta_undeliverable_error(friendly)) and effective_client_id:
        _add_to_blacklist(
            db,
            effective_client_id,
            message_record.phone_number,
            message_record.contact_name or (trigger.contact_name if trigger else None),
            "Erro Meta 131026: Mensagem não entregável (automático)",
        )
        message_record.failure_resolution = "blocked"
        message_record.failure_resolved_at = now
        return "blocked"

    if (is_meta_ecosystem_error(reason) or is_meta_ecosystem_error(friendly)) and effective_client_id:
        _add_to_resting_48h(
            db,
            effective_client_id,
            message_record.phone_number,
            message_record.contact_name or (trigger.contact_name if trigger else None),
            "Erro Meta 131049: Ecossistema saudável (repouso 48h)",
        )
        message_record.failure_resolution = "resting"
        message_record.failure_resolved_at = now
        return "resting"

    return "failed"


def _build_retry_components(message_record: models.MessageStatus, trigger: models.ScheduledTrigger):
    """Monta os componentes de template para o reenvio quando disponíveis."""
    if trigger.template_components:
        return trigger.template_components
    vars_list = [
        v for v in (
            message_record.var1,
            message_record.var2,
            message_record.var3,
            message_record.var4,
            message_record.var5,
        )
        if v is not None and str(v).strip() != ""
    ]
    if not vars_list:
        return None
    return [
        {
            "type": "body",
            "parameters": [{"type": "text", "text": str(val)} for val in vars_list],
        }
    ]


def _extract_error_reason(res: Optional[dict]) -> str:
    if not isinstance(res, dict):
        return "Erro desconhecido na Meta API"
    if res.get("detail"):
        return str(res["detail"])
    err = res.get("error")
    if err and not isinstance(err, bool):
        return str(err)
    return "Erro desconhecido na Meta API"


async def process_due_meta_retries(
    db: Session,
    batch_size: int = 50,
    client_factory=None,
) -> dict:
    """
    Processa mensagens em fila `status='retrying'` cujo `next_retry_at` já venceu,
    realizando o reenvio do template e atualizando contadores/status.
    """
    now = datetime.now(timezone.utc)
    due_messages = (
        db.query(models.MessageStatus)
        .filter(
            models.MessageStatus.status == "retrying",
            models.MessageStatus.next_retry_at.isnot(None),
            models.MessageStatus.next_retry_at <= now,
        )
        .order_by(models.MessageStatus.next_retry_at.asc(), models.MessageStatus.id.asc())
        .limit(batch_size)
        .all()
    )

    stats = {"processed": 0, "sent": 0, "requeued": 0, "failed": 0}
    if not due_messages:
        return stats

    if client_factory is None:
        from chatwoot_client import ChatwootClient
        client_factory = ChatwootClient

    clients_cache = {}
    for msg in due_messages:
        stats["processed"] += 1
        trigger = (
            db.query(models.ScheduledTrigger)
            .filter(models.ScheduledTrigger.id == msg.trigger_id)
            .first()
            if msg.trigger_id
            else None
        )
        if not trigger:
            msg.status = "failed"
            msg.next_retry_at = None
            msg.failure_reason = "Disparo original não encontrado para retentativa."
            stats["failed"] += 1
            continue

        tpl_name = msg.template_name or trigger.template_name
        if not tpl_name:
            msg.status = "failed"
            msg.next_retry_at = None
            msg.failure_reason = "Template não identificado para retentativa."
            stats["failed"] += 1
            continue

        if getattr(trigger, "is_stress_test", False):
            import random
            if random.random() < 0.80:
                res = {"messages": [{"id": f"wamid.SIM_RETRY_{msg.id}_{msg.retry_count}"}]}
            else:
                res = {"error": True, "detail": "(#131000) Algo deu errado (Erro do Servidor da Meta)"}
        else:
            if trigger.client_id not in clients_cache:
                clients_cache[trigger.client_id] = client_factory(client_id=trigger.client_id)
            cw = clients_cache[trigger.client_id]

            components = _build_retry_components(msg, trigger)
            try:
                res = await cw.send_template(
                    contact_phone=msg.phone_number,
                    template_name=tpl_name,
                    template_language=trigger.template_language or "pt_BR",
                    template_components=components,
                )
            except Exception as exc:
                logger.error(f"❌ [META_RETRY] Exceção ao reenviar msg #{msg.id}: {exc}")
                res = {"error": True, "detail": str(exc)}

        if res and not res.get("error"):
            raw_wamid = ""
            if isinstance(res.get("messages"), list) and res["messages"]:
                raw_wamid = res["messages"][0].get("id") or ""
            if not raw_wamid:
                raw_wamid = res.get("id") or ""
            new_wamid = str(raw_wamid).replace("wamid.", "")

            if new_wamid:
                msg.message_id = new_wamid
            msg.status = "sent"
            msg.next_retry_at = None
            msg.failure_reason = None

            trigger.total_sent = (trigger.total_sent or 0) + 1
            if not getattr(trigger, "is_bulk", False):
                trigger.status = "paused_waiting_delivery" if trigger.funnel_id else "completed"
                trigger.failure_reason = None

            stats["sent"] += 1
            logger.info(
                f"✅ [META_RETRY] Reenvio bem-sucedido para {msg.phone_number} "
                f"(Msg #{msg.id}, tentativa {msg.retry_count}/{msg.max_retries})."
            )
        else:
            err_reason = _extract_error_reason(res)
            action = apply_meta_failure_policy(db, msg, trigger, err_reason, client_id=trigger.client_id)
            if action == "retrying":
                stats["requeued"] += 1
            else:
                stats["failed"] += 1
                if getattr(trigger, "is_bulk", False):
                    trigger.total_failed = (trigger.total_failed or 0) + 1

    db.commit()

    # Notificar frontend em tempo real para triggers que tiveram retentativa processada
    notified_trigger_ids = {m.trigger_id for m in due_messages if m.trigger_id}
    if notified_trigger_ids:
        try:
            from services.bulk_simulation import notify_progress
            for tid in notified_trigger_ids:
                await notify_progress(tid, force=True)
        except Exception as exc_notif:
            logger.warning(f"⚠️ [META_RETRY] Falha ao notificar progresso via WebSocket: {exc_notif}")

    return stats
