import inspect
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from routers.webhooks import actions as webhooks_actions
from routers.webhooks import integrations as webhooks_integrations


@pytest.mark.regression
def test_discover_products_inclui_produtos_de_order_bump():
    """Regressão: produtos vendidos como Order Bump devem aparecer em discovered_products."""
    integ_id = uuid.uuid4()
    integration = SimpleNamespace(
        id=integ_id,
        client_id=1,
        platform="hotmart",
        discovered_products=[],
    )
    history_rows = [
        SimpleNamespace(payload={"id": 1}),
        SimpleNamespace(payload={"id": 2}),
    ]

    fake_db = MagicMock()

    def _query(model):
        q = MagicMock()
        if getattr(model, "__name__", "") == "WebhookIntegration":
            q.filter.return_value.first.return_value = integration
        else:
            q.filter.return_value.all.return_value = history_rows
        return q

    fake_db.query.side_effect = _query

    parsed_side_effect = [
        {"product_name": "Bússola Astrológica", "order_bump": False},
        {"product_name": "Compra Conjunta — Acesso Extra à Bússola (R$ 17,00)", "order_bump": True},
    ]

    with patch("routers.webhooks.actions.parse_webhook_payload", side_effect=parsed_side_effect):
        result = webhooks_actions.discover_integration_products(
            integration_id=str(integ_id),
            x_client_id=1,
            db=fake_db,
            current_user=SimpleNamespace(id=1),
        )

    assert "Bússola Astrológica" in result["discovered_products"]
    assert "Compra Conjunta — Acesso Extra à Bússola" in result["discovered_products"]
    assert "Compra Conjunta — Acesso Extra à Bússola" in integration.discovered_products


@pytest.mark.regression
def test_rotas_de_integracao_nao_excluem_order_bump_da_descoberta():
    """Regressão: listagem e detalhe de integração não devem filtrar 'not is_bump' ao descobrir produtos."""
    src_list = inspect.getsource(webhooks_integrations.list_webhook_integrations)
    src_read = inspect.getsource(webhooks_integrations.read_webhook_integration)
    assert "not is_bump" not in src_list
    assert "not is_bump" not in src_read
