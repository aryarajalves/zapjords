from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

import models
from core.engine.nodes.send_email import handle_send_email_node


def _setup_client_and_funnel(db_session, suffix="1"):
    client = models.Client(name=f"Empresa Email {suffix}")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    funnel = models.Funnel(client_id=client.id, name=f"Funil Email {suffix}", steps={"nodes": [], "edges": []})
    db_session.add(funnel)
    db_session.commit()
    db_session.refresh(funnel)

    cfg = models.EmailConfig(
        client_id=client.id,
        smtp_host="smtp.teste.com",
        smtp_port=587,
        smtp_user="user@teste.com",
        smtp_password="secret",
        from_email="nao-responda@teste.com",
        from_name="Teste",
    )
    db_session.add(cfg)

    tpl = models.EmailTemplate(
        client_id=client.id,
        name="Boas-vindas",
        subject="Bem-vindo, {{name}}!",
        body_html="<p>Olá!</p>",
        is_active=True,
    )
    db_session.add(tpl)
    db_session.commit()
    db_session.refresh(tpl)
    return client, funnel, tpl


@pytest.mark.asyncio
async def test_send_email_node_envia_com_email_em_processed_data(db_session):
    client, funnel, tpl = _setup_client_and_funnel(db_session, "1")
    trigger = models.ScheduledTrigger(
        client_id=client.id,
        funnel_id=funnel.id,
        status="processing",
        contact_phone="5511999999999",
        contact_name="Maria",
        processed_data={"email": "maria@exemplo.com", "name": "Maria"},
        scheduled_time=datetime.now(timezone.utc),
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    node = {"id": "email-1", "type": "sendEmailNode", "data": {"emailTemplateId": tpl.id}}

    with patch("services.email_service.send_single_email", new_callable=AsyncMock, return_value={"success": True}) as mock_send:
        res = await handle_send_email_node(
            db_session,
            trigger,
            node,
            contact_phone="5511999999999",
            apply_vars_func=lambda s: s.replace("{{name}}", "Maria"),
        )

    assert res == "sent"
    mock_send.assert_awaited_once()
    kwargs = mock_send.call_args.kwargs
    assert kwargs["to_email"] == "maria@exemplo.com"
    assert kwargs["subject"] == "Bem-vindo, Maria!"


@pytest.mark.asyncio
async def test_send_email_node_busca_fallback_em_webhook_lead(db_session):
    client, funnel, tpl = _setup_client_and_funnel(db_session, "2")
    lead = models.WebhookLead(
        client_id=client.id,
        name="Carlos",
        phone="5511888887777",
        email="carlos@exemplo.com",
    )
    db_session.add(lead)
    trigger = models.ScheduledTrigger(
        client_id=client.id,
        funnel_id=funnel.id,
        status="processing",
        contact_phone="5511888887777",
        contact_name="Carlos",
        processed_data={},
        scheduled_time=datetime.now(timezone.utc),
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    node = {"id": "email-2", "type": "sendEmailNode", "data": {"emailTemplateId": tpl.id}}

    with patch("services.email_service.send_single_email", new_callable=AsyncMock, return_value={"success": True}) as mock_send:
        res = await handle_send_email_node(db_session, trigger, node, contact_phone="5511888887777")

    assert res == "sent"
    assert mock_send.call_args.kwargs["to_email"] == "carlos@exemplo.com"


@pytest.mark.asyncio
async def test_send_email_node_retorna_no_email_quando_contato_nao_tem_email(db_session):
    client, funnel, tpl = _setup_client_and_funnel(db_session, "3")
    trigger = models.ScheduledTrigger(
        client_id=client.id,
        funnel_id=funnel.id,
        status="processing",
        contact_phone="5511777776666",
        contact_name="Sem Email",
        processed_data={},
        scheduled_time=datetime.now(timezone.utc),
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    node = {"id": "email-3", "type": "sendEmailNode", "data": {"emailTemplateId": tpl.id}}

    with patch("services.email_service.send_single_email", new_callable=AsyncMock) as mock_send:
        res = await handle_send_email_node(db_session, trigger, node, contact_phone="5511777776666")

    assert res == "no_email"
    mock_send.assert_not_called()


@pytest.mark.asyncio
async def test_send_email_node_respeita_contatos_bloqueados_por_email(db_session):
    client, funnel, tpl = _setup_client_and_funnel(db_session, "4")
    db_session.add(
        models.BlockedContact(
            client_id=client.id,
            email="bloqueado@exemplo.com",
            name="Bloqueado",
            reason="Opt-out",
        )
    )
    trigger = models.ScheduledTrigger(
        client_id=client.id,
        funnel_id=funnel.id,
        status="processing",
        contact_phone="5511666665555",
        contact_name="Bloqueado",
        processed_data={"email": "BLOQUEADO@exemplo.com"},
        scheduled_time=datetime.now(timezone.utc),
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    node = {"id": "email-4", "type": "sendEmailNode", "data": {"emailTemplateId": tpl.id}}

    with patch("services.email_service.send_single_email", new_callable=AsyncMock) as mock_send:
        res = await handle_send_email_node(db_session, trigger, node, contact_phone="5511666665555")

    assert res == "fail"
    mock_send.assert_not_called()


@pytest.mark.asyncio
async def test_send_email_node_retorna_fail_quando_envio_falha(db_session):
    client, funnel, tpl = _setup_client_and_funnel(db_session, "5")
    trigger = models.ScheduledTrigger(
        client_id=client.id,
        funnel_id=funnel.id,
        status="processing",
        contact_phone="5511555554444",
        contact_name="Ana",
        processed_data={"email": "ana@exemplo.com"},
        scheduled_time=datetime.now(timezone.utc),
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    node = {"id": "email-5", "type": "sendEmailNode", "data": {"emailTemplateId": tpl.id}}

    with patch("services.email_service.send_single_email", new_callable=AsyncMock, return_value={"success": False, "error": "SMTP timeout"}):
        res = await handle_send_email_node(db_session, trigger, node, contact_phone="5511555554444")

    assert res == "fail"
