import sys
from pathlib import Path
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

import models
from database import Base, auto_migrate
from services.webhook_automation.ab_test import (
    compute_webhook_mapping_ab_stats,
    failover_webhook_ab_variant,
    prepare_mapping_ab_config,
    select_webhook_ab_variant,
)

# Importa o script de migração para validar idempotência
SCRIPTS_DB_DIR = Path(__file__).resolve().parent.parent / "scripts" / "database"
if str(SCRIPTS_DB_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DB_DIR))
import add_webhook_mapping_ab_test_columns as migration_script  # noqa: E402


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def _seed_mapping(db, ab_config, abort_on_utility=True, client_id=1):
    integration = models.WebhookIntegration(
        client_id=client_id,
        name="Hotmart Teste",
        platform="hotmart",
        custom_slug="hotmart-teste-ab",
    )
    db.add(integration)
    db.flush()

    mapping = models.WebhookEventMapping(
        integration_id=integration.id,
        event_type="compra_aprovada",
        template_name="tpl_a",
        ab_test_config=ab_config,
        abort_on_utility_to_marketing=abort_on_utility,
        is_active=True,
    )
    db.add(mapping)
    db.commit()
    db.refresh(mapping)
    return integration, mapping


def test_migration_adds_webhook_ab_columns_idempotently():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    # Executa auto_migrate e o script duas vezes para garantir idempotência total
    auto_migrate(engine)
    migration_script.migrate(target_engine=engine)
    migration_script.migrate(target_engine=engine)

    cols = {c["name"] for c in inspect(engine).get_columns("webhook_event_mappings")}
    assert "ab_test_config" in cols
    assert "abort_on_utility_to_marketing" in cols
    engine.dispose()


def test_prepare_mapping_ab_config_rejects_duplicate_templates_and_sets_initial_category(db_session):
    db_session.add(
        models.WhatsAppTemplateCache(
            id="tpl_cache_1",
            client_id=1,
            name="tpl_util_1",
            language="pt_BR",
            category="UTILITY",
            body="Oi {{1}}",
        )
    )
    db_session.commit()

    # Duplicado deve levantar ValueError
    with pytest.raises(ValueError):
        prepare_mapping_ab_config(
            {
                "enabled": True,
                "variants": [
                    {"key": "A", "template_name": "tpl_util_1", "weight": 50},
                    {"key": "B", "template_name": "tpl_util_1", "weight": 50},
                ],
            },
            db=db_session,
            client_id=1,
        )

    # Válido deve preservar initial_category do cache
    prepared = prepare_mapping_ab_config(
        {
            "enabled": True,
            "variants": [
                {"key": "A", "template_name": "tpl_util_1", "weight": 50},
                {"key": "B", "template_name": "tpl_mkt_2", "weight": 50, "category": "MARKETING"},
            ],
        },
        db=db_session,
        client_id=1,
    )
    assert prepared is not None
    assert prepared["enabled"] is True
    assert prepared["variants"][0]["initial_category"] == "UTILITY"
    assert prepared["variants"][1]["initial_category"] == "MARKETING"


def test_select_webhook_ab_variant_balanced_50_50_over_10_leads(db_session):
    cfg = prepare_mapping_ab_config(
        {
            "enabled": True,
            "variants": [
                {"key": "A", "template_name": "tpl_a", "weight": 50, "category": "MARKETING"},
                {"key": "B", "template_name": "tpl_b", "weight": 50, "category": "MARKETING"},
            ],
        },
        db=db_session,
        client_id=1,
    )
    _, mapping = _seed_mapping(db_session, cfg)

    picks = [select_webhook_ab_variant(db_session, mapping, client_id=1)["key"] for _ in range(10)]
    assert picks.count("A") == 5
    assert picks.count("B") == 5


def test_select_webhook_ab_variant_blocks_utility_reclassified_to_marketing(db_session):
    # Variante A nasceu UTILITY, mas no cache da Meta agora está MARKETING
    db_session.add(
        models.WhatsAppTemplateCache(
            id="tpl_cache_a",
            client_id=1,
            name="tpl_a_util",
            language="pt_BR",
            category="MARKETING",
            body="Alterado",
        )
    )
    db_session.add(
        models.WhatsAppTemplateCache(
            id="tpl_cache_b",
            client_id=1,
            name="tpl_b_util",
            language="pt_BR",
            category="UTILITY",
            body="Continua utilidade",
        )
    )
    db_session.commit()

    cfg = prepare_mapping_ab_config(
        {
            "enabled": True,
            "variants": [
                {"key": "A", "template_name": "tpl_a_util", "weight": 50, "initial_category": "UTILITY"},
                {"key": "B", "template_name": "tpl_b_util", "weight": 50, "initial_category": "UTILITY"},
            ],
        },
        db=db_session,
        client_id=1,
    )
    _, mapping = _seed_mapping(db_session, cfg, abort_on_utility=True)

    chosen = select_webhook_ab_variant(db_session, mapping, client_id=1)
    assert chosen is not None
    assert chosen["key"] == "B"
    variants_by_key = {v["key"]: v for v in mapping.ab_test_config["variants"]}
    assert variants_by_key["A"]["status"] == "blocked"
    assert variants_by_key["B"]["status"] == "active"


def test_failover_webhook_ab_variant_rescues_lead_and_stops_when_all_blocked(db_session):
    cfg = prepare_mapping_ab_config(
        {
            "enabled": True,
            "variants": [
                {"key": "A", "template_name": "tpl_a", "weight": 50, "category": "MARKETING"},
                {"key": "B", "template_name": "tpl_b", "weight": 50, "category": "MARKETING"},
            ],
        },
        db=db_session,
        client_id=1,
    )
    _, mapping = _seed_mapping(db_session, cfg)

    # Falha na A -> resgata imediatamente com B
    fallback = failover_webhook_ab_variant(
        db_session,
        mapping_id=mapping.id,
        failed_variant_key="A",
        reason="(#132015) Template pausado",
        client_id=1,
    )
    assert fallback is not None
    assert fallback["key"] == "B"

    db_session.refresh(mapping)
    by_key = {v["key"]: v for v in mapping.ab_test_config["variants"]}
    assert by_key["A"]["status"] == "blocked"
    assert by_key["A"]["rescued_from"] == 1
    assert by_key["B"]["rescued_to"] == 1

    # Falha na B também -> não há mais variantes ativas (retorna None)
    fallback_none = failover_webhook_ab_variant(
        db_session,
        mapping_id=mapping.id,
        failed_variant_key="B",
        reason="(#132015) Template pausado",
        client_id=1,
    )
    assert fallback_none is None


def test_compute_webhook_mapping_ab_stats_picks_active_winner_by_interactions(db_session):
    cfg = prepare_mapping_ab_config(
        {
            "enabled": True,
            "variants": [
                {"key": "A", "template_name": "tpl_a", "weight": 50, "category": "MARKETING"},
                {"key": "B", "template_name": "tpl_b", "weight": 50, "category": "MARKETING"},
            ],
        },
        db=db_session,
        client_id=1,
    )
    # Marca A como bloqueada com mais interações; B ativa deve vencer
    cfg["variants"][0]["status"] = "blocked"
    cfg["variants"][0]["blocked_reason"] = "(#132015) Pausado"
    integration, mapping = _seed_mapping(db_session, cfg)

    trig = models.ScheduledTrigger(
        client_id=1,
        integration_id=str(integration.id),
        contact_phone="5511999990001",
        contact_name="Lead A",
        template_name="tpl_a",
        status="completed",
        scheduled_time=datetime.now(timezone.utc),
        processed_data={"webhook_mapping_id": mapping.id},
    )
    db_session.add(trig)
    db_session.flush()

    # 3 interações na A (bloqueada) e 2 interações na B (ativa)
    for i in range(3):
        db_session.add(
            models.MessageStatus(
                trigger_id=trig.id,
                message_id=f"wamid_a_{i}",
                phone_number=f"55119999000{i}",
                status="read",
                is_interaction=True,
                ab_variant="A",
                meta_price_brl=0.35,
            )
        )
    for i in range(2):
        db_session.add(
            models.MessageStatus(
                trigger_id=trig.id,
                message_id=f"wamid_b_{i}",
                phone_number=f"55119888000{i}",
                status="read",
                is_interaction=True,
                ab_variant="B",
                meta_price_brl=0.35,
            )
        )
    db_session.commit()

    stats = compute_webhook_mapping_ab_stats(db_session, mapping, client_id=1, days=30)
    assert stats["enabled"] is True
    assert stats["winner_variant"] == "B"
    by_key = {v["key"]: v for v in stats["variants"]}
    assert by_key["A"]["interactions"] == 3
    assert by_key["A"]["status"] == "blocked"
    assert by_key["B"]["interactions"] == 2
    assert by_key["B"]["status"] == "active"
