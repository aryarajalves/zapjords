from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

import models
import schemas
from database import Base, auto_migrate
from routers.schedules import (
    create_recurring_schedule,
    trigger_recurring_manual,
    update_recurring_schedule,
)
from scripts.database.add_recurring_ab_test_columns import migrate as run_recurring_ab_migration


@pytest.fixture
def rec_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    yield session, engine
    session.close()
    engine.dispose()


def test_recurring_ab_migration_idempotent():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    auto_migrate(engine)
    run_recurring_ab_migration(engine)
    run_recurring_ab_migration(engine)

    insp = inspect(engine)
    cols = [c["name"] for c in insp.get_columns("recurring_triggers")]
    assert "ab_test_config" in cols
    assert "abort_on_utility_to_marketing" in cols
    engine.dispose()


def test_create_and_update_recurring_with_ab_test_and_template_swap(rec_db):
    session, _ = rec_db
    client = models.Client(name="Cliente Rec AB", is_active=True)
    session.add(client)
    session.commit()
    fake_user = MagicMock(id=1, role="admin")

    # 1. Rejeita templates duplicados na criação
    bad_payload = schemas.RecurringTriggerCreate(
        frequency="weekly",
        days_of_week=[{"day": 0, "time": "09:00"}],
        scheduled_time="09:00",
        ab_test_config={
            "enabled": True,
            "variants": [
                {"key": "A", "template_name": "tpl_igual", "weight": 50},
                {"key": "B", "template_name": "tpl_igual", "weight": 50},
            ],
        },
    )
    with pytest.raises(HTTPException) as exc:
        create_recurring_schedule(bad_payload, x_client_id=str(client.id), db=session, current_user=fake_user)
    assert exc.value.status_code == 400

    # 2. Cria com sucesso com 2 variantes
    ok_payload = schemas.RecurringTriggerCreate(
        frequency="weekly",
        days_of_week=[{"day": 0, "time": "09:00"}],
        scheduled_time="09:00",
        contacts_list=[{"phone": "5511999990001", "name": "Ana"}],
        ab_test_config={
            "enabled": True,
            "variants": [
                {"key": "A", "template_name": "tpl_util_a", "weight": 50},
                {"key": "B", "template_name": "tpl_util_b", "weight": 50},
            ],
        },
        abort_on_utility_to_marketing=True,
    )
    created = create_recurring_schedule(ok_payload, x_client_id=str(client.id), db=session, current_user=fake_user)
    assert created.template_name == "tpl_util_a"
    assert created.ab_test_config["enabled"] is True
    assert len(created.ab_test_config["variants"]) == 2
    assert created.abort_on_utility_to_marketing is True

    # 3. Troca de template via PATCH (ex.: após bloqueio de tpl_util_a)
    upd_payload = schemas.RecurringTriggerUpdate(
        ab_test_config={
            "enabled": True,
            "variants": [
                {"key": "A", "template_name": "tpl_util_novo", "weight": 60},
                {"key": "B", "template_name": "tpl_util_b", "weight": 40},
            ],
        }
    )
    updated = update_recurring_schedule(
        created.id, upd_payload, x_client_id=str(client.id), db=session, current_user=fake_user
    )
    assert updated.template_name == "tpl_util_novo"
    assert updated.ab_test_config["variants"][0]["template_name"] == "tpl_util_novo"
    assert updated.ab_test_config["variants"][0]["weight"] == 60.0


@pytest.mark.asyncio
async def test_trigger_recurring_manual_resets_ab_state_and_attaches_utility_guard(rec_db):
    session, _ = rec_db
    client = models.Client(name="Cliente Rec Trigger", is_active=True)
    session.add(client)
    session.commit()

    session.add(
        models.WhatsAppTemplateCache(
            id="rec_tpl_a", client_id=client.id, name="tpl_u_1", language="pt_BR", category="UTILITY", body="A"
        )
    )
    session.add(
        models.WhatsAppTemplateCache(
            id="rec_tpl_b", client_id=client.id, name="tpl_u_2", language="pt_BR", category="UTILITY", body="B"
        )
    )
    rt = models.RecurringTrigger(
        client_id=client.id,
        frequency="weekly",
        scheduled_time="09:00",
        template_name="tpl_u_1",
        contacts_list=[{"phone": "5511999990001", "name": "Ana"}],
        ab_test_config={
            "enabled": True,
            "variants": [
                {"key": "A", "template_name": "tpl_u_1", "weight": 50, "status": "blocked", "blocked_reason": "#132015"},
                {"key": "B", "template_name": "tpl_u_2", "weight": 50, "status": "active"},
            ],
            "failover_events": [{"variant": "A", "reason": "#132015"}],
        },
        abort_on_utility_to_marketing=True,
    )
    session.add(rt)
    session.commit()

    fake_user = MagicMock(id=1, role="admin")
    resp = await trigger_recurring_manual(rt.id, x_client_id=str(client.id), db=session, current_user=fake_user)
    trig = session.query(models.ScheduledTrigger).get(resp["trigger_id"])

    assert trig is not None
    assert trig.ab_test_config["enabled"] is True
    assert all(v["status"] == "active" for v in trig.ab_test_config["variants"])
    assert trig.ab_test_config["failover_events"] == []
    assert trig.processed_data["utility_guard"]["enabled"] is True
    assert set(trig.processed_data["utility_guard"]["guarded_templates"]) == {"tpl_u_1", "tpl_u_2"}


@pytest.mark.asyncio
async def test_create_recurring_paused_does_not_dispatch_or_trigger_in_scheduler(rec_db):
    from datetime import datetime, timedelta, timezone
    from unittest.mock import patch
    from routers.schedules import create_recurring_schedule
    from services.scheduler.recurring_processor import process_recurring_triggers

    session, _ = rec_db
    client = models.Client(name="Cliente Rec Pausado", is_active=True)
    session.add(client)
    session.commit()

    payload = schemas.RecurringTriggerCreate(
        frequency="weekly",
        days_of_week=[{"day": 1, "time": "09:00"}],
        scheduled_time="09:00",
        template_name="tpl_pausado",
        contacts_list=[{"phone": "5511999990001", "name": "Ana"}],
        is_active=False,
    )
    fake_user = MagicMock(id=1, role="admin")
    created = create_recurring_schedule(
        rt_data=payload,
        x_client_id=str(client.id),
        db=session,
        current_user=fake_user,
    )

    assert created.id is not None
    assert created.is_active is False
    # Nenhuma execução criada na hora
    assert session.query(models.ScheduledTrigger).filter_by(recurring_trigger_id=created.id).count() == 0

    # Mesmo se next_run_at já tiver passado, o scheduler NÃO deve disparar pois is_active == False
    now_utc = datetime.now(timezone.utc)
    created.next_run_at = now_utc - timedelta(minutes=5)
    session.commit()

    await process_recurring_triggers(session, now_utc)

    assert session.query(models.ScheduledTrigger).filter_by(recurring_trigger_id=created.id).count() == 0
