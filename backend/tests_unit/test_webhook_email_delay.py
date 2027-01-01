from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from services.scheduler.email_processor import execute_scheduled_webhook_email_trigger
from services.webhook_automation.email_actions import process_webhook_email_actions


def _make_db_with_models(email_tpl=None, email_cfg=None, email_funnel=None, lead=None):
    added_records = []
    fake_db = MagicMock()
    fake_db.add.side_effect = added_records.append

    def _query_side_effect(model):
        q = MagicMock()
        name = getattr(model, "__name__", "")
        if name == "EmailTemplate":
            q.filter.return_value.first.return_value = email_tpl
        elif name == "EmailConfig":
            q.filter.return_value.first.return_value = email_cfg
        elif name == "EmailFunnel":
            q.filter.return_value.first.return_value = email_funnel
        elif name == "WebhookLead":
            q.filter.return_value.first.return_value = lead
        else:
            q.filter.return_value.first.return_value = None
        return q

    fake_db.query.side_effect = _query_side_effect
    return fake_db, added_records


@pytest.mark.asyncio
async def test_webhook_email_template_com_atraso_agenda_sem_disparar_na_hora():
    email_tpl = SimpleNamespace(
        id=10,
        name="Compra Aprovada - Aprofunde-se",
        subject="Boas vindas {{primeiro_nome}}",
        body_html="<p>Olá {{nome}}</p>",
        auto_create_invite=False,
        bussola_auto_create_invite=False,
    )
    email_cfg = SimpleNamespace(client_id=1, provider="brevo")
    fake_db, added = _make_db_with_models(email_tpl=email_tpl, email_cfg=email_cfg)

    mapping = SimpleNamespace(
        integration_id=5,
        email_subject="Assunto Custom {{primeiro_nome}}",
        delay_minutes=5,
        delay_seconds=30,
    )
    history = SimpleNamespace(
        id=101,
        integration_id=5,
        event_type="compra_aprovada",
        status="pending",
        processed_data={},
        duplicate_count=0,
    )
    variables = {"name": "Ana Lima", "email": "ana@exemplo.com", "product_name": "Aprofunde-se"}

    before = datetime.now(timezone.utc)
    with patch("services.email_service.send_single_email", new_callable=AsyncMock) as mock_send, patch(
        "services.webhook_automation.email_actions.rabbitmq.publish_event", new_callable=AsyncMock
    ):
        is_email_only = await process_webhook_email_actions(
            db=fake_db,
            client_id=1,
            mapping=mapping,
            history=history,
            phone="5511999990000",
            variables=variables,
            has_email_action=True,
            email_template_id=10,
            email_funnel_id=None,
            has_whatsapp_action=True,
        )

    assert is_email_only is False
    mock_send.assert_not_awaited()
    assert len(added) == 1
    trigger = added[0]
    assert trigger.sent_as == "EMAIL"
    assert trigger.status == "queued"
    assert trigger.total_sent == 0
    assert trigger.total_delivered == 0
    assert trigger.total_failed == 0
    delta_sec = (trigger.scheduled_time - before).total_seconds()
    assert 325 <= delta_sec <= 340
    assert trigger.processed_data["email_action_type"] == "template"
    assert trigger.processed_data["email_template_id"] == 10
    assert trigger.processed_data["email_to"] == "ana@exemplo.com"
    assert trigger.processed_data["email_subject_override"] == "Assunto Custom {{primeiro_nome}}"
    assert trigger.processed_data["email_delay_seconds"] == 330


@pytest.mark.asyncio
async def test_webhook_email_funil_com_atraso_agenda_sem_matricular_na_hora():
    email_funnel = SimpleNamespace(id=22, name="Boas-vindas Aprofunde-se")
    fake_db, added = _make_db_with_models(email_funnel=email_funnel)

    mapping = SimpleNamespace(
        integration_id=5,
        email_subject=None,
        delay_minutes=5,
        delay_seconds=0,
    )
    history = SimpleNamespace(
        id=102,
        integration_id=5,
        event_type="compra_aprovada",
        status="pending",
        processed_data={},
        duplicate_count=0,
    )
    variables = {"name": "Paula Ueti", "email": "paula@exemplo.com", "product_name": "Aprofunde-se"}

    before = datetime.now(timezone.utc)
    with patch("services.email_funnel_service.enroll_contact_in_funnel", new_callable=AsyncMock) as mock_enroll, patch(
        "services.webhook_automation.email_actions.rabbitmq.publish_event", new_callable=AsyncMock
    ):
        is_email_only = await process_webhook_email_actions(
            db=fake_db,
            client_id=1,
            mapping=mapping,
            history=history,
            phone="5511985997967",
            variables=variables,
            has_email_action=True,
            email_template_id=None,
            email_funnel_id=22,
            has_whatsapp_action=False,
        )

    assert is_email_only is True
    mock_enroll.assert_not_awaited()
    assert len(added) == 1
    trigger = added[0]
    assert trigger.sent_as == "EMAIL"
    assert trigger.status == "queued"
    assert trigger.processed_data["email_action_type"] == "funnel"
    assert trigger.processed_data["email_funnel_id"] == 22
    assert trigger.processed_data["email_delay_seconds"] == 300
    delta_sec = (trigger.scheduled_time - before).total_seconds()
    assert 295 <= delta_sec <= 310


@pytest.mark.asyncio
async def test_scheduler_executa_email_agendado_e_salva_previa():
    email_tpl = SimpleNamespace(
        id=10,
        name="Compra Aprovada - Aprofunde-se",
        subject="Assunto original",
        body_html="<p>Oi {{nome}}</p>",
        auto_create_invite=False,
        bussola_auto_create_invite=False,
    )
    email_cfg = SimpleNamespace(client_id=1, provider="brevo")
    fake_db, _ = _make_db_with_models(email_tpl=email_tpl, email_cfg=email_cfg)

    trigger = SimpleNamespace(
        id=77,
        client_id=1,
        sent_as="EMAIL",
        status="processing",
        failure_reason=None,
        contact_name="Ana Lima",
        total_sent=0,
        total_delivered=0,
        total_failed=0,
        processed_data={
            "email_action_type": "template",
            "email_to": "ana@exemplo.com",
            "email_template_id": 10,
            "email_subject_override": "Assunto Custom {{primeiro_nome}}",
            "name": "Ana Lima",
        },
    )
    mock_res = {
        "success": True,
        "message_id": "m-77",
        "rendered_subject": "Assunto Custom Ana",
        "rendered_html": "<p>Oi Ana Lima</p>",
    }

    with patch("services.scheduler.email_processor.send_single_email", new_callable=AsyncMock, return_value=mock_res) as mock_send, patch(
        "services.scheduler.email_processor.rabbitmq.publish_event", new_callable=AsyncMock
    ) as mock_ws:
        await execute_scheduled_webhook_email_trigger(fake_db, trigger)

    mock_send.assert_awaited_once()
    assert mock_send.await_args.kwargs["subject"] == "Assunto Custom {{primeiro_nome}}"
    assert trigger.status == "completed"
    assert trigger.total_sent == 1
    assert trigger.total_delivered == 1
    assert trigger.total_failed == 0
    assert trigger.processed_data["email_subject_rendered"] == "Assunto Custom Ana"
    assert trigger.processed_data["email_body_html_rendered"] == "<p>Oi Ana Lima</p>"
    mock_ws.assert_awaited_once()


@pytest.mark.asyncio
async def test_scheduler_email_agendado_falha_quando_template_inativo():
    fake_db, _ = _make_db_with_models(email_tpl=None, email_cfg=SimpleNamespace(client_id=1))
    trigger = SimpleNamespace(
        id=78,
        client_id=1,
        sent_as="EMAIL",
        status="processing",
        failure_reason=None,
        contact_name="Ana Lima",
        total_sent=0,
        total_delivered=0,
        total_failed=0,
        processed_data={
            "email_action_type": "template",
            "email_to": "ana@exemplo.com",
            "email_template_id": 999,
        },
    )

    with patch("services.scheduler.email_processor.send_single_email", new_callable=AsyncMock) as mock_send, patch(
        "services.scheduler.email_processor.rabbitmq.publish_event", new_callable=AsyncMock
    ):
        await execute_scheduled_webhook_email_trigger(fake_db, trigger)

    mock_send.assert_not_awaited()
    assert trigger.status == "failed"
    assert trigger.total_failed == 1
    assert "999" in trigger.failure_reason


@pytest.mark.asyncio
async def test_scheduler_email_agendado_matricula_em_funil():
    lead = SimpleNamespace(id=55)
    fake_db, _ = _make_db_with_models(lead=lead)
    trigger = SimpleNamespace(
        id=79,
        client_id=1,
        sent_as="EMAIL",
        status="processing",
        failure_reason=None,
        contact_name="Paula Ueti",
        total_sent=0,
        total_delivered=0,
        total_failed=0,
        processed_data={
            "email_action_type": "funnel",
            "email_to": "paula@exemplo.com",
            "email_funnel_id": 22,
            "name": "Paula Ueti",
        },
    )

    with patch("services.email_funnel_service.enroll_contact_in_funnel", new_callable=AsyncMock) as mock_enroll, patch(
        "services.scheduler.email_processor.rabbitmq.publish_event", new_callable=AsyncMock
    ):
        await execute_scheduled_webhook_email_trigger(fake_db, trigger)

    mock_enroll.assert_awaited_once()
    assert mock_enroll.await_args.kwargs["funnel_id"] == 22
    assert mock_enroll.await_args.kwargs["lead_id"] == 55
    assert trigger.status == "completed"
    assert trigger.total_sent == 1
    assert trigger.total_delivered == 1


@pytest.mark.asyncio
async def test_scheduler_email_agendado_falha_smtp_salva_previa():
    email_tpl = SimpleNamespace(
        id=10,
        name="Compra Aprovada",
        subject="Acesso",
        body_html="<p>Oi {{nome}}</p>",
        auto_create_invite=False,
        bussola_auto_create_invite=False,
    )
    email_cfg = SimpleNamespace(client_id=1, provider="resend")
    fake_db, _ = _make_db_with_models(email_tpl=email_tpl, email_cfg=email_cfg)
    trigger = SimpleNamespace(
        id=80,
        client_id=1,
        sent_as="EMAIL",
        status="processing",
        failure_reason=None,
        contact_name="João",
        total_sent=0,
        total_delivered=0,
        total_failed=0,
        processed_data={
            "email_action_type": "template",
            "email_to": "joao@exemplo.com",
            "email_template_id": 10,
            "name": "João",
        },
    )
    mock_res = {
        "success": False,
        "error": "Resend: Domínio não verificado",
        "rendered_subject": "Acesso",
        "rendered_html": "<p>Oi João</p>",
    }

    with patch("services.scheduler.email_processor.send_single_email", new_callable=AsyncMock, return_value=mock_res), patch(
        "services.scheduler.email_processor.rabbitmq.publish_event", new_callable=AsyncMock
    ):
        await execute_scheduled_webhook_email_trigger(fake_db, trigger)

    assert trigger.status == "failed"
    assert trigger.total_failed == 1
    assert "Domínio não verificado" in trigger.failure_reason
    assert trigger.processed_data["email_subject_rendered"] == "Acesso"
    assert trigger.processed_data["email_body_html_rendered"] == "<p>Oi João</p>"
