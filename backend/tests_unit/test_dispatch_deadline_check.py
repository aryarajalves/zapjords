"""Prazo limite do disparo checado a cada minuto + entrega tardia de mensagem abortada (17/12/2026)."""
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

import models
import services.scheduler.deadline_check as deadline_check
from services.scheduler.deadline_check import run_dispatch_deadline_check


def _now():
    return datetime.now(timezone.utc)


@pytest.mark.asyncio
async def test_sem_nada_vencido_sai_sem_alterar(db_session):
    tr = models.ScheduledTrigger(client_id=1, template_name="t", status="queued", is_bulk=True,
                                 scheduled_time=_now() + timedelta(hours=1),
                                 max_dispatch_time=_now() + timedelta(hours=2))
    db_session.add(tr)
    db_session.commit()

    result = await run_dispatch_deadline_check(db_session=db_session)

    assert result == {"queued_aborted": 0, "messages_failed": 0}
    db_session.refresh(tr)
    assert tr.status == "queued"


@pytest.mark.asyncio
async def test_aborta_agendado_com_prazo_vencido(db_session):
    tr = models.ScheduledTrigger(client_id=1, template_name="t", status="queued", is_bulk=True,
                                 scheduled_time=_now() + timedelta(minutes=10),
                                 max_dispatch_time=_now() - timedelta(minutes=1))
    db_session.add(tr)
    db_session.commit()

    result = await run_dispatch_deadline_check(db_session=db_session)

    db_session.refresh(tr)
    assert result["queued_aborted"] == 1
    assert tr.status == "aborted"


@pytest.mark.asyncio
async def test_marca_falha_mensagem_presa_na_meta_apos_prazo(db_session):
    tr = models.ScheduledTrigger(client_id=1, template_name="t", status="completed", is_bulk=True,
                                 max_dispatch_time=_now() - timedelta(minutes=1), total_failed=0)
    db_session.add(tr)
    db_session.commit()
    ms = models.MessageStatus(trigger_id=tr.id, message_id=f"m_{uuid.uuid4()}", phone_number="5511999990001",
                              status="sent", delivered_counted=False, read_counted=False,
                              timestamp=_now() - timedelta(minutes=5))
    db_session.add(ms)
    db_session.commit()

    result = await run_dispatch_deadline_check(db_session=db_session)

    db_session.refresh(ms)
    db_session.refresh(tr)
    assert result["messages_failed"] == 1
    assert ms.status == "failed"
    assert ms.failure_reason == deadline_check.REASON_DEADLINE
    assert tr.total_failed == 1


@pytest.mark.asyncio
async def test_roda_no_maximo_uma_vez_por_minuto_no_scheduler():
    deadline_check._last_run_minute = None
    db_mock = MagicMock()
    db_mock.query.return_value.filter.return_value.first.return_value = None
    db_mock.query.return_value.join.return_value.filter.return_value.first.return_value = None
    with patch.object(deadline_check, "SessionLocal", return_value=db_mock) as mock_session:
        await run_dispatch_deadline_check()
        await run_dispatch_deadline_check()
    assert mock_session.call_count == 1


@pytest.mark.asyncio
async def test_entrega_tardia_de_mensagem_abortada_limpa_motivo(db_session):
    from worker import handle_whatsapp_event

    orig_execute = db_session.execute

    def mock_execute(statement, params=None, *args, **kwargs):
        if "pg_advisory_xact_lock" in str(statement):
            return MagicMock()
        return orig_execute(statement, params, *args, **kwargs)
    db_session.execute = mock_execute

    with patch("core.worker.handlers.whatsapp.SessionLocal", return_value=db_session):
        tr = models.ScheduledTrigger(client_id=1, template_name="t", status="completed", is_bulk=True)
        db_session.add(tr)
        db_session.commit()
        msg_id = f"late_{uuid.uuid4()}"
        ms = models.MessageStatus(trigger_id=tr.id, message_id=msg_id, phone_number="5511999990002",
                                  status="failed", failure_reason=deadline_check.REASON_24H)
        db_session.add(ms)
        db_session.commit()

        event = {"entry": [{"changes": [{"value": {"statuses": [{
            "id": f"wamid.{msg_id}", "status": "delivered", "recipient_id": "5511999990002",
        }]}}]}]}
        await handle_whatsapp_event(event)
        db_session.commit()

        ms = db_session.query(models.MessageStatus).filter_by(message_id=msg_id).first()
        tr = db_session.query(models.ScheduledTrigger).filter_by(id=tr.id).first()
        assert ms.status == "delivered"
        assert ms.failure_reason is None
        assert (tr.total_failed or 0) == 0
        assert tr.total_delivered == 1
