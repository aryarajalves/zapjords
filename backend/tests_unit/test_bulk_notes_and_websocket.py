import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime, timezone
import models

# 1. Teste de Fallback do Inbox ID em ensure_conversation
@pytest.mark.asyncio
@patch("core.worker.handlers.whatsapp.SessionLocal")
@patch("core.worker.handlers.whatsapp.rabbitmq", new_callable=AsyncMock)
async def test_whatsapp_delivery_emits_websocket_bulk_progress(mock_rabbitmq, mock_session_local):
    db_session = MagicMock()
    mock_session_local.return_value = db_session
    db_session.bind.dialect.name = 'sqlite'
    
    # Mock do trigger pai do bulk
    trigger_pai = models.ScheduledTrigger(
        id=30,
        client_id=1,
        contact_phone="5585999999999",
        is_bulk=True,
        template_name="welcome_template",
        status="processing",
        total_sent=10,
        total_delivered=2,
        total_read=1,
        total_contacts=10,
        total_failed=0,
        total_cost=0.70
    )
    
    # Mock da mensagem
    msg_status = models.MessageStatus(
        id=200,
        message_id="987654",
        trigger_id=30,
        status="sent",
        phone_number="5585999999999",
        delivered_counted=False
    )
    
    # Mocks do DB
    db_session.query.return_value.filter.return_value.first.return_value = msg_status
    db_session.query.return_value.get.return_value = trigger_pai
    
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "statuses": [{
                        "id": "wamid.987654",
                        "status": "delivered",
                        "recipient_id": "5585999999999",
                        "timestamp": "1600000000"
                    }]
                }
            }]
        }]
    }
    
    # Execute handle_whatsapp_event
    from core.worker.handlers.whatsapp import handle_whatsapp_event
    await handle_whatsapp_event(payload)
    
    # Garante que atualizou os dados no trigger e salvou
    db_session.commit.assert_called()
    
    # Garante que enviou o evento bulk_progress via RabbitMQ
    # Nota: No mock do banco de dados, o execute(text(UPDATE...)) não altera o objeto
    # python mockado em memória, portanto total_delivered permanece 2.
    mock_rabbitmq.publish_event.assert_called_with("bulk_progress", {
        "trigger_id": 30,
        "status": "processing",
        "sent": 10,
        "total_sent": 10,
        "failed": 0,
        "total_failed": 0,
        "total_contacts": 10,
        "total": 10,
        "delivered": 2, 
        "total_delivered": 2, 
        "read": 1,
        "total_read": 1,
        "interactions": 0,
        "total_interactions": 0,
        "blocked": 0,
        "total_blocked": 0,
        "cost": 0.70,
        "total_cost": 0.70
    })
