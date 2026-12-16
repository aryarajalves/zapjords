from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import models
from database import Base
from services.bulk import process_bulk_send
from services.bulk_ab_test import normalize_ab_test_config
from services.bulk_utility_guard import (
    build_utility_guard_config,
    enforce_utility_guard_before_batch,
    handle_meta_pricing_marketing_detected,
    handle_meta_template_category_update,
)


class _NonClosingSession:
    def __init__(self, session):
        self._session = session

    def close(self):
        pass

    def __getattr__(self, name):
        return getattr(self._session, name)


@pytest.fixture
def ug_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    yield session
    session.close()
    engine.dispose()


def test_build_utility_guard_only_watches_utility_templates_in_mixed_ab(ug_db):
    ab_cfg = normalize_ab_test_config({
        "enabled": True,
        "variants": [
            {"key": "A", "template_name": "tpl_util_a", "category": "UTILITY", "weight": 50},
            {"key": "B", "template_name": "tpl_mkt_b", "category": "MARKETING", "weight": 50},
        ],
    })
    # preserva category antes de passar
    ab_cfg["variants"][0]["category"] = "UTILITY"
    ab_cfg["variants"][1]["category"] = "MARKETING"

    guard = build_utility_guard_config(enabled=True, ab_config=ab_cfg, db=ug_db, client_id=1)
    assert guard is not None
    assert guard["enabled"] is True
    assert guard["guarded_templates"] == ["tpl_util_a"]


def test_layer1_single_dispatch_aborts_when_cached_category_becomes_marketing(ug_db):
    client = models.Client(name="Cliente UG1", is_active=True)
    ug_db.add(client)
    ug_db.commit()

    ug_db.add(
        models.WhatsAppTemplateCache(
            id="tpl_cache_1",
            client_id=client.id,
            name="tpl_util_1",
            language="pt_BR",
            category="MARKETING",
            body="Aviso",
        )
    )
    trig = models.ScheduledTrigger(
        client_id=client.id,
        template_name="tpl_util_1",
        status="processing",
        is_bulk=True,
        processed_data={
            "utility_guard": {
                "enabled": True,
                "guarded_templates": ["tpl_util_1"],
                "tripped_templates": {},
            }
        },
    )
    ug_db.add(trig)
    ug_db.commit()

    aborted = enforce_utility_guard_before_batch(ug_db, trig, None, "tpl_util_1", client.id)
    assert aborted is True
    ug_db.refresh(trig)
    assert trig.status == "aborted"
    assert "reclassificado pela Meta de Utilidade para Marketing" in (trig.failure_reason or "")


def test_layer2_webhook_category_update_blocks_only_affected_ab_variant_then_aborts_if_all_fall(ug_db):
    client = models.Client(name="Cliente UG2", is_active=True)
    ug_db.add(client)
    ug_db.commit()

    ug_db.add(models.AppConfig(client_id=client.id, key="WA_BUSINESS_ACCOUNT_ID", value="waba_999"))
    ug_db.add(
        models.WhatsAppTemplateCache(
            id="tpl_a_id", client_id=client.id, name="tpl_u_a", language="pt_BR", category="UTILITY", body="A"
        )
    )
    ug_db.add(
        models.WhatsAppTemplateCache(
            id="tpl_b_id", client_id=client.id, name="tpl_u_b", language="pt_BR", category="UTILITY", body="B"
        )
    )
    ab_cfg = normalize_ab_test_config({
        "enabled": True,
        "variants": [
            {"key": "A", "template_name": "tpl_u_a", "weight": 50},
            {"key": "B", "template_name": "tpl_u_b", "weight": 50},
        ],
    })
    trig = models.ScheduledTrigger(
        client_id=client.id,
        template_name="tpl_u_a",
        status="processing",
        is_bulk=True,
        ab_test_config=ab_cfg,
        processed_data={
            "utility_guard": {
                "enabled": True,
                "guarded_templates": ["tpl_u_a", "tpl_u_b"],
                "tripped_templates": {},
            }
        },
    )
    ug_db.add(trig)
    ug_db.commit()

    # 1. Webhook Meta avisa que tpl_u_a virou MARKETING -> bloqueia só Variante A, disparo continua processing!
    payload_a = {
        "entry": [{
            "id": "waba_999",
            "changes": [{
                "field": "message_template_category_update",
                "value": {"message_template_name": "tpl_u_a", "new_category": "MARKETING"},
            }],
        }]
    }
    count_a = handle_meta_template_category_update(ug_db, payload_a)
    assert count_a == 1
    ug_db.refresh(trig)
    assert trig.status == "processing"
    var_a = next(v for v in trig.ab_test_config["variants"] if v["key"] == "A")
    var_b = next(v for v in trig.ab_test_config["variants"] if v["key"] == "B")
    assert var_a["status"] == "blocked"
    assert var_b["status"] == "active"

    # 2. Webhook Meta avisa que tpl_u_b também virou MARKETING -> agora aborta 100% com explicação!
    payload_b = {
        "entry": [{
            "id": "waba_999",
            "changes": [{
                "field": "message_template_category_update",
                "value": {"message_template_name": "tpl_u_b", "new_category": "MARKETING"},
            }],
        }]
    }
    count_b = handle_meta_template_category_update(ug_db, payload_b)
    assert count_b == 1
    ug_db.refresh(trig)
    assert trig.status == "aborted"
    assert "Proteção Utilidade" in (trig.failure_reason or "")


def test_layer3_realtime_pricing_marketing_trips_guard(ug_db):
    client = models.Client(name="Cliente UG3", is_active=True)
    ug_db.add(client)
    ug_db.commit()

    trig = models.ScheduledTrigger(
        client_id=client.id,
        template_name="tpl_util_live",
        status="processing",
        is_bulk=True,
        processed_data={
            "utility_guard": {
                "enabled": True,
                "guarded_templates": ["tpl_util_live"],
                "tripped_templates": {},
            }
        },
    )
    ug_db.add(trig)
    ug_db.commit()

    msg = models.MessageStatus(
        trigger_id=trig.id,
        message_id="wamid_pricing_1",
        phone_number="5511999990001",
        status="delivered",
        template_name="tpl_util_live",
    )
    ug_db.add(msg)
    ug_db.commit()

    tripped = handle_meta_pricing_marketing_detected(ug_db, trig, msg, "marketing")
    assert tripped is True
    assert trig.status == "aborted"
    assert "pricing_tempo_real" in (trig.failure_reason or "")


@pytest.mark.asyncio
async def test_stress_test_simulate_utility_to_marketing_failover_and_full_abort(ug_db):
    client = models.Client(name="Cliente Stress UG", is_active=True)
    ug_db.add(client)
    ug_db.commit()

    ab_cfg = normalize_ab_test_config({
        "enabled": True,
        "variants": [
            {"key": "A", "template_name": "util_a", "weight": 50},
            {"key": "B", "template_name": "util_b", "weight": 50},
        ],
    })
    contacts = [
        {"phone": "5511977770001", "name": "L1"},
        {"phone": "5511977770002", "name": "L2"},
        {"phone": "5511977770003", "name": "L3"},
        {"phone": "5511977770004", "name": "L4"},
    ]
    trig = models.ScheduledTrigger(
        client_id=client.id,
        template_name="util_a",
        template_language="pt_BR",
        status="processing",
        is_bulk=True,
        is_stress_test=True,
        product_name="SCALE_TEST",
        contacts_list=contacts,
        total_contacts=len(contacts),
        delay_seconds=0,
        concurrency_limit=2,
        ab_test_config=ab_cfg,
        processed_data={
            "utility_guard": {"enabled": True, "guarded_templates": ["util_a", "util_b"], "tripped_templates": {}},
            "ab_simulate_utility_to_marketing": {"mode": "variant", "variant": "A", "after_sent": 1},
        },
    )
    ug_db.add(trig)
    ug_db.commit()

    async def always_ok(chatwoot, phone, trigger_id, tpl_name, lang, **kwargs):
        return {"type": "TEMPLATE", "result": {"messages": [{"id": f"wamid.ug_{tpl_name}_{phone}"}]}}

    wrapped = _NonClosingSession(ug_db)
    with (
        patch("services.bulk.SessionLocal", return_value=wrapped),
        patch("services.bulk.ChatwootClient", return_value=MagicMock(simulate=True)),
        patch("services.bulk.resolve_template_body_with_sync", new_callable=AsyncMock, return_value=("Oi", {"quick_replies": [], "has_special_buttons": False})),
        patch("services.bulk.send_smart_message", side_effect=always_ok),
        patch("services.bulk.simulate_lifecycle", new_callable=AsyncMock),
        patch("services.bulk.rabbitmq.publish_event", new_callable=AsyncMock),
        patch("services.bulk.random.shuffle", side_effect=lambda x: None),
        patch("services.triggers_service.reconcile_trigger_stats_logic", new_callable=AsyncMock),
    ):
        await process_bulk_send(trig.id, "util_a", contacts, delay=0, concurrency=2, db=wrapped)

    ug_db.refresh(trig)
    assert trig.status == "completed"
    var_a = next(v for v in trig.ab_test_config["variants"] if v["key"] == "A")
    var_b = next(v for v in trig.ab_test_config["variants"] if v["key"] == "B")
    assert var_a["status"] == "blocked"
    assert "Utilidade para Marketing" in (var_a["blocked_reason"] or "")
    assert var_b["status"] == "active"
    assert var_a["rescued_from"] == 1
    assert var_b["rescued_to"] == 1
