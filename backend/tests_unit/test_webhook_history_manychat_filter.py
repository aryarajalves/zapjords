import os
import sys
import uuid
from unittest.mock import MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import models
from routers.webhooks.history import list_webhook_history


def _seed_history_items(db_session):
    client = models.Client(name=f"Cliente ManyChat Filter {uuid.uuid4().hex[:6]}")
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

    records = [
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            processed_data={
                "name": "Lead Erro System Field",
                "manychat_sync": {
                    "status": "failed",
                    "error": "O contato já existe no ManyChat, mas System Field 'Phone' está vazio.",
                    "contact": {"status": "existed", "id": None},
                    "tag": {"status": "pending", "name": "WebinarVendCotas27"},
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            processed_data={
                "name": "Lead Partial Success",
                "manychat_sync": {
                    "status": "partial_success",
                    "error": "Tag error: 400",
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            processed_data={
                "name": "Lead Sucesso",
                "manychat_sync": {
                    "status": "success",
                    "error": None,
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            processed_data={
                "name": "Lead Pendente",
                "manychat_sync": {
                    "status": "pending",
                    "error": None,
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            processed_data={
                "name": "Lead Ignorado",
                "manychat_sync": {
                    "status": "skipped",
                    "error": None,
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            processed_data={"name": "Lead Sem ManyChat"},
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            processed_data=None,
        ),
    ]
    db_session.add_all(records)
    db_session.commit()
    return client, integration


def test_filter_manychat_status_failed_returns_only_errors(db_session):
    client, integration = _seed_history_items(db_session)
    dummy_user = MagicMock()

    res = list_webhook_history(
        integration_id=str(integration.id),
        page=1,
        limit=20,
        manychat_status="failed",
        x_client_id=client.id,
        db=db_session,
        current_user=dummy_user,
    )

    names = [item.processed_data["name"] for item in res["items"]]
    assert res["total"] == 2
    assert set(names) == {"Lead Erro System Field", "Lead Partial Success"}


def test_filter_manychat_status_success_pending_skipped(db_session):
    client, integration = _seed_history_items(db_session)
    dummy_user = MagicMock()

    for expected_status, expected_name in [
        ("success", "Lead Sucesso"),
        ("pending", "Lead Pendente"),
        ("skipped", "Lead Ignorado"),
    ]:
        res = list_webhook_history(
            integration_id=str(integration.id),
            page=1,
            limit=20,
            manychat_status=expected_status,
            x_client_id=client.id,
            db=db_session,
            current_user=dummy_user,
        )
        assert res["total"] == 1
        assert res["items"][0].processed_data["name"] == expected_name


def test_filter_manychat_status_invalid_value_ignored_safely(db_session):
    client, integration = _seed_history_items(db_session)
    dummy_user = MagicMock()

    res = list_webhook_history(
        integration_id=str(integration.id),
        page=1,
        limit=20,
        manychat_status="'; DROP TABLE webhook_history;--",
        x_client_id=client.id,
        db=db_session,
        current_user=dummy_user,
    )

    assert res["total"] == 7


def test_filter_manychat_status_failed_pagination_and_empty_result(db_session):
    client, integration = _seed_history_items(db_session)
    dummy_user = MagicMock()

    page1 = list_webhook_history(
        integration_id=str(integration.id),
        page=1,
        limit=1,
        manychat_status="failed",
        x_client_id=client.id,
        db=db_session,
        current_user=dummy_user,
    )
    assert page1["total"] == 2
    assert page1["total_pages"] == 2
    assert len(page1["items"]) == 1

    # Integração vazia sem registros com erro
    empty_integration = models.WebhookIntegration(
        client_id=client.id,
        name="Sem Erros",
        platform="hotmart",
        status="active",
    )
    db_session.add(empty_integration)
    db_session.commit()
    db_session.refresh(empty_integration)

    empty_res = list_webhook_history(
        integration_id=str(empty_integration.id),
        page=1,
        limit=20,
        manychat_status="failed",
        x_client_id=client.id,
        db=db_session,
        current_user=dummy_user,
    )
    assert empty_res["total"] == 0
    assert empty_res["items"] == []
    assert empty_res["total_pages"] == 1


def test_filter_manychat_status_failed_other_excludes_missing_phone(db_session):
    client = models.Client(name="Cliente Sem Numero")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    integration = models.WebhookIntegration(
        client_id=client.id,
        name="ManyChat Filtro Erros",
        platform="hotmart",
        status="active",
    )
    db_session.add(integration)
    db_session.commit()
    db_session.refresh(integration)

    rows = [
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="PURCHASE_APPROVED",
            status="success",
            processed_data={
                "name": "Sem Telefone Webhook",
                "manychat_sync": {
                    "status": "failed",
                    "error": "Erro: Telefone ausente ou inválido no webhook recebido",
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="PURCHASE_APPROVED",
            status="success",
            processed_data={
                "name": "WhatsApp ID Invalido ManyChat",
                "manychat_sync": {
                    "status": "failed",
                    "error": 'API Error 400: {"status":"error","message":"Validation error","details":{"messages":{"wa_id":{"message":["The input value is not a valid WhatsApp ID"]}}}}',
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="PURCHASE_APPROVED",
            status="success",
            processed_data={
                "name": "Erro API ManyChat",
                "manychat_sync": {
                    "status": "failed",
                    "error": "API Error 500: Internal Server Error",
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="PURCHASE_APPROVED",
            status="success",
            processed_data={
                "name": "Erro Tag ManyChat",
                "manychat_sync": {
                    "status": "partial_success",
                    "error": "Tag error: tag not found",
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="PURCHASE_APPROVED",
            status="success",
            processed_data={
                "name": "Falha Sem Mensagem",
                "manychat_sync": {
                    "status": "failed",
                    "error": None,
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="PURCHASE_APPROVED",
            status="success",
            processed_data={
                "name": "Sucesso",
                "manychat_sync": {"status": "success", "error": None},
            },
        ),
    ]
    db_session.add_all(rows)
    db_session.commit()

    dummy_user = MagicMock()

    res_all_errors = list_webhook_history(
        integration_id=str(integration.id),
        page=1,
        limit=20,
        manychat_status="failed",
        x_client_id=client.id,
        db=db_session,
        current_user=dummy_user,
    )
    assert res_all_errors["total"] == 5

    res_other = list_webhook_history(
        integration_id=str(integration.id),
        page=1,
        limit=20,
        manychat_status="failed_other",
        x_client_id=client.id,
        db=db_session,
        current_user=dummy_user,
    )
    names = {item.processed_data["name"] for item in res_other["items"]}
    assert res_other["total"] == 3
    assert names == {"Erro API ManyChat", "Erro Tag ManyChat", "Falha Sem Mensagem"}
