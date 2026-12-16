from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

import models
from database import Base, auto_migrate
from scripts.database.add_ab_test_columns import migrate as run_ab_migration
from services.bulk import process_bulk_send
from services.bulk_ab_test import (
    SmoothWeightedSelector,
    compute_ab_test_stats,
    is_template_blocked_error,
    mark_ab_variant_blocked,
    normalize_ab_test_config,
)


class _NonClosingSession:
    """Wrapper de sessão SQLite em memória para testes de process_bulk_send."""

    def __init__(self, session):
        self._session = session

    def close(self):
        pass

    def __getattr__(self, name):
        return getattr(self._session, name)


@pytest.fixture
def ab_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    yield session, engine
    session.close()
    engine.dispose()


def test_ab_migration_and_auto_migrate_idempotent():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    auto_migrate(engine)
    run_ab_migration(engine)
    # Segunda execução idempotente
    run_ab_migration(engine)

    insp = inspect(engine)
    st_cols = [c["name"] for c in insp.get_columns("scheduled_triggers")]
    ms_cols = [c["name"] for c in insp.get_columns("message_status")]
    assert "ab_test_config" in st_cols
    assert "ab_variant" in ms_cols
    engine.dispose()


def test_normalize_ab_test_config_validates_and_normalizes_weights():
    with pytest.raises(ValueError):
        normalize_ab_test_config({
            "enabled": True,
            "variants": [{"key": "A", "template_name": "tpl_only_one", "weight": 100}],
        })

    with pytest.raises(ValueError, match="mesmo template"):
        normalize_ab_test_config({
            "enabled": True,
            "variants": [
                {"key": "A", "template_name": "tpl_duplicado", "weight": 50},
                {"key": "B", "template_name": "TPL_DUPLICADO", "weight": 50},
            ],
        })

    cfg = normalize_ab_test_config({
        "enabled": True,
        "variants": [
            {"key": "A", "template_name": "tpl_a", "weight": 1},
            {"key": "B", "template_name": "tpl_b", "weight": 1},
            {"key": "C", "template_name": "tpl_c", "weight": 1},
            {"key": "D", "template_name": "tpl_d", "weight": 1},
        ],
    })
    assert cfg["enabled"] is True
    assert len(cfg["variants"]) == 4
    assert [v["key"] for v in cfg["variants"]] == ["A", "B", "C", "D"]
    assert all(v["weight"] == 25.0 for v in cfg["variants"])
    assert all(v["status"] == "active" for v in cfg["variants"])


def test_smooth_weighted_selector_exact_split_and_rebalance_on_block():
    cfg = normalize_ab_test_config({
        "enabled": True,
        "variants": [
            {"key": "A", "template_name": "tpl_a", "weight": 50},
            {"key": "B", "template_name": "tpl_b", "weight": 50},
        ],
    })
    selector = SmoothWeightedSelector(cfg)
    picks = [selector.pick_next()["key"] for _ in range(100)]
    assert picks.count("A") == 50
    assert picks.count("B") == 50

    has_remaining = mark_ab_variant_blocked(cfg, "A", "(#132015) Template paused")
    assert has_remaining is True
    picks_after = [selector.pick_next()["key"] for _ in range(10)]
    assert picks_after == ["B"] * 10


@pytest.mark.parametrize(
    "reason,expected",
    [
        ("(#132015) O template está temporariamente indisponível porque foi pausado devido à baixa qualidade.", True),
        ("Error 132016: Template is permanently disabled", True),
        ("(#132001) Template name does not exist in the translation", True),
        ("(#131026) Message undeliverable", False),
    ],
)
def test_is_template_blocked_error_detection(reason, expected):
    assert is_template_blocked_error(reason) is expected


@pytest.mark.asyncio
async def test_bulk_ab_failover_rescues_only_blocked_contacts_and_never_resends_delivered(ab_db):
    session, _ = ab_db
    client = models.Client(name="Cliente Teste AB", is_active=True)
    session.add(client)
    session.commit()

    ab_config = normalize_ab_test_config({
        "enabled": True,
        "variants": [
            {"key": "A", "template_name": "tpl_alpha", "language": "pt_BR", "weight": 50},
            {"key": "B", "template_name": "tpl_beta", "language": "pt_BR", "weight": 50},
        ],
    })

    contacts = [
        {"phone": "5511999990001", "name": "Ana"},
        {"phone": "5511999990002", "name": "Bruno"},
        {"phone": "5511999990003", "name": "Carla"},
        {"phone": "5511999990004", "name": "Diego"},
    ]

    trig = models.ScheduledTrigger(
        client_id=client.id,
        template_name="tpl_alpha",
        template_language="pt_BR",
        status="queued",
        is_bulk=True,
        contacts_list=contacts,
        total_contacts=len(contacts),
        delay_seconds=0,
        concurrency_limit=2,
        ab_test_config=ab_config,
    )
    session.add(trig)
    session.commit()

    calls = []
    alpha_calls = {"count": 0}

    async def fake_send_smart_message(chatwoot, phone, trigger_id, tpl_name, lang, **kwargs):
        calls.append((phone, tpl_name))
        if tpl_name == "tpl_alpha":
            alpha_calls["count"] += 1
            # 1º contato na Variante A envia com sucesso; 2º contato na Variante A toma #132015!
            if alpha_calls["count"] == 1:
                return {"type": "TEMPLATE", "result": {"messages": [{"id": f"wamid.ok_a_{phone}"}]}}
            return {
                "error": True,
                "detail": "(#132015) Template paused due to low quality",
            }
        return {"type": "TEMPLATE", "result": {"messages": [{"id": f"wamid.ok_b_{phone}"}]}}

    wrapped_db = _NonClosingSession(session)

    with (
        patch("services.bulk.SessionLocal", return_value=wrapped_db),
        patch("services.bulk.ChatwootClient", return_value=MagicMock(simulate=False)),
        patch("services.bulk.resolve_template_body_with_sync", new_callable=AsyncMock, return_value=("Oi {{1}}", {"quick_replies": [], "has_special_buttons": False})),
        patch("services.bulk.send_smart_message", side_effect=fake_send_smart_message),
        patch("services.bulk.rabbitmq.publish_event", new_callable=AsyncMock),
        patch("services.bulk.random.shuffle", side_effect=lambda x: None),
        patch("services.triggers_service.reconcile_trigger_stats_logic", new_callable=AsyncMock),
    ):
        await process_bulk_send(
            trigger_id=trig.id,
            template_name="tpl_alpha",
            contacts=contacts,
            delay=0,
            concurrency=2,
            db=wrapped_db,
        )

    session.refresh(trig)
    assert trig.status == "completed"

    msgs = session.query(models.MessageStatus).filter_by(trigger_id=trig.id).all()
    sent_msgs = [m for m in msgs if m.status == "sent"]
    failed_msgs = [m for m in msgs if m.status == "failed"]

    # Todos os 4 contatos únicos receberam exatamente 1 mensagem cada (perda zero e zero duplicação!)
    assert len(sent_msgs) == 4
    assert len(failed_msgs) == 0
    assert len({m.phone_number for m in sent_msgs}) == 4

    # O contato que recebeu com sucesso na Variante A nunca foi reenviado
    a_sent = [m for m in sent_msgs if m.ab_variant == "A"]
    b_sent = [m for m in sent_msgs if m.ab_variant == "B"]
    assert len(a_sent) == 1
    assert len(b_sent) == 3

    # Variante A marcada como blocked e contato resgatado contabilizado
    saved_ab = trig.ab_test_config
    var_a = next(v for v in saved_ab["variants"] if v["key"] == "A")
    var_b = next(v for v in saved_ab["variants"] if v["key"] == "B")
    assert var_a["status"] == "blocked"
    assert var_b["status"] == "active"
    assert var_a["rescued_from"] == 1
    assert var_b["rescued_to"] == 1

    # Valida placar comparativo (compute_ab_test_stats):
    # Mesmo se a Variante A (bloqueada) tiver maior taxa % (100% vs 33%),
    # variante bloqueada nunca vence e o critério é quantidade total de interações entre ativas.
    a_sent[0].status = "read"
    a_sent[0].is_interaction = True
    b_sent[0].status = "read"
    b_sent[0].is_interaction = True
    session.commit()

    stats = compute_ab_test_stats(session, trig.id, trig.ab_test_config)
    assert stats["enabled"] is True
    assert stats["winner_metric"] == "interactions"
    assert stats["winner_variant"] == "B"
    assert stats["total_rescued_contacts"] == 1


@pytest.mark.asyncio
async def test_bulk_ab_aborts_only_when_all_variants_are_blocked(ab_db):
    session, _ = ab_db
    client = models.Client(name="Cliente Teste AB Abort", is_active=True)
    session.add(client)
    session.commit()

    ab_config = normalize_ab_test_config({
        "enabled": True,
        "variants": [
            {"key": "A", "template_name": "tpl_a", "language": "pt_BR", "weight": 50},
            {"key": "B", "template_name": "tpl_b", "language": "pt_BR", "weight": 50},
        ],
    })
    contacts = [
        {"phone": "5511999991001", "name": "Lead 1"},
        {"phone": "5511999991002", "name": "Lead 2"},
    ]
    trig = models.ScheduledTrigger(
        client_id=client.id,
        template_name="tpl_a",
        template_language="pt_BR",
        status="queued",
        is_bulk=True,
        contacts_list=contacts,
        total_contacts=len(contacts),
        delay_seconds=0,
        concurrency_limit=2,
        ab_test_config=ab_config,
    )
    session.add(trig)
    session.commit()

    async def always_blocked(*args, **kwargs):
        return {"error": True, "detail": "(#132015) Template paused due to low quality"}

    wrapped_db = _NonClosingSession(session)

    with (
        patch("services.bulk.SessionLocal", return_value=wrapped_db),
        patch("services.bulk.ChatwootClient", return_value=MagicMock(simulate=False)),
        patch("services.bulk.resolve_template_body_with_sync", new_callable=AsyncMock, return_value=("Oi", {"quick_replies": [], "has_special_buttons": False})),
        patch("services.bulk.send_smart_message", side_effect=always_blocked),
        patch("services.bulk.rabbitmq.publish_event", new_callable=AsyncMock),
        patch("services.bulk.random.shuffle", side_effect=lambda x: None),
    ):
        await process_bulk_send(
            trigger_id=trig.id,
            template_name="tpl_a",
            contacts=contacts,
            delay=0,
            concurrency=2,
            db=wrapped_db,
        )

    session.refresh(trig)
    assert trig.status == "aborted"
    assert "Todos os templates do Teste A/B" in (trig.failure_reason or "")
    assert all(v["status"] == "blocked" for v in trig.ab_test_config["variants"])


@pytest.mark.asyncio
async def test_stress_test_ab_simulate_block_triggers_real_failover(ab_db):
    session, _ = ab_db
    client = models.Client(name="Cliente Stress AB", is_active=True)
    session.add(client)
    session.commit()

    ab_config = normalize_ab_test_config({
        "enabled": True,
        "variants": [
            {"key": "A", "template_name": "template_a", "language": "pt_BR", "weight": 50},
            {"key": "B", "template_name": "template_b", "language": "pt_BR", "weight": 50},
        ],
    })
    contacts = [
        {"phone": "5511988880001", "name": "Lead 1"},
        {"phone": "5511988880002", "name": "Lead 2"},
        {"phone": "5511988880003", "name": "Lead 3"},
        {"phone": "5511988880004", "name": "Lead 4"},
    ]
    trig = models.ScheduledTrigger(
        client_id=client.id,
        template_name="template_a",
        template_language="pt_BR",
        status="processing",
        is_bulk=True,
        is_stress_test=True,
        product_name="SCALE_TEST",
        contacts_list=contacts,
        total_contacts=len(contacts),
        delay_seconds=0,
        concurrency_limit=2,
        ab_test_config=ab_config,
        processed_data={"ab_simulate_block": {"mode": "variant", "variant": "A", "after_sent": 1}},
    )
    session.add(trig)
    session.commit()

    async def always_ok(chatwoot, phone, trigger_id, tpl_name, lang, **kwargs):
        return {"type": "TEMPLATE", "result": {"messages": [{"id": f"wamid.sim_{tpl_name}_{phone}"}]}}

    wrapped_db = _NonClosingSession(session)

    with (
        patch("services.bulk.SessionLocal", return_value=wrapped_db),
        patch("services.bulk.ChatwootClient", return_value=MagicMock(simulate=True)),
        patch("services.bulk.resolve_template_body_with_sync", new_callable=AsyncMock, return_value=("Oi", {"quick_replies": [], "has_special_buttons": False})),
        patch("services.bulk.send_smart_message", side_effect=always_ok),
        patch("services.bulk.simulate_lifecycle", new_callable=AsyncMock),
        patch("services.bulk.rabbitmq.publish_event", new_callable=AsyncMock),
        patch("services.bulk.random.shuffle", side_effect=lambda x: None),
        patch("services.triggers_service.reconcile_trigger_stats_logic", new_callable=AsyncMock),
    ):
        await process_bulk_send(
            trigger_id=trig.id,
            template_name="template_a",
            contacts=contacts,
            delay=0,
            concurrency=2,
            db=wrapped_db,
        )

    session.refresh(trig)
    assert trig.status == "completed"
    msgs = session.query(models.MessageStatus).filter_by(trigger_id=trig.id, status="sent").all()
    assert len(msgs) == 4
    var_a = next(v for v in trig.ab_test_config["variants"] if v["key"] == "A")
    var_b = next(v for v in trig.ab_test_config["variants"] if v["key"] == "B")
    assert var_a["status"] == "blocked"
    assert var_b["status"] == "active"
    assert var_a["rescued_from"] == 1
    assert var_b["rescued_to"] == 1


@pytest.mark.asyncio
async def test_list_triggers_filters_ab_test_and_template_aborted(ab_db):
    from routers.triggers.management import list_triggers

    session, _ = ab_db
    client = models.Client(name="Cliente Filtros", is_active=True)
    session.add(client)
    session.commit()

    # 1. Disparo comum concluído
    t_normal = models.ScheduledTrigger(
        client_id=client.id, template_name="tpl_normal", status="completed", is_bulk=True
    )
    # 2. Disparo comum abortado
    t_aborted = models.ScheduledTrigger(
        client_id=client.id, template_name="tpl_abort", status="aborted", is_bulk=True
    )
    # 3. Teste A/B concluído sem bloqueio
    t_ab_clean = models.ScheduledTrigger(
        client_id=client.id,
        template_name="tpl_a",
        status="completed",
        is_bulk=True,
        ab_test_config={"enabled": True, "variants": [{"key": "A", "status": "active"}, {"key": "B", "status": "active"}]},
    )
    # 4. Teste A/B concluído com 1 variante bloqueada (failover)
    t_ab_failover = models.ScheduledTrigger(
        client_id=client.id,
        template_name="tpl_a2",
        status="completed",
        is_bulk=True,
        ab_test_config={"enabled": True, "variants": [{"key": "A", "status": "blocked"}, {"key": "B", "status": "active"}]},
    )
    session.add_all([t_normal, t_aborted, t_ab_clean, t_ab_failover])
    session.commit()

    fake_user = MagicMock(id=1, role="admin")

    res_ab = await list_triggers(ab_test_only=True, client_id=client.id, db=session, current_user=fake_user)
    assert {item.id for item in res_ab["items"]} == {t_ab_clean.id, t_ab_failover.id}

    res_aborted = await list_triggers(template_aborted_only=True, client_id=client.id, db=session, current_user=fake_user)
    assert {item.id for item in res_aborted["items"]} == {t_aborted.id, t_ab_failover.id}

    res_both = await list_triggers(
        ab_test_only=True, template_aborted_only=True, client_id=client.id, db=session, current_user=fake_user
    )
    assert {item.id for item in res_both["items"]} == {t_ab_failover.id}


