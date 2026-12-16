import asyncio
import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from routers.webhooks_public import GLOBAL_DEDUPLICATION_LOCKS, GLOBAL_WEBHOOK_LOCKS, handle_external_webhook
from services.webhooks_parsing.payload_parser import parse_webhook_payload


def _base_liveflow_payload(
    event="lead_registered",
    status="inscrito",
    status_label="Novo inscrito",
    test=False,
    saw_offer=False,
    clicked_offer=False,
    clicked_whatsapp=False,
    extra=None,
):
    payload = {
        "lead": {
            "id": 0,
            "name": "Lead de Teste",
            "email": "teste@exemplo.com",
            "phone": "+5511999998888",
            "saw_offer": saw_offer,
            "utm_source": "teste_webhook",
            "clicked_offer": clicked_offer,
            "clicked_whatsapp": clicked_whatsapp,
            "watch_time_seconds": 645,
            "watch_time_formatted": "10:45",
        },
        "test": test,
        "event": event,
        "status": status,
        "webinar": {
            "id": 40,
            "slug": "teta-de-vaca",
            "title": "teta de vaca",
        },
        "timestamp": "2026-12-15T23:18:33.416817-03:00",
        "status_label": status_label,
    }
    if extra is not None:
        payload["extra"] = extra
    return payload


class TestLiveFlowParser:
    def test_parse_sent_chat_message(self):
        payload = _base_liveflow_payload(
            event="sent_chat_message",
            status="enviou_mensagem_chat",
            status_label="Enviou mensagem no chat",
            test=True,
            extra={"chat_message": "Mensagem de exemplo no chat"},
        )
        res = parse_webhook_payload("liveflow", payload)

        assert res["event_type"] == "sent_chat_message"
        assert res["raw_status"] == "Enviou mensagem no chat"
        assert res["name"] == "Lead de Teste"
        assert res["first_name"] == "Lead"
        assert res["email"] == "teste@exemplo.com"
        assert res["phone"] == "5511999998888"
        assert res["utm_source"] == "teste_webhook"
        assert res["product_name"] == "teta de vaca"
        assert res["webinar_id"] == "40"
        assert res["webinar_slug"] == "teta-de-vaca"
        assert res["webinar_title"] == "teta de vaca"
        assert res["watch_time_seconds"] == "645"
        assert res["watch_time_formatted"] == "10:45"
        assert res["chat_message"] == "Mensagem de exemplo no chat"
        assert res["saw_offer"] == "Não"
        assert res["clicked_offer"] == "Não"
        assert res["clicked_whatsapp"] == "Não"
        assert res["event_time"] == "2026-12-15T23:18:33.416817-03:00"
        assert res["is_test"] is True

    @pytest.mark.parametrize(
        "event,status,status_label,saw,clicked,wpp",
        [
            ("lead_registered", "inscrito", "Novo inscrito", False, False, False),
            ("saw_offer", "viu_a_oferta", "Viu a oferta", True, False, False),
            ("clicked_offer", "clicou_na_oferta", "Clicou na oferta", True, True, False),
            ("clicked_whatsapp", "clicou_no_whatsapp", "Clicou no WhatsApp", True, False, True),
            ("watched_end", "assistiu_ate_o_final", "Chegou ao final do vídeo", False, False, False),
        ],
    )
    def test_parse_all_liveflow_events(self, event, status, status_label, saw, clicked, wpp):
        payload = _base_liveflow_payload(
            event=event,
            status=status,
            status_label=status_label,
            test=False,
            saw_offer=saw,
            clicked_offer=clicked,
            clicked_whatsapp=wpp,
        )
        res = parse_webhook_payload("liveflow", payload)

        assert res["event_type"] == event
        assert res["raw_status"] == status_label
        assert res["product_name"] == "teta de vaca"
        assert res["phone"] == "5511999998888"
        assert res["saw_offer"] == ("Sim" if saw else "Não")
        assert res["clicked_offer"] == ("Sim" if clicked else "Não")
        assert res["clicked_whatsapp"] == ("Sim" if wpp else "Não")
        assert res["is_test"] is False

    def test_autodetect_liveflow_under_generic_platform(self):
        payload = _base_liveflow_payload(
            event="clicked_whatsapp",
            status="clicou_no_whatsapp",
            status_label="Clicou no WhatsApp",
            test=False,
            saw_offer=True,
            clicked_whatsapp=True,
        )
        res = parse_webhook_payload("outra", payload)

        assert res["event_type"] == "clicked_whatsapp"
        assert res["product_name"] == "teta de vaca"
        assert res["webinar_slug"] == "teta-de-vaca"
        assert res["clicked_whatsapp"] == "Sim"

    def test_fallback_to_portuguese_status_when_event_missing(self):
        payload = _base_liveflow_payload(
            event="",
            status="assistiu_ate_o_final",
            status_label="Chegou ao final do vídeo",
            test=False,
        )
        res = parse_webhook_payload("liveflow", payload)

        assert res["event_type"] == "watched_end"
        assert res["raw_status"] == "Chegou ao final do vídeo"


class TestLiveFlowTestWebhookBehavior:
    def setup_method(self):
        GLOBAL_WEBHOOK_LOCKS.clear()
        GLOBAL_DEDUPLICATION_LOCKS.clear()

    def test_liveflow_test_true_is_ignored_and_logged_without_firing_automations(self):
        integration_id = uuid.uuid4()
        mock_integration = MagicMock()
        mock_integration.id = integration_id
        mock_integration.client_id = 1
        mock_integration.name = "Webinário LiveFlow"
        mock_integration.platform = "liveflow"
        mock_integration.status = "active"
        mock_integration.custom_fields_mapping = {}
        mock_integration.upsell_products = []
        mock_integration.discovered_products = []

        mock_mapping = MagicMock()
        mock_mapping.id = 99
        mock_mapping.event_type = "lead_registered"
        mock_mapping.product_name = None
        mock_mapping.feedback_filter = None
        mock_mapping.is_active = True

        mock_db = MagicMock()
        mock_query = mock_db.query.return_value
        mock_query.filter.return_value.first.return_value = mock_integration
        mock_query.filter.return_value.all.return_value = [mock_mapping]

        def refresh_side_effect(obj):
            if getattr(obj, "id", None) is None:
                obj.id = 555

        mock_db.refresh.side_effect = refresh_side_effect

        payload = _base_liveflow_payload(
            event="lead_registered",
            status="inscrito",
            status_label="Novo inscrito",
            test=True,
        )
        raw_body = json.dumps(payload).encode("utf-8")

        mock_request = MagicMock()
        mock_request.method = "POST"
        mock_request.headers = {}
        mock_request.query_params = {}
        mock_request.body = AsyncMock(return_value=raw_body)

        mock_bg = MagicMock()

        with patch("routers.webhooks_public.rabbitmq.publish_event", new_callable=AsyncMock):
            response = asyncio.run(
                handle_external_webhook(
                    integration_uuid=str(integration_id),
                    request=mock_request,
                    background_tasks=mock_bg,
                    db=mock_db,
                )
            )

        assert response["status"] == "ignored"
        assert response["reason"] == "test_webhook_ignored"
        assert response["history_id"] == 555

        # Garante que o registro foi criado no histórico com status 'ignored'
        added_history = mock_db.add.call_args[0][0]
        assert added_history.status == "ignored"
        assert "test=true" in (added_history.error_message or "")
        assert added_history.event_type == "lead_registered"
        assert added_history.processed_data["product_name"] == "teta de vaca"
        assert added_history.processed_data["phone"] == "5511999998888"

        # Garante que NENHUMA automação/disparo em background foi enfileirada
        mock_bg.add_task.assert_not_called()
