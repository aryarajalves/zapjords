"""Testes unitários de filtro por período (date_from/date_to BRT) e retry ManyChat filtrado."""

import asyncio
from datetime import datetime, timezone
import os
import sys
from unittest.mock import MagicMock

from fastapi import BackgroundTasks

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import models
from routers.webhooks.history import (
    RetryManyChatRequest,
    list_webhook_history,
    retry_manychat_history,
)


def _seed_range_data(db_session):
    client = models.Client(name="Cliente Periodo")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    integration = models.WebhookIntegration(
        client_id=client.id,
        name="VendaCota",
        platform="hotmart",
        status="active",
    )
    db_session.add(integration)
    db_session.commit()
    db_session.refresh(integration)

    mapping = models.WebhookEventMapping(
        integration_id=integration.id,
        event_type="purchase_approved",
        manychat_active=True,
        manychat_tag="VendaCotaTag",
    )
    db_session.add(mapping)

    # Datas em UTC convertidas para BRT (UTC-3):
    # - 2026-12-20 02:30 UTC -> 2026-12-19 23:30 BRT (fora de 20..22!)
    # - 2026-12-20 15:00 UTC -> 2026-12-20 12:00 BRT (dentro de 20..22)
    # - 2026-12-22 23:00 UTC -> 2026-12-22 20:00 BRT (dentro de 20..22, mas número inválido)
    # - 2026-12-23 02:30 UTC -> 2026-12-22 23:30 BRT (ainda dia 22 em BRT! dentro de 20..22)
    # - 2026-12-25 15:00 UTC -> 2026-12-25 12:00 BRT (fora de 20..22)
    rows = [
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            created_at=datetime(2026, 12, 20, 2, 30, tzinfo=timezone.utc),
            payload={"name": "Dia 19 BRT", "phone": "5511999990001"},
            processed_data={
                "name": "Dia 19 BRT",
                "phone": "5511999990001",
                "manychat_sync": {"status": "failed", "error": "API Error 500"},
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            created_at=datetime(2026, 12, 20, 15, 0, tzinfo=timezone.utc),
            payload={"name": "Dia 20 BRT", "phone": "5511999990002"},
            processed_data={
                "name": "Dia 20 BRT",
                "phone": "5511999990002",
                "manychat_sync": {"status": "failed", "error": "API Error 500"},
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            created_at=datetime(2026, 12, 22, 23, 0, tzinfo=timezone.utc),
            payload={"name": "Dia 22 Num Invalido", "phone": "212121"},
            processed_data={
                "name": "Dia 22 Num Invalido",
                "phone": "212121",
                "manychat_sync": {
                    "status": "failed",
                    "error": "The input value is not a valid WhatsApp ID",
                },
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            created_at=datetime(2026, 12, 23, 2, 30, tzinfo=timezone.utc),
            payload={"name": "Dia 22 Noite BRT", "phone": "5511999990004"},
            processed_data={
                "name": "Dia 22 Noite BRT",
                "phone": "5511999990004",
                "manychat_sync": {"status": "failed", "error": "Tag error"},
            },
        ),
        models.WebhookHistory(
            integration_id=integration.id,
            event_type="purchase_approved",
            status="processed",
            created_at=datetime(2026, 12, 25, 15, 0, tzinfo=timezone.utc),
            payload={"name": "Dia 25 BRT", "phone": "5511999990005"},
            processed_data={
                "name": "Dia 25 BRT",
                "phone": "5511999990005",
                "manychat_sync": {"status": "failed", "error": "API Error 500"},
            },
        ),
    ]
    db_session.add_all(rows)
    db_session.commit()
    return client, integration


def test_list_history_filtra_periodo_brt_com_virada_de_dia(db_session):
    client, integration = _seed_range_data(db_session)
    res = list_webhook_history(
        integration_id=str(integration.id),
        page=1,
        limit=50,
        date_from="2026-12-20",
        date_to="2026-12-22",
        x_client_id=client.id,
        db=db_session,
        current_user=MagicMock(),
    )
    names = {item.processed_data["name"] for item in res["items"]}
    assert res["total"] == 3
    assert names == {"Dia 20 BRT", "Dia 22 Num Invalido", "Dia 22 Noite BRT"}


def test_retry_manychat_respeita_periodo_e_filtro_failed_other(db_session):
    client, integration = _seed_range_data(db_session)
    bg = BackgroundTasks()
    body = RetryManyChatRequest(
        apply_filters=True,
        date_from="2026-12-20",
        date_to="2026-12-22",
        manychat_status="failed_other",
    )

    res = asyncio.run(
        retry_manychat_history(
            integration_id=str(integration.id),
            background_tasks=bg,
            body=body,
            x_client_id=client.id,
            db=db_session,
            current_user=MagicMock(),
        )
    )

    assert res["status"] == "started"
    assert res["queued_count"] == 2
    assert len(bg.tasks) == 1
    queued_names = {t["name"] for t in bg.tasks[0].args[0]}
    assert queued_names == {"Dia 20 BRT", "Dia 22 Noite BRT"}
