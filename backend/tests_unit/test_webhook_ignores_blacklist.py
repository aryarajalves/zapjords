import inspect
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from services import webhooks as webhooks_module
from services import webhooks_execution as webhooks_execution_module
from services.webhook_automation.whatsapp_actions import build_and_schedule_whatsapp_trigger


@pytest.mark.regression
def test_build_and_schedule_whatsapp_trigger_define_skip_block_check_true():
    """Regressão: todo disparo criado por integração webhook deve ignorar a Blacklist no worker."""
    added_triggers = []
    fake_db = MagicMock()
    fake_db.add.side_effect = added_triggers.append
    fake_db.query.return_value.filter.return_value.first.return_value = None

    mapping = SimpleNamespace(
        id=1,
        integration_id="integ-1",
        template_language="pt_BR",
        send_as_free_message=False,
        cost_per_message=0.35,
        button_actions=None,
        chatwoot_label=[],
        internal_tags=None,
    )
    history = SimpleNamespace(
        id=101,
        event_type="compra_aprovada",
        processed_data={},
    )
    variables = {"name": "Maria Compradora", "product_name": "Bússola"}

    st, _ = build_and_schedule_whatsapp_trigger(
        db=fake_db,
        client_id=1,
        mapping=mapping,
        history=history,
        variables=variables,
        phone="5511999999999",
        template_name="acesso_bussola_astrologica03",
        funnel_id=None,
        payload={},
        total_delay_sec=0,
        scheduled_time=datetime.now(timezone.utc),
        status="processing",
        is_contact_blacklisted=False,
        components=[],
        private_msg_text=None,
    )

    assert len(added_triggers) == 1
    assert st.skip_block_check is True
    assert st.status == "processing"
    assert st.failure_reason is None


@pytest.mark.regression
def test_webhooks_processamento_automatico_nao_consulta_blacklist():
    """Regressão: process_webhook_automation não deve cancelar nem bloquear envios pela Blacklist."""
    src = inspect.getsource(webhooks_module.process_webhook_automation)
    assert "is_contact_blocked(" not in src
    assert "WEBHOOK_BLOCKED" not in src
    assert "is_contact_blacklisted = False" in src


@pytest.mark.regression
def test_webhooks_reenvio_manual_nao_consulta_blacklist():
    """Regressão: o botão Reenviar no Histórico do Webhook deve ignorar a Blacklist."""
    src = inspect.getsource(webhooks_execution_module.execute_webhook_resend_logic)
    assert "is_contact_blocked(" not in src
    assert "RESEND_BLOCKED" not in src
