from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy.orm import Session

import models
from services.meta_failure_policy import (
    META_ECOSYSTEM_RESTING_HOURS,
    META_RETRY_DELAY_MINUTES,
    META_RETRY_MAX_ATTEMPTS,
    apply_meta_failure_policy,
    process_due_meta_retries,
)
from services.webhook_delivery_status import enrich_webhook_history_whatsapp_delivery


def test_meta_server_error_schedules_retry_1_of_3(db_session: Session):
    client = models.Client(name="Cliente Meta Retry 1")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    trigger = models.ScheduledTrigger(
        client_id=client.id,
        contact_phone="5511999990001",
        template_name="welcome_message",
        status="completed",
        is_bulk=True,
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    msg = models.MessageStatus(
        trigger_id=trigger.id,
        phone_number="5511999990001",
        status="sent",
        template_name="welcome_message",
    )
    db_session.add(msg)
    db_session.commit()

    before = datetime.now(timezone.utc)
    action = apply_meta_failure_policy(
        db_session, msg, trigger, "Erro Meta 131000: Something went wrong", client_id=client.id
    )

    assert action == "retrying"
    assert msg.status == "retrying"
    assert msg.retry_count == 1
    assert msg.max_retries == META_RETRY_MAX_ATTEMPTS
    assert msg.next_retry_at is not None
    assert msg.next_retry_at >= before + timedelta(minutes=META_RETRY_DELAY_MINUTES - 1)
    assert "Tentativa 1/3" in msg.failure_reason


def test_meta_server_error_exhausts_after_3_attempts(db_session: Session):
    client = models.Client(name="Cliente Meta Retry Exhaust")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    trigger = models.ScheduledTrigger(
        client_id=client.id,
        contact_phone="5511999990002",
        template_name="welcome_message",
        status="retrying",
        is_bulk=False,
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    msg = models.MessageStatus(
        trigger_id=trigger.id,
        phone_number="5511999990002",
        status="retrying",
        retry_count=3,
        max_retries=3,
        next_retry_at=datetime.now(timezone.utc),
    )
    db_session.add(msg)
    db_session.commit()

    action = apply_meta_failure_policy(
        db_session, msg, trigger, "(#2) Service temporarily unavailable", client_id=client.id
    )

    assert action == "failed"
    assert msg.status == "failed"
    assert msg.next_retry_at is None
    assert "Falhou após 3/3 tentativas" in msg.failure_reason
    assert trigger.status == "failed"


def test_meta_131026_blocks_contact_in_blacklist(db_session: Session):
    client = models.Client(name="Cliente Meta 131026")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    trigger = models.ScheduledTrigger(
        client_id=client.id,
        contact_phone="5511988887777",
        contact_name="Contato Undeliverable",
        template_name="welcome_message",
        is_bulk=True,
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    msg = models.MessageStatus(
        trigger_id=trigger.id,
        phone_number="5511988887777",
        contact_name="Contato Undeliverable",
        status="failed",
    )
    db_session.add(msg)
    db_session.commit()

    action = apply_meta_failure_policy(
        db_session, msg, trigger, "Erro Meta 131026: Message undeliverable", client_id=client.id
    )
    db_session.commit()

    assert action == "blocked"
    assert msg.failure_resolution == "blocked"
    assert msg.failure_resolved_at is not None

    blocked = db_session.query(models.BlockedContact).filter(
        models.BlockedContact.client_id == client.id,
        models.BlockedContact.phone == "5511988887777",
    ).first()
    assert blocked is not None
    assert "131026" in blocked.reason


def test_meta_131049_puts_contact_in_resting_48h_without_shortening(db_session: Session):
    client = models.Client(name="Cliente Meta 131049")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    trigger = models.ScheduledTrigger(
        client_id=client.id,
        contact_phone="5511977776666",
        contact_name="Contato Ecossistema",
        template_name="welcome_message",
        is_bulk=True,
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    msg = models.MessageStatus(
        trigger_id=trigger.id,
        phone_number="5511977776666",
        status="failed",
    )
    db_session.add(msg)
    db_session.commit()

    before = datetime.now(timezone.utc)
    action = apply_meta_failure_policy(
        db_session, msg, trigger, "Erro Meta 131049: healthy ecosystem engagement", client_id=client.id
    )
    db_session.commit()

    assert action == "resting"
    assert msg.failure_resolution == "resting"

    resting = db_session.query(models.RestingContact).filter(
        models.RestingContact.client_id == client.id,
        models.RestingContact.phone == "5511977776666",
    ).first()
    assert resting is not None
    exp = resting.expires_at.replace(tzinfo=timezone.utc) if resting.expires_at.tzinfo is None else resting.expires_at
    assert exp >= before + timedelta(hours=META_ECOSYSTEM_RESTING_HOURS - 1)

    # Se já tiver um repouso maior (72h), não encurta para 48h
    longer_exp = datetime.now(timezone.utc) + timedelta(hours=72)
    resting.expires_at = longer_exp
    db_session.commit()

    apply_meta_failure_policy(
        db_session, msg, trigger, "Erro Meta 131049: healthy ecosystem engagement", client_id=client.id
    )
    db_session.commit()
    db_session.refresh(resting)
    exp_after = resting.expires_at.replace(tzinfo=timezone.utc) if resting.expires_at.tzinfo is None else resting.expires_at
    assert exp_after >= longer_exp - timedelta(seconds=5)


@pytest.mark.asyncio
async def test_process_due_meta_retries_resends_and_preserves_retry_count(db_session: Session):
    client = models.Client(name="Cliente Meta Worker Retry")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    trigger = models.ScheduledTrigger(
        client_id=client.id,
        contact_phone="5511966665555",
        template_name="welcome_message",
        template_language="pt_BR",
        status="retrying",
        is_bulk=False,
        total_sent=0,
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    due_msg = models.MessageStatus(
        trigger_id=trigger.id,
        phone_number="5511966665555",
        status="retrying",
        retry_count=2,
        max_retries=3,
        next_retry_at=datetime.now(timezone.utc) - timedelta(seconds=10),
        template_name="welcome_message",
    )
    db_session.add(due_msg)
    db_session.commit()

    class FakeClient:
        def __init__(self, client_id):
            self.client_id = client_id

        async def send_template(self, **kwargs):
            return {"messages": [{"id": "wamid.RETRY_OK_123"}]}

    stats = await process_due_meta_retries(db_session, batch_size=10, client_factory=FakeClient)

    assert stats["processed"] == 1
    assert stats["sent"] == 1

    db_session.refresh(due_msg)
    db_session.refresh(trigger)
    assert due_msg.status == "sent"
    assert due_msg.message_id == "RETRY_OK_123"
    assert due_msg.retry_count == 2
    assert due_msg.next_retry_at is None
    assert due_msg.failure_reason is None
    assert trigger.status == "completed"
    assert trigger.total_sent == 1


def test_webhook_history_exposes_retrying_and_retry_count_after_delivery(db_session: Session):
    client = models.Client(name="Cliente Webhook Retry Badge")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    integ = models.WebhookIntegration(
        client_id=client.id,
        name="Integ Retry",
        platform="hotmart",
    )
    db_session.add(integ)
    db_session.commit()
    db_session.refresh(integ)

    trig_retrying = models.ScheduledTrigger(
        client_id=client.id,
        integration_id=str(integ.id),
        contact_phone="5511955551111",
        template_name="tpl_retry",
        status="retrying",
        is_bulk=False,
    )
    trig_delivered = models.ScheduledTrigger(
        client_id=client.id,
        integration_id=str(integ.id),
        contact_phone="5511955552222",
        template_name="tpl_ok",
        status="completed",
        is_bulk=False,
    )
    db_session.add_all([trig_retrying, trig_delivered])
    db_session.commit()
    db_session.refresh(trig_retrying)
    db_session.refresh(trig_delivered)

    ms1 = models.MessageStatus(
        trigger_id=trig_retrying.id,
        phone_number="5511955551111",
        status="retrying",
        retry_count=1,
        max_retries=3,
        next_retry_at=datetime.now(timezone.utc) + timedelta(minutes=3),
        failure_reason="(#131000) Algo deu errado (Tentativa 1/3 agendada em 3 min)",
    )
    ms2 = models.MessageStatus(
        trigger_id=trig_delivered.id,
        phone_number="5511955552222",
        status="delivered",
        delivered_counted=True,
        retry_count=2,
        max_retries=3,
    )
    db_session.add_all([ms1, ms2])

    h1 = models.WebhookHistory(
        integration_id=integ.id,
        payload={},
        processed_data={"trigger_id": trig_retrying.id, "phone": "5511955551111"},
        status="processed",
    )
    h2 = models.WebhookHistory(
        integration_id=integ.id,
        payload={},
        processed_data={"trigger_id": trig_delivered.id, "phone": "5511955552222"},
        status="processed",
    )
    db_session.add_all([h1, h2])
    db_session.commit()

    enrich_webhook_history_whatsapp_delivery(db_session, integ.id, [h1, h2])

    assert h1.whatsapp_delivery["status"] == "retrying"
    assert h1.whatsapp_delivery["retry_count"] == 1
    assert h1.whatsapp_delivery["max_retries"] == 3
    assert "Aguardando reenvio (1/3)" in h1.whatsapp_delivery["label"]

    assert h2.whatsapp_delivery["status"] == "delivered"
    assert h2.whatsapp_delivery["delivered"] is True
    assert h2.whatsapp_delivery["retry_count"] == 2
    assert h2.whatsapp_delivery["max_retries"] == 3


def test_meta_131030_invalid_number_blocks_in_blacklist(db_session: Session):
    client = models.Client(name="Cliente Meta 131030")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    trigger = models.ScheduledTrigger(
        client_id=client.id,
        contact_phone="5511944443333",
        template_name="welcome_message",
        is_bulk=True,
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    msg = models.MessageStatus(
        trigger_id=trigger.id,
        phone_number="5511944443333",
        status="failed",
    )
    db_session.add(msg)
    db_session.commit()

    action = apply_meta_failure_policy(
        db_session, msg, trigger, "Erro Meta 131030: Not a valid WhatsApp number", client_id=client.id
    )
    db_session.commit()

    assert action == "blocked"
    assert msg.failure_resolution == "blocked"


@pytest.mark.asyncio
async def test_process_due_meta_retries_simulates_stress_test(db_session: Session, monkeypatch):
    client = models.Client(name="Cliente Stress Retry")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    trigger = models.ScheduledTrigger(
        client_id=client.id,
        contact_phone="12121000001",
        template_name="welcome_message",
        status="processing",
        is_bulk=True,
        is_stress_test=True,
        total_sent=0,
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    msg = models.MessageStatus(
        trigger_id=trigger.id,
        phone_number="12121000001",
        status="retrying",
        retry_count=1,
        max_retries=3,
        next_retry_at=datetime.now(timezone.utc) - timedelta(seconds=5),
        template_name="welcome_message",
    )
    db_session.add(msg)
    db_session.commit()

    import random
    monkeypatch.setattr(random, "random", lambda: 0.1)  # força caminho de sucesso simulado (< 0.80)

    stats = await process_due_meta_retries(db_session, batch_size=10)
    assert stats["processed"] == 1
    assert stats["sent"] == 1
    db_session.refresh(msg)
    assert msg.status == "sent"
    assert msg.message_id.startswith("SIM_RETRY_")
    assert msg.retry_count == 1


@pytest.mark.asyncio
async def test_stress_test_phone_region_selector(db_session: Session, monkeypatch):
    from unittest.mock import AsyncMock
    from routers.triggers.stress_test import start_stress_test, rabbitmq

    monkeypatch.setattr(rabbitmq, "publish", AsyncMock())

    client = models.Client(name="Cliente Stress Region")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)
    user = models.User(email="stress_region@test.com", hashed_password="hash", role="super_admin")
    db_session.add(user)
    db_session.commit()

    await start_stress_test(
        payload={"template_name": "welcome_message", "number_of_contacts": 4, "phone_region": "international"},
        x_client_id=client.id,
        db=db_session,
        current_user=user,
    )
    trig_intl = db_session.query(models.ScheduledTrigger).order_by(models.ScheduledTrigger.id.desc()).first()
    assert all(not c["phone"].startswith("55") for c in trig_intl.contacts_list)

    await start_stress_test(
        payload={"template_name": "welcome_message", "number_of_contacts": 4, "phone_region": "brazil"},
        x_client_id=client.id,
        db=db_session,
        current_user=user,
    )
    trig_br = db_session.query(models.ScheduledTrigger).order_by(models.ScheduledTrigger.id.desc()).first()
    assert all(c["phone"].startswith("55") for c in trig_br.contacts_list)

    await start_stress_test(
        payload={"template_name": "welcome_message", "number_of_contacts": 4, "phone_region": "mixed"},
        x_client_id=client.id,
        db=db_session,
        current_user=user,
    )
    trig_mix = db_session.query(models.ScheduledTrigger).order_by(models.ScheduledTrigger.id.desc()).first()
    assert trig_mix.contacts_list[0]["phone"].startswith("55")
    assert not trig_mix.contacts_list[1]["phone"].startswith("55")
    assert trig_mix.contacts_list[2]["phone"].startswith("55")
    assert not trig_mix.contacts_list[3]["phone"].startswith("55")


@pytest.mark.asyncio
async def test_get_trigger_messages_supports_limit_500(db_session: Session):
    from routers.triggers.details import get_trigger_messages

    client = models.Client(name="Cliente Limit 500")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    user = models.User(email="limit500@test.com", hashed_password="hash", role="admin")
    trigger = models.ScheduledTrigger(
        client_id=client.id,
        template_name="welcome_message",
        status="completed",
        is_bulk=True,
        total_contacts=120,
        total_delivered=120,
    )
    db_session.add_all([user, trigger])
    db_session.commit()
    db_session.refresh(trigger)

    msgs = [
        models.MessageStatus(
            trigger_id=trigger.id,
            phone_number=f"551199000{1000 + i}",
            status="delivered",
            delivered_counted=True,
        )
        for i in range(120)
    ]
    db_session.add_all(msgs)
    db_session.commit()

    res = await get_trigger_messages(
        trigger_id=trigger.id,
        status_filter="delivered",
        limit=500,
        skip=0,
        client_id=client.id,
        db=db_session,
        current_user=user,
    )
    assert res["total"] == 120
    assert len(res["items"]) == 120


@pytest.mark.asyncio
async def test_get_trigger_messages_counts_remaining_zero_with_retrying(db_session: Session):
    from routers.triggers.details import get_trigger_messages

    client = models.Client(name="Cliente Remaining Zero")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    user = models.User(email="remzero@test.com", hashed_password="hash", role="admin")
    trigger = models.ScheduledTrigger(
        client_id=client.id,
        template_name="welcome_message",
        status="completed",
        is_bulk=True,
        total_contacts=5,
        total_sent=2,
        total_failed=1,
        total_blocked=0,
        total_skipped=0,
    )
    db_session.add_all([user, trigger])
    db_session.commit()
    db_session.refresh(trigger)

    msgs = [
        models.MessageStatus(trigger_id=trigger.id, phone_number="5511990000001", status="sent"),
        models.MessageStatus(trigger_id=trigger.id, phone_number="5511990000002", status="sent"),
        models.MessageStatus(trigger_id=trigger.id, phone_number="5511990000003", status="failed"),
        models.MessageStatus(trigger_id=trigger.id, phone_number="5511990000004", status="retrying", retry_count=1),
        models.MessageStatus(trigger_id=trigger.id, phone_number="5511990000005", status="retrying", retry_count=1),
    ]
    db_session.add_all(msgs)
    db_session.commit()

    res = await get_trigger_messages(
        trigger_id=trigger.id,
        status_filter=None,
        limit=20,
        skip=0,
        client_id=client.id,
        db=db_session,
        current_user=user,
    )
    assert res["counts"]["retrying"] == 2
    assert res["counts"]["remaining"] == 0
