"""Garante que ab_test_config legado (string/lista) não derrube GET /api/webhook-integrations (500)."""
import uuid

from schemas_domain.webhooks import WebhookEventMapping


def _mapping(ab):
    return WebhookEventMapping.model_validate(
        {"id": 1, "integration_id": uuid.uuid4(), "event_type": "compra_aprovada", "ab_test_config": ab}
    )


def test_string_json_de_dict_vira_dict():
    assert _mapping('{"enabled": true, "variants": []}').ab_test_config == {"enabled": True, "variants": []}


def test_valores_nao_dict_viram_none():
    for valor in ["null", "", "texto invalido", "[]", [], 0, False]:
        assert _mapping(valor).ab_test_config is None


def test_dict_e_none_continuam_iguais():
    assert _mapping({"enabled": False}).ab_test_config == {"enabled": False}
    assert _mapping(None).ab_test_config is None
