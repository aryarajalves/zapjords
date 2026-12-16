"""Garante que disparos legados com NULL em contadores/flags não derrubem GET /api/triggers (500)."""
from datetime import datetime
from types import SimpleNamespace

from schemas_domain.triggers import ScheduledTrigger


def _registro_legado(**extra):
    base = {nome: None for nome in ScheduledTrigger.model_fields}
    base.update(id=1, created_at=datetime(2026, 1, 1), status="completed")
    base.update(extra)
    return SimpleNamespace(**base)


def test_nulls_em_contadores_e_flags_viram_default():
    t = ScheduledTrigger.model_validate(_registro_legado())
    assert t.total_sent == 0
    assert t.total_memory_sent == 0
    assert t.total_paid_templates == 0
    assert t.cost_per_unit == 0.0
    assert t.delay_seconds == 5
    assert t.private_message_delay == 5
    assert t.is_bulk is False
    assert t.label_added is False
    assert t.skip_block_check is False


def test_campos_opcionais_continuam_none():
    t = ScheduledTrigger.model_validate(_registro_legado())
    assert t.template_name is None
    assert t.ab_test_config is None
    assert t.followup_scheduled_time is None


def test_valores_reais_sao_preservados():
    t = ScheduledTrigger.model_validate(_registro_legado(total_sent=42, is_bulk=True, cost_per_unit=0.35))
    assert t.total_sent == 42
    assert t.is_bulk is True
    assert t.cost_per_unit == 0.35


def test_ab_test_config_em_texto_ou_formato_invalido():
    assert ScheduledTrigger.model_validate(_registro_legado(ab_test_config='{"enabled": true}')).ab_test_config == {"enabled": True}
    assert ScheduledTrigger.model_validate(_registro_legado(ab_test_config="lixo")).ab_test_config is None
    assert ScheduledTrigger.model_validate(_registro_legado(ab_test_config=[1, 2])).ab_test_config is None
