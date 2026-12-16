from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import models
from database import Base
from services.webhook_automation.ab_test import compute_webhook_mapping_ab_stats, select_webhook_ab_variant
from services.webhook_automation.stress_ab_report import compute_stress_ab_report


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


AB_CFG = {
    "enabled": True,
    "variants": [
        {"key": "A", "template_name": "tpl_a", "weight": 70, "status": "active"},
        {"key": "B", "template_name": "tpl_b", "weight": 30, "status": "active"},
    ],
}


def _seed(db, client_id=1):
    integ = models.WebhookIntegration(client_id=client_id, name="Hotmart", platform="hotmart", custom_slug="hm-stress")
    db.add(integ)
    db.flush()
    mapping = models.WebhookEventMapping(
        integration_id=integ.id, event_type="lead_registered", template_name="tpl_a",
        ab_test_config=dict(AB_CFG), is_active=True,
    )
    db.add(mapping)
    db.commit()
    return integ, mapping


def _add_trigger(db, integ, mapping, variant, status="completed", stress=True, client_id=1, delivered=1):
    st = models.ScheduledTrigger(
        client_id=client_id, integration_id=str(integ.id), contact_phone="5511999990000",
        template_name=f"tpl_{variant.lower()}", status=status, is_stress_test=stress,
        total_delivered=delivered, processed_data={"_ab_variant": variant, "webhook_mapping_id": mapping.id},
    )
    db.add(st)
    db.commit()
    return st


def test_relatorio_distribuicao_bate_com_round_robin(db):
    integ, mapping = _seed(db)
    for _ in range(100):
        variant = select_webhook_ab_variant(db, mapping, 1)
        _add_trigger(db, integ, mapping, variant["key"])

    report = compute_stress_ab_report(db, integ, 1, datetime.now(timezone.utc) - timedelta(minutes=5))
    assert report["ab_mappings_count"] == 1
    m = report["mappings"][0]
    assert m["total"] == 100
    by_key = {v["key"]: v for v in m["variants"]}
    assert by_key["A"]["count"] == 70 and by_key["B"]["count"] == 30
    assert by_key["A"]["expected_pct"] == 70.0 and by_key["A"]["real_pct"] == 70.0
    assert by_key["A"]["completed"] == 70 and by_key["A"]["delivered"] == 70


def test_relatorio_ignora_disparos_reais_e_agrupa_status(db):
    integ, mapping = _seed(db)
    _add_trigger(db, integ, mapping, "A", status="pending")
    _add_trigger(db, integ, mapping, "B", status="failed")
    _add_trigger(db, integ, mapping, "A", stress=False)

    report = compute_stress_ab_report(db, integ, 1, datetime.now(timezone.utc) - timedelta(minutes=5))
    by_key = {v["key"]: v for v in report["mappings"][0]["variants"]}
    assert report["total_stress_triggers"] == 2
    assert by_key["A"]["pending"] == 1 and by_key["A"]["count"] == 1
    assert by_key["B"]["failed"] == 1


def test_relatorio_sem_ab_ativo(db):
    integ, mapping = _seed(db)
    mapping.ab_test_config = {"enabled": False}
    db.commit()
    report = compute_stress_ab_report(db, integ, 1, datetime.now(timezone.utc) - timedelta(minutes=5))
    assert report["ab_mappings_count"] == 0
    assert report["mappings"] == []


def test_relatorio_isolado_por_client_id(db):
    integ, mapping = _seed(db)
    _add_trigger(db, integ, mapping, "A", client_id=2)
    report = compute_stress_ab_report(db, integ, 1, datetime.now(timezone.utc) - timedelta(minutes=5))
    assert report["total_stress_triggers"] == 0


def test_placar_real_exclui_teste_de_escala(db):
    integ, mapping = _seed(db)
    stress = _add_trigger(db, integ, mapping, "A", stress=True)
    real = _add_trigger(db, integ, mapping, "B", stress=False)
    db.add(models.MessageStatus(trigger_id=stress.id, phone_number="1", status="sent", ab_variant="A"))
    db.add(models.MessageStatus(trigger_id=real.id, phone_number="2", status="sent", ab_variant="B"))
    db.commit()

    stats = compute_webhook_mapping_ab_stats(db, mapping, 1)
    by_key = {v["key"]: v for v in stats["variants"]}
    assert by_key["A"]["sent"] == 0
    assert by_key["B"]["sent"] == 1


def test_round_robin_persiste_com_mapping_de_outra_sessao(db):
    """Regressão: a rota do webhook passa um mapping carregado em outra sessão.
    Antes, o rr_weights não era salvo e 100% dos leads caíam na variante A."""
    integ, mapping = _seed(db)
    mapping_id = mapping.id
    db.expunge(mapping)  # simula objeto de outra sessão (detached)

    counts = {"A": 0, "B": 0}
    for _ in range(10):
        detached = models.WebhookEventMapping(
            id=mapping_id, integration_id=integ.id, event_type="lead_registered", ab_test_config=dict(AB_CFG),
        )
        counts[select_webhook_ab_variant(db, detached, 1)["key"]] += 1

    assert counts == {"A": 7, "B": 3}
    persisted = db.query(models.WebhookEventMapping).get(mapping_id)
    assert persisted.ab_test_config.get("rr_weights")
