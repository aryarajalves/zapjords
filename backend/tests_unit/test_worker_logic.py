import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from worker import handle_bulk_send, handle_funnel_execution
import asyncio
import models

@pytest.fixture
def mock_rabbitmq():
    with patch("worker.rabbitmq") as mock:
        yield mock

@pytest.mark.asyncio
async def test_handle_bulk_send_funnel(db_session, mock_rabbitmq):
    """Testa que handle_bulk_send despacha corretamente um job de funil em massa."""
    # Cria um trigger no banco de teste para que o lock check passe
    trigger = models.ScheduledTrigger(
        id=8001,
        client_id=1,
        status='queued',
        is_bulk=True,
    )
    db_session.add(trigger)
    db_session.commit()

    data = {
        "trigger_id": 8001,
        "type": "funnel_bulk",
        "funnel_id": 10,
        "contacts": ["5585999999999"],
        "delay": 5,
        "concurrency": 2
    }

    with patch("core.worker.handlers.bulk.process_bulk_funnel", new_callable=AsyncMock) as mock_process:
        await handle_bulk_send(data)
        mock_process.assert_called_once_with(
            trigger_id=8001,
            funnel_id=10,
            contacts=["5585999999999"],
            delay=5,
            concurrency=2
        )

@pytest.mark.asyncio
async def test_handle_bulk_send_template(db_session, mock_rabbitmq):
    """Testa que handle_bulk_send despacha corretamente um job de envio de template em massa."""
    trigger = models.ScheduledTrigger(
        id=8002,
        client_id=1,
        status='queued',
        is_bulk=True,
    )
    db_session.add(trigger)
    db_session.commit()

    data = {
        "trigger_id": 8002,
        "template_name": "hello_world",
        "contacts": ["5585999999999"],
        "delay": 10,
        "concurrency": 3,
        "language": "en_US"
    }

    with patch("core.worker.handlers.bulk.process_bulk_send", new_callable=AsyncMock) as mock_process:
        await handle_bulk_send(data)
        mock_process.assert_called_once_with(
            trigger_id=8002,
            template_name="hello_world",
            contacts=["5585999999999"],
            delay=10,
            concurrency=3,
            language="en_US",
            components=None,
            direct_message=None,
            direct_message_params=None
        )

@pytest.mark.asyncio
async def test_handle_funnel_execution_success(db_session):
    """Testa que handle_funnel_execution executa o funil quando o trigger existe."""
    trigger = models.ScheduledTrigger(
        id=8003,
        client_id=1,
        status='processing',
        is_bulk=False,
        funnel_id=10,
    )
    db_session.add(trigger)
    db_session.commit()

    data = {
        "trigger_id": 8003,
        "contact_phone": "5585999999999",
        "conversation_id": 1000,
        "funnel_id": 10
    }

    with patch("core.worker.handlers.funnel.execute_funnel", new_callable=AsyncMock) as mock_execute:
        with patch("core.worker.handlers.funnel.ChatwootClient"):
            await handle_funnel_execution(data)
            mock_execute.assert_called_once()

@pytest.mark.asyncio
async def test_handle_funnel_execution_suppression(db_session):
    """Testa que handle_funnel_execution ignora triggers já em estado final (completed)."""
    trigger = models.ScheduledTrigger(
        id=8004,
        client_id=1,
        status='completed',
        is_bulk=False,
        funnel_id=10,
    )
    db_session.add(trigger)
    db_session.commit()

    data = {
        "trigger_id": 8004,
        "contact_phone": "5585999999999",
        "conversation_id": 1000
    }

    with patch("core.worker.handlers.funnel.execute_funnel", new_callable=AsyncMock) as mock_execute:
        with patch("core.worker.handlers.funnel.ChatwootClient"):
            await handle_funnel_execution(data)

            # Trigger já concluído deve ser pulado — execute_funnel NÃO deve ser chamado
            mock_execute.assert_not_called()
