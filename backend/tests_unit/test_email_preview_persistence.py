from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from services.email_service import send_single_email
from services.webhook_automation.email_actions import process_webhook_email_actions


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload
        self.text = str(payload)

    def json(self):
        return self._payload


@pytest.mark.asyncio
async def test_send_single_email_brevo_retorna_assunto_e_html_renderizados():
    cfg = SimpleNamespace(
        client_id=1,
        provider="brevo",
        from_name="ZapJords",
        from_email="no-reply@exemplo.com",
        brevo_api_key="xkeysib-fake-key",
    )

    fake_client = AsyncMock()
    fake_client.post.return_value = _FakeResponse(201, {"messageId": "<msg-123>"})
    fake_cm = AsyncMock()
    fake_cm.__aenter__.return_value = fake_client
    fake_cm.__aexit__.return_value = False

    with patch("services.email_service.decrypt_token", return_value="xkeysib-real"), patch(
        "services.email_service.httpx.AsyncClient", return_value=fake_cm
    ):
        result = await send_single_email(
            config=cfg,
            to_email="maria@exemplo.com",
            subject="Bem-vinda, {{primeiro_nome}}!",
            body_html="<h1>Olá {{nome}}</h1><p>Produto: {{produto}}</p>",
            recipient_name={"name": "Maria Silva", "product_name": "Bússola"},
            invite_config={"auto_create_invite": False, "bussola_auto_create_invite": False},
        )

    assert result["success"] is True
    assert result["message_id"] == "<msg-123>"
    assert result["rendered_subject"] == "Bem-vinda, Maria!"
    assert "Olá Maria Silva" in result["rendered_html"]
    assert "Produto: Bússola" in result["rendered_html"]


@pytest.mark.asyncio
async def test_send_single_email_resend_falha_ainda_retorna_conteudo_renderizado():
    cfg = SimpleNamespace(
        client_id=1,
        provider="resend",
        from_name="ZapJords",
        from_email="no-reply@exemplo.com",
        resend_api_key="re_fake_key",
    )

    fake_client = AsyncMock()
    fake_client.post.return_value = _FakeResponse(400, {"message": "Domínio não verificado"})
    fake_cm = AsyncMock()
    fake_cm.__aenter__.return_value = fake_client
    fake_cm.__aexit__.return_value = False

    with patch("services.email_service.decrypt_token", return_value="re_real"), patch(
        "services.email_service.httpx.AsyncClient", return_value=fake_cm
    ):
        result = await send_single_email(
            config=cfg,
            to_email="joao@exemplo.com",
            subject="Acesso liberado para {{primeiro_nome}}",
            body_html="<p>Olá {{nome}}, confira seu acesso.</p>",
            recipient_name={"name": "João Souza"},
            invite_config={"auto_create_invite": False, "bussola_auto_create_invite": False},
        )

    assert result["success"] is False
    assert "Resend:" in result["error"]
    assert result["rendered_subject"] == "Acesso liberado para João"
    assert "Olá João Souza" in result["rendered_html"]


@pytest.mark.asyncio
async def test_process_webhook_email_actions_salva_previa_em_processed_data_sem_mutar_variables():
    added_records = []
    fake_db = MagicMock()
    fake_db.add.side_effect = added_records.append

    email_tpl = SimpleNamespace(
        id=10,
        name="Compra Aprovada - Bússola",
        subject="Seu acesso, {{primeiro_nome}}",
        body_html="<p>Oi {{nome}}</p>",
        auto_create_invite=False,
        bussola_auto_create_invite=False,
    )
    email_cfg = SimpleNamespace(client_id=1, provider="brevo")

    def _query_side_effect(model):
        q = MagicMock()
        if getattr(model, "__name__", "") == "EmailTemplate":
            q.filter.return_value.first.return_value = email_tpl
        else:
            q.filter.return_value.first.return_value = email_cfg
        return q

    fake_db.query.side_effect = _query_side_effect

    mapping = SimpleNamespace(integration_id=5, email_subject=None)
    history = SimpleNamespace(
        id=99,
        integration_id=5,
        event_type="compra_aprovada",
        status="pending",
        processed_data={},
        duplicate_count=0,
    )
    original_variables = {"name": "Claudia Guedes", "email": "claudia@exemplo.com", "product_name": "Bússola"}

    mock_send_result = {
        "success": True,
        "message_id": "m-1",
        "rendered_subject": "Seu acesso, Claudia",
        "rendered_html": "<p>Oi Claudia Guedes</p>",
    }

    with patch("services.email_service.send_single_email", new_callable=AsyncMock, return_value=mock_send_result), patch(
        "services.webhook_automation.email_actions.rabbitmq.publish_event", new_callable=AsyncMock
    ):
        is_email_only = await process_webhook_email_actions(
            db=fake_db,
            client_id=1,
            mapping=mapping,
            history=history,
            phone="5521988323274",
            variables=original_variables,
            has_email_action=True,
            email_template_id=10,
            email_funnel_id=None,
            has_whatsapp_action=False,
        )

    assert is_email_only is True
    assert len(added_records) == 1
    trigger = added_records[0]
    assert trigger.sent_as == "EMAIL"
    assert trigger.status == "completed"
    assert trigger.processed_data["email_to"] == "claudia@exemplo.com"
    assert trigger.processed_data["email_template_name"] == "Compra Aprovada - Bússola"
    assert trigger.processed_data["email_subject_rendered"] == "Seu acesso, Claudia"
    assert trigger.processed_data["email_body_html_rendered"] == "<p>Oi Claudia Guedes</p>"
    assert "email_body_html_rendered" not in original_variables
