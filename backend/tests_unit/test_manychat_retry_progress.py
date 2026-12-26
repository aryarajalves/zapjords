"""Testes unitários do lote de re-tentativa ManyChat com eventos de progresso WS."""

import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.manychat_retry import run_manychat_retry_batch


def test_run_manychat_retry_batch_emite_progresso_sucesso_falha_e_conclusao():
    published_events = []

    async def fake_publish(event_name, payload):
        published_events.append((event_name, payload))

    async def fake_sync(**kwargs):
        if kwargs["history_id"] == 101:
            return {"status": "success"}
        if kwargs["history_id"] == 102:
            return {"status": "failed", "error": "API Error 400"}
        raise RuntimeError("Timeout inesperado")

    tasks_payload = [
        {
            "client_id": 1,
            "name": "Lead 1",
            "phone": "5511999990001",
            "tag": "TagA",
            "email": None,
            "history_id": 101,
            "custom_field_name": "telefone_whatsapp",
        },
        {
            "client_id": 1,
            "name": "Lead 2",
            "phone": "5511999990002",
            "tag": "TagA",
            "email": None,
            "history_id": 102,
            "custom_field_name": "telefone_whatsapp",
        },
        {
            "client_id": 1,
            "name": "Lead 3",
            "phone": "5511999990003",
            "tag": "TagA",
            "email": None,
            "history_id": 103,
            "custom_field_name": "telefone_whatsapp",
        },
    ]

    with patch("services.manychat.sync_to_manychat_and_update_history", side_effect=fake_sync), \
         patch("rabbitmq_client.rabbitmq.publish_event", side_effect=fake_publish), \
         patch("services.manychat_retry.asyncio.sleep", new=AsyncMock()):
        summary = asyncio.run(run_manychat_retry_batch(tasks_payload, "integ-uuid-1"))

    assert summary == {"total": 3, "processed": 3, "success": 1, "failed": 2}
    assert len(published_events) == 4
    assert all(ev[0] == "manychat_retry_progress" for ev in published_events)

    # Evento inicial (0/3, faltam 3)
    assert published_events[0][1]["status"] == "running"
    assert published_events[0][1]["processed"] == 0
    assert published_events[0][1]["remaining"] == 3

    # Evento intermediário após 1º item (1/3, faltam 2, 1 sucesso)
    assert published_events[1][1]["status"] == "running"
    assert published_events[1][1]["processed"] == 1
    assert published_events[1][1]["remaining"] == 2
    assert published_events[1][1]["success"] == 1
    assert published_events[1][1]["failed"] == 0

    # Evento final (3/3, faltam 0, completed)
    assert published_events[-1][1]["status"] == "completed"
    assert published_events[-1][1]["processed"] == 3
    assert published_events[-1][1]["remaining"] == 0
    assert published_events[-1][1]["success"] == 1
    assert published_events[-1][1]["failed"] == 2


def test_run_manychat_retry_batch_lista_vazia_nao_quebra():
    published_events = []

    async def fake_publish(event_name, payload):
        published_events.append((event_name, payload))

    with patch("rabbitmq_client.rabbitmq.publish_event", side_effect=fake_publish):
        summary = asyncio.run(run_manychat_retry_batch([], "integ-uuid-empty"))

    assert summary == {"total": 0, "processed": 0, "success": 0, "failed": 0}
    assert published_events == []
