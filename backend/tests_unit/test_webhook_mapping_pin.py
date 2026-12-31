import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

import models
from routers.webhooks.integrations import toggle_pin_webhook_mapping


def test_webhook_event_mapping_possui_colunas_de_fixacao():
    cols = models.WebhookEventMapping.__table__.columns
    assert "is_pinned" in cols
    assert "pinned_at" in cols
    assert cols["is_pinned"].nullable is False


def test_toggle_pin_webhook_mapping_fixa_e_desafixa():
    integ_id = uuid.uuid4()
    integration = SimpleNamespace(id=integ_id, client_id=1)
    mapping = SimpleNamespace(id=42, integration_id=integ_id, is_pinned=False, pinned_at=None)

    fake_db = MagicMock()

    def _query(model):
        q = MagicMock()
        if model is models.WebhookIntegration:
            q.filter.return_value.first.return_value = integration
        else:
            q.filter.return_value.first.return_value = mapping
        return q

    fake_db.query.side_effect = _query

    res_pin = toggle_pin_webhook_mapping(
        integration_id=str(integ_id),
        mapping_id=42,
        x_client_id=1,
        db=fake_db,
        current_user=SimpleNamespace(id=1),
    )
    assert res_pin.is_pinned is True
    assert res_pin.pinned_at is not None

    res_unpin = toggle_pin_webhook_mapping(
        integration_id=str(integ_id),
        mapping_id=42,
        x_client_id=1,
        db=fake_db,
        current_user=SimpleNamespace(id=1),
    )
    assert res_unpin.is_pinned is False
    assert res_unpin.pinned_at is None


def test_toggle_pin_webhook_mapping_bloqueia_idor_outro_cliente():
    integ_id = uuid.uuid4()
    fake_db = MagicMock()
    fake_db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(HTTPException) as exc:
        toggle_pin_webhook_mapping(
            integration_id=str(integ_id),
            mapping_id=42,
            x_client_id=999,
            db=fake_db,
            current_user=SimpleNamespace(id=2),
        )
    assert exc.value.status_code == 404
