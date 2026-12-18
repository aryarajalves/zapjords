import os
import pytest
import httpx
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient
from main import app
from chatwoot_client import ChatwootClient
from database import SessionLocal
import models

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def mock_user_auth():
    # Mock para get_current_user e get_validated_client_id
    user = MagicMock()
    user.id = 1
    user.client_id = 1
    user.email = "test@example.com"
    return user

@patch("routers.triggers.stress_test.rabbitmq")
def test_stress_test_endpoint(mock_rabbit, client, mock_user_auth):
    from core.deps import get_current_user, get_validated_client_id

    # Mockar a publicação do RabbitMQ
    mock_rabbit.publish = AsyncMock()
    mock_rabbit.publish_event = AsyncMock()

    # Payload para rota
    payload = {
        "funnel_id": 1,
        "number_of_contacts": 50,
        "delay_seconds": 0,
        "concurrency_limit": 5
    }

    # Cabeçalho de autorização simulado
    headers = {
        "Authorization": "Bearer fake_token",
        "X-Client-ID": "1"
    }

    # Substituir dependências no FastAPI
    app.dependency_overrides[get_current_user] = lambda: mock_user_auth
    app.dependency_overrides[get_validated_client_id] = lambda: 1

    try:
        # Mockar a sessão do DB
        db_mock = MagicMock()
        with patch("core.deps.get_db", return_value=db_mock):
            with patch("sqlalchemy.orm.Session.commit"), \
                 patch("sqlalchemy.orm.Session.add"), \
                 patch("sqlalchemy.orm.Session.refresh"):
                
                response = client.post("/api/stress-test", json=payload, headers=headers)
                
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "success"
                assert "trigger_id" in data
                
                # Verificar se foi publicado no RabbitMQ
                mock_rabbit.publish.assert_called_once()
                mock_rabbit.publish_event.assert_called_once()
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
@patch("services.bulk_simulation.rabbitmq")
@patch("services.bulk_simulation.asyncio.sleep")
@patch("services.bulk_simulation.random.random", return_value=0.0)
async def test_simulate_lifecycle(mock_random, mock_sleep, mock_rabbit):
    from services.bulk_simulation import simulate_lifecycle
    
    # Setup mocks
    db_mock = MagicMock()
    db_mock.__enter__.return_value = db_mock
    db_mock.__exit__.return_value = False
    mock_rabbit.publish = AsyncMock()
    mock_rabbit.publish_event = AsyncMock()
    msg_mock = MagicMock()
    msg_mock.status = 'sent'
    msg_mock.delivered_counted = False
    
    # Configure DB queries
    db_mock.query.return_value.filter_by.return_value.first.return_value = msg_mock
    db_mock.query.return_value.get.return_value = MagicMock(status='completed', total_sent=10, total_failed=0, total_delivered=1, total_read=1, total_interactions=1, total_blocked=0, total_cost=0.0, total_contacts=10, processed_data={}, interaction_funnel_id=None)
    
    # Mock SessionLocal
    with patch("services.bulk_simulation.SessionLocal", return_value=db_mock), \
         patch("services.bulk_simulation.text") as mock_text:
        
        # Call simulate_lifecycle
        await simulate_lifecycle(message_id="sim_wamid_123", trigger_id=1, client_id=1)
        
        # Verify status updates and DB calls
        print("MOCK STATUS:", msg_mock.status)
        print("DB CALLS:", db_mock.mock_calls)
        print("RANDOM CALLS:", mock_random.mock_calls)
        assert msg_mock.status in ('delivered', 'read', 'interaction')
        assert db_mock.commit.called
        assert mock_rabbit.publish_event.called


@pytest.mark.asyncio
@patch("services.bulk_simulation.rabbitmq")
@patch("services.bulk_simulation.asyncio.sleep")
@patch("services.bulk_simulation.random.random", return_value=0.05)
async def test_simulate_lifecycle_keeps_sent_for_meta_queue_percent(mock_random, mock_sleep, mock_rabbit):
    from services.bulk_simulation import simulate_lifecycle

    db_mock = MagicMock()
    db_mock.__enter__.return_value = db_mock
    db_mock.__exit__.return_value = False

    msg_mock = MagicMock()
    msg_mock.status = 'sent'
    msg_mock.delivered_counted = False
    msg_mock.read_counted = False

    trigger_mock = MagicMock()
    trigger_mock.processed_data = {"simulated_meta_queue_percent": 100}

    db_mock.query.return_value.filter_by.return_value.first.return_value = msg_mock
    db_mock.query.return_value.get.return_value = trigger_mock

    with patch("services.bulk_simulation.SessionLocal", return_value=db_mock):
        await simulate_lifecycle(message_id="sim_queue_1", trigger_id=1, client_id=1)

    assert msg_mock.status == 'sent'
    assert msg_mock.delivered_counted is False
    assert msg_mock.read_counted is False
    db_mock.commit.assert_called_once()
    db_mock.execute.assert_not_called()


@pytest.mark.asyncio
@patch("services.bulk_simulation.rabbitmq")
@patch("services.bulk_simulation.asyncio.sleep")
@patch("services.bulk_simulation.random.random", return_value=0.95)
async def test_simulate_lifecycle_failure(mock_random, mock_sleep, mock_rabbit):
    from services.bulk_simulation import simulate_lifecycle
    
    # Setup mocks
    db_mock = MagicMock()
    db_mock.__enter__.return_value = db_mock
    db_mock.__exit__.return_value = False
    mock_rabbit.publish_event = AsyncMock()
    msg_mock = MagicMock()
    msg_mock.status = 'sent'
    msg_mock.failure_reason = None
    
    trigger_mock = MagicMock(status='completed', total_sent=10, total_failed=0, total_delivered=1, total_read=1, total_interactions=1, total_blocked=0, total_cost=0.0, total_contacts=10, processed_data={})

    def side_effect(model):
        if model == models.MessageStatus:
            mock_q = MagicMock()
            mock_q.filter.return_value.first.return_value = msg_mock
            mock_q.filter_by.return_value.first.return_value = msg_mock
            return mock_q
        elif model == models.ScheduledTrigger:
            mock_q = MagicMock()
            mock_q.get.return_value = trigger_mock
            mock_q.filter_by.return_value.first.return_value = trigger_mock
            return mock_q
        return MagicMock()

    db_mock.query.side_effect = side_effect
    
    # Mock SessionLocal
    with patch("services.bulk_simulation.SessionLocal", return_value=db_mock), \
         patch("services.bulk_simulation.text") as mock_text:
        
        # Call simulate_lifecycle
        await simulate_lifecycle(message_id="sim_wamid_123", trigger_id=1, client_id=1)
        
        # Verify status is failed and has a Meta/WhatsApp failure reason
        assert msg_mock.status == 'failed'
        assert msg_mock.failure_reason is not None
        assert any(err.lower() in msg_mock.failure_reason.lower() for err in ["template", "131049", "131026", "serviço", "131000", "lista de exclusão"])
        assert db_mock.commit.called


@pytest.mark.asyncio
@patch("services.bulk_simulation.rabbitmq")
@patch("services.bulk_simulation.asyncio.sleep")
@patch("services.bulk_simulation.random.random", return_value=0.95)
async def test_simulate_lifecycle_with_custom_errors(mock_random, mock_sleep, mock_rabbit):
    from services.bulk_simulation import simulate_lifecycle
    
    # Setup mocks
    db_mock = MagicMock()
    db_mock.__enter__.return_value = db_mock
    db_mock.__exit__.return_value = False
    mock_rabbit.publish_event = AsyncMock()
    msg_mock = MagicMock()
    msg_mock.status = 'sent'
    msg_mock.failure_reason = None
    
    trigger_mock = MagicMock()
    trigger_mock.status = 'completed'
    trigger_mock.total_sent = 10
    trigger_mock.total_failed = 0
    trigger_mock.total_delivered = 1
    trigger_mock.total_read = 1
    trigger_mock.total_interactions = 1
    trigger_mock.total_blocked = 0
    trigger_mock.total_cost = 0.0
    trigger_mock.total_contacts = 10
    trigger_mock.processed_data = {"simulated_error_reasons": ["Lista de Exclusão (Bloqueado)"]}
    
    def side_effect(model):
        if model == models.MessageStatus:
            mock_query = MagicMock()
            mock_query.filter_by.return_value.first.return_value = msg_mock
            return mock_query
        elif model == models.ScheduledTrigger:
            mock_query = MagicMock()
            mock_query.get.return_value = trigger_mock
            mock_query.filter_by.return_value.first.return_value = trigger_mock
            return mock_query
        return MagicMock()
        
    db_mock.query.side_effect = side_effect
    
    # Mock SessionLocal
    with patch("services.bulk_simulation.SessionLocal", return_value=db_mock), \
         patch("services.bulk_simulation.text") as mock_text:
        
        # Call simulate_lifecycle
        await simulate_lifecycle(message_id="sim_wamid_123", trigger_id=1, client_id=1)
        
        # Verify status is failed and has the specific Meta/WhatsApp failure reason
        assert msg_mock.status == 'failed'
        assert msg_mock.failure_reason == "Lista de Exclusão (Bloqueado)"
        assert db_mock.commit.called


@pytest.mark.asyncio
@patch("services.bulk_simulation.rabbitmq")
@patch("services.bulk_simulation.asyncio.sleep")
@patch("services.bulk_simulation.random.random", return_value=0.95)
async def test_simulate_lifecycle_aborts_trigger_on_low_quality(mock_random, mock_sleep, mock_rabbit):
    from services.bulk_simulation import simulate_lifecycle
    
    # Setup mocks
    db_mock = MagicMock()
    db_mock.__enter__.return_value = db_mock
    db_mock.__exit__.return_value = False
    mock_rabbit.publish_event = AsyncMock()
    msg_mock = MagicMock()
    msg_mock.status = 'sent'
    msg_mock.failure_reason = None
    
    trigger_mock = MagicMock()
    trigger_mock.status = 'processing'
    trigger_mock.total_sent = 10
    trigger_mock.total_failed = 0
    trigger_mock.total_delivered = 0
    trigger_mock.total_read = 0
    trigger_mock.total_interactions = 0
    trigger_mock.total_blocked = 0
    trigger_mock.total_cost = 0.0
    trigger_mock.total_contacts = 10
    trigger_mock.failure_reason = None
    trigger_mock.started_at = None
    trigger_mock.processed_data = {"simulated_error_reasons": ["(#132015) O template está temporariamente indisponível para uso porque foi pausado devido à baixa qualidade."]}
    
    def side_effect(model):
        if model == models.MessageStatus:
            mock_query = MagicMock()
            mock_query.filter_by.return_value.first.return_value = msg_mock
            return mock_query
        elif model == models.ScheduledTrigger:
            mock_query = MagicMock()
            mock_query.get.return_value = trigger_mock
            mock_query.filter_by.return_value.first.return_value = trigger_mock
            return mock_query
        return MagicMock()
        
    db_mock.query.side_effect = side_effect
    
    # Mock SessionLocal
    with patch("services.bulk_simulation.SessionLocal", return_value=db_mock), \
         patch("services.bulk_simulation.text") as mock_text:
        
        # Call simulate_lifecycle
        await simulate_lifecycle(message_id="sim_wamid_123", trigger_id=1, client_id=1)
        
        # Verify trigger is aborted
        assert trigger_mock.status == 'aborted'
        assert "132015" in trigger_mock.failure_reason
        assert db_mock.commit.called


@pytest.mark.asyncio
@patch("services.bulk.rabbitmq")
@patch("services.bulk.asyncio.sleep")
@patch("services.bulk.send_smart_message")
@patch("services.bulk.update_trigger_stats")
async def test_process_bulk_meta_server_instability(mock_update_stats, mock_send, mock_sleep, mock_rabbit):
    from services.bulk import process_bulk_send
    
    # 1. Mock do banco de dados e trigger
    db_mock = MagicMock()
    trigger_mock = MagicMock()
    trigger_mock.id = 1
    trigger_mock.client_id = 1
    trigger_mock.is_bulk = True
    trigger_mock.total_sent = 0
    trigger_mock.total_failed = 0
    trigger_mock.status = "processing"
    trigger_mock.processed_data = {}
    trigger_mock.processed_contacts = []
    
    def query_side_effect(model):
        mock_q = MagicMock()
        if model is models.ScheduledTrigger:
            mock_q.get.return_value = trigger_mock
            mock_q.filter_by.return_value.first.return_value = trigger_mock
        elif model is models.BlockedContact:
            mock_q.filter_by.return_value.all.return_value = []
        elif model is models.ContactWindow:
            mock_q.filter.return_value.all.return_value = []
        elif model is models.MessageStatus:
            mock_q.filter.return_value.count.return_value = 0
        return mock_q
        
    db_mock.query.side_effect = query_side_effect
    
    # Mock para get_sent_phones_set que retorna set vazio
    async_get_sent = AsyncMock(return_value=set())
    
    mock_rabbit.publish = AsyncMock()
    mock_rabbit.publish_event = AsyncMock()
    mock_send.return_value = {
        "error": "(#131000) Algo deu errado (Erro do Servidor da Meta)"
    }
    
    contacts = [{"phone": "5511999990001", "name": "Contato 1"}]
    
    with patch("services.bulk.SessionLocal", return_value=db_mock), \
         patch("services.bulk.resolve_template_body_with_sync", return_value=(None, {})), \
         patch("services.bulk.get_sent_phones_set", new=async_get_sent):
        
        # Executa process_bulk_send
        await process_bulk_send(
            trigger_id=1,
            template_name="welcome",
            contacts=contacts,
            delay=1,
            concurrency=1
        )
        
        # O send_smart_message deve ter sido chamado 1 vez no lote
        assert mock_send.call_count == 1
        # A função de atualizar estatísticas com falha deve ter sido executada
        mock_update_stats.assert_any_call(db_mock, 1, failed=1)


