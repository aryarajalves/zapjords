import asyncio
import os
import sys
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import BackgroundTasks
import models
from routers.webhooks.history import (
    RetryManyChatRequest,
    _run_manychat_retry_batch,
    retry_manychat_history,
    sync_all_webhook_history,
)


def _setup_integration_with_manychat(db_session):
    client = models.Client(name=f"Cliente Retry MC {uuid.uuid4().hex[:6]}")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    integration = models.WebhookIntegration(
        client_id=client.id,
        name="Webhook VendaCota",
        platform="hotmart",
        status="active",
    )
    db_session.add(integration)
    db_session.commit()
    db_session.refresh(integration)

    mapping = models.WebhookEventMapping(
        integration_id=integration.id,
        event_type="compra_aprovada",
        template_name="tpl_test",
        manychat_active=True,
        manychat_name="{{name}}",
        manychat_phone="{{phone}}",
        manychat_tag="WebinarVendCotas27",
    )
    db_session.add(mapping)
    db_session.commit()

    def _payload(name, phone, email):
        return {
            "event": "PURCHASE_APPROVED",
            "data": {
                "buyer": {
                    "name": name,
                    "checkout_phone": phone,
                    "email": email,
                },
                "purchase": {"status": "APPROVED"},
            },
        }

    h_failed = models.WebhookHistory(
        integration_id=integration.id,
        event_type="compra_aprovada",
        status="processed",
        payload=_payload("Lead Falhou", "5511999991111", "falhou@example.com"),
        processed_data={
            "name": "Lead Falhou",
            "phone": "5511999991111",
            "email": "falhou@example.com",
            "manychat_sync": {
                "status": "failed",
                "error": "System Field Phone vazio",
                "tag": {"status": "pending", "name": "WebinarVendCotas27"},
            },
        },
    )
    h_success = models.WebhookHistory(
        integration_id=integration.id,
        event_type="compra_aprovada",
        status="processed",
        payload=_payload("Lead Sucesso", "5511999992222", "sucesso@example.com"),
        processed_data={
            "name": "Lead Sucesso",
            "phone": "5511999992222",
            "email": "sucesso@example.com",
            "manychat_sync": {
                "status": "success",
                "error": None,
                "tag": {"status": "applied", "name": "WebinarVendCotas27"},
            },
        },
    )
    h_never = models.WebhookHistory(
        integration_id=integration.id,
        event_type="compra_aprovada",
        status="processed",
        payload=_payload("Lead Nunca", "5511999993333", "nunca@example.com"),
        processed_data={
            "name": "Lead Nunca",
            "phone": "5511999993333",
            "email": "nunca@example.com",
        },
    )
    db_session.add_all([h_failed, h_success, h_never])
    db_session.commit()
    for h in (h_failed, h_success, h_never):
        db_session.refresh(h)

    return client, integration, h_failed, h_success, h_never


def test_retry_manychat_queues_only_failed_records(db_session):
    client, integration, h_failed, h_success, h_never = _setup_integration_with_manychat(db_session)
    bg = BackgroundTasks()

    res = asyncio.run(
        retry_manychat_history(
            integration_id=str(integration.id),
            background_tasks=bg,
            body=None,
            x_client_id=client.id,
            db=db_session,
            current_user=MagicMock(),
        )
    )

    assert res["status"] == "started"
    assert res["queued_count"] == 1
    assert len(bg.tasks) == 1
    queued_items = bg.tasks[0].args[0]
    assert [item["history_id"] for item in queued_items] == [h_failed.id]
    assert queued_items[0]["tag"] == "WebinarVendCotas27"


def test_retry_manychat_respects_selected_history_ids(db_session):
    client, integration, h_failed, h_success, h_never = _setup_integration_with_manychat(db_session)
    bg = BackgroundTasks()

    res = asyncio.run(
        retry_manychat_history(
            integration_id=str(integration.id),
            background_tasks=bg,
            body=RetryManyChatRequest(history_ids=[h_failed.id, h_never.id]),
            x_client_id=client.id,
            db=db_session,
            current_user=MagicMock(),
        )
    )

    assert res["status"] == "started"
    assert res["queued_count"] == 2
    queued_ids = {item["history_id"] for item in bg.tasks[0].args[0]}
    assert queued_ids == {h_failed.id, h_never.id}


def test_retry_manychat_returns_empty_when_no_failures(db_session):
    client = models.Client(name=f"Cliente Sem Falha {uuid.uuid4().hex[:6]}")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    integration = models.WebhookIntegration(
        client_id=client.id,
        name="Limpa",
        platform="hotmart",
        status="active",
    )
    db_session.add(integration)
    db_session.commit()
    db_session.refresh(integration)

    bg = BackgroundTasks()
    res = asyncio.run(
        retry_manychat_history(
            integration_id=str(integration.id),
            background_tasks=bg,
            body=None,
            x_client_id=client.id,
            db=db_session,
            current_user=MagicMock(),
        )
    )

    assert res["status"] == "empty"
    assert res["queued_count"] == 0
    assert len(bg.tasks) == 0


def test_retry_manychat_batch_isolates_partial_failure():
    """Cenário de risco (falha parcial): exceção no 1º item não impede o 2º de rodar."""
    mock_sync = AsyncMock(side_effect=[RuntimeError("Erro de rede no item 1"), None])
    tasks_payload = [
        {
            "client_id": 14,
            "name": "Lead 1",
            "phone": "5511911111111",
            "tag": "TagA",
            "email": "a@example.com",
            "history_id": 101,
            "custom_field_name": "whatsapp_phone",
        },
        {
            "client_id": 14,
            "name": "Lead 2",
            "phone": "5511922222222",
            "tag": "TagA",
            "email": "b@example.com",
            "history_id": 102,
            "custom_field_name": "whatsapp_phone",
        },
    ]

    with patch("services.manychat.sync_to_manychat_and_update_history", mock_sync), \
         patch("routers.webhooks.history.asyncio.sleep", new_callable=AsyncMock):
        asyncio.run(_run_manychat_retry_batch(tasks_payload, "integ-uuid-test"))

    assert mock_sync.await_count == 2
    assert mock_sync.await_args_list[1].kwargs["history_id"] == 102


def test_sync_all_skips_manychat_for_already_successful_records(db_session):
    """Regressão: SINCRONIZAR TUDO não deve re-disparar ManyChat para quem já está com status='success'."""
    client, integration, h_failed, h_success, h_never = _setup_integration_with_manychat(db_session)
    bg = BackgroundTasks()

    with patch("routers.webhooks.history.upsert_webhook_lead"):
        res = asyncio.run(
            sync_all_webhook_history(
                integration_id=str(integration.id),
                background_tasks=bg,
                x_client_id=client.id,
                db=db_session,
                current_user=MagicMock(),
            )
        )

    assert res["status"] == "success"
    # Apenas h_failed e h_never devem disparar ManyChat; h_success deve ser pulado!
    scheduled_history_ids = {t.args[5] for t in bg.tasks}
    assert h_success.id not in scheduled_history_ids
    assert h_failed.id in scheduled_history_ids
    assert h_never.id in scheduled_history_ids
