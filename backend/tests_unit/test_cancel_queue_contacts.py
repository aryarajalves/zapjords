from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

import models
from main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_user():
    user = MagicMock()
    user.id = 42
    user.client_id = 1
    user.email = "admin@example.com"
    return user


def _make_msg(phone, status="sent", delivered=False, read=False):
    msg = MagicMock()
    msg.phone_number = phone
    msg.status = status
    msg.delivered_counted = delivered
    msg.read_counted = read
    msg.failure_reason = None
    return msg


def _make_db_session(trigger, queue_messages, child_followups=None):
    db = MagicMock()

    def query_side_effect(model):
        q = MagicMock()
        if model is models.ScheduledTrigger:
            q.filter_by.return_value.first.return_value = trigger
            q.filter.return_value.all.return_value = child_followups or []
        elif model is models.MessageStatus:
            q.filter.return_value.all.return_value = queue_messages
        return q

    db.query.side_effect = query_side_effect
    return db


@patch("routers.triggers.actions.rabbitmq")
def test_cancel_queue_contacts_single_and_propagates_exclusion(mock_rabbit, client, mock_user):
    from core.deps import get_current_user, get_db, get_validated_client_id

    mock_rabbit.publish_event = AsyncMock()
    trigger = MagicMock()
    trigger.id = 10
    trigger.client_id = 1
    trigger.status = "completed"
    trigger.exclusion_list = []

    child_fu = MagicMock()
    child_fu.exclusion_list = []

    msg = _make_msg("5511999990001")
    db = _make_db_session(trigger, [msg], [child_fu])

    app.dependency_overrides[get_current_user] = lambda: mock_user
    app.dependency_overrides[get_validated_client_id] = lambda: 1
    app.dependency_overrides[get_db] = lambda: db
    try:
        res = client.post(
            "/api/triggers/10/cancel-queue-contacts",
            json={"phones": ["5511999990001"]},
            headers={"Authorization": "Bearer fake", "X-Client-ID": "1"},
        )
    finally:
        app.dependency_overrides.clear()

    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["cancelled_count"] == 1
    assert data["cancelled_phones"] == ["5511999990001"]
    assert msg.status == "cancelled"
    assert msg.failure_reason == "CANCELADO_MANUALMENTE"
    assert "5511999990001" in trigger.exclusion_list
    assert "5511999990001" in child_fu.exclusion_list
    db.commit.assert_called_once()
    mock_rabbit.publish_event.assert_awaited_once()


@patch("routers.triggers.actions.rabbitmq")
def test_cancel_queue_contacts_bulk_deduplicates(mock_rabbit, client, mock_user):
    from core.deps import get_current_user, get_db, get_validated_client_id

    mock_rabbit.publish_event = AsyncMock()
    trigger = MagicMock()
    trigger.id = 11
    trigger.client_id = 1
    trigger.status = "completed"
    trigger.exclusion_list = ["5511999990001"]

    msgs = [_make_msg("5511999990001"), _make_msg("5511999990002")]
    db = _make_db_session(trigger, msgs)

    app.dependency_overrides[get_current_user] = lambda: mock_user
    app.dependency_overrides[get_validated_client_id] = lambda: 1
    app.dependency_overrides[get_db] = lambda: db
    try:
        res = client.post(
            "/api/triggers/11/cancel-queue-contacts",
            json={"phones": ["5511999990001", "5511999990001", "5511999990002"]},
            headers={"Authorization": "Bearer fake", "X-Client-ID": "1"},
        )
    finally:
        app.dependency_overrides.clear()

    assert res.status_code == 200
    data = res.json()
    assert data["cancelled_count"] == 2
    assert all(m.status == "cancelled" for m in msgs)
    assert trigger.exclusion_list.count("5511999990001") == 1
    assert "5511999990002" in trigger.exclusion_list


@patch("routers.triggers.actions.rabbitmq")
def test_cancel_queue_contacts_returns_404_when_none_in_queue(mock_rabbit, client, mock_user):
    from core.deps import get_current_user, get_db, get_validated_client_id

    trigger = MagicMock()
    trigger.id = 12
    trigger.client_id = 1
    db = _make_db_session(trigger, [])

    app.dependency_overrides[get_current_user] = lambda: mock_user
    app.dependency_overrides[get_validated_client_id] = lambda: 1
    app.dependency_overrides[get_db] = lambda: db
    try:
        res = client.post(
            "/api/triggers/12/cancel-queue-contacts",
            json={"phones": ["5511999999999"]},
            headers={"Authorization": "Bearer fake", "X-Client-ID": "1"},
        )
    finally:
        app.dependency_overrides.clear()

    assert res.status_code == 404
    assert "Nenhum contato encontrado" in res.json()["detail"]


@pytest.mark.asyncio
@patch("services.bulk_simulation.asyncio.sleep", new_callable=AsyncMock)
@patch("services.bulk_simulation.random.random", return_value=0.1)
async def test_simulate_lifecycle_ignores_cancelled_contact(mock_random, mock_sleep):
    from services.bulk_simulation import simulate_lifecycle

    db_mock = MagicMock()
    db_mock.__enter__.return_value = db_mock
    db_mock.__exit__.return_value = False

    msg_mock = MagicMock()
    msg_mock.status = "cancelled"
    db_mock.query.return_value.filter_by.return_value.first.return_value = msg_mock

    with patch("services.bulk_simulation.SessionLocal", return_value=db_mock):
        await simulate_lifecycle(message_id="sim_cancelled_1", trigger_id=1, client_id=1)

    assert msg_mock.status == "cancelled"
    db_mock.commit.assert_not_called()
    db_mock.execute.assert_not_called()


@pytest.mark.asyncio
@patch("services.bulk_simulation.rabbitmq")
async def test_notify_progress_uses_real_queue_and_cancelled_counts(mock_rabbit):
    from services.bulk_simulation import _LAST_NOTIFY_TIME, notify_progress

    mock_rabbit.publish_event = AsyncMock()
    _LAST_NOTIFY_TIME.pop(999, None)

    db_mock = MagicMock()
    db_mock.__enter__.return_value = db_mock
    db_mock.__exit__.return_value = False

    trig_mock = MagicMock()
    trig_mock.client_id = 1
    trig_mock.status = "processing"
    trig_mock.total_sent = 1242
    trig_mock.total_delivered = 1016
    trig_mock.total_failed = 147
    trig_mock.total_read = 756
    trig_mock.total_interactions = 0
    trig_mock.total_blocked = 868
    trig_mock.total_skipped = 0
    trig_mock.total_cost = 256.55
    trig_mock.total_paid_templates = 733
    trig_mock.total_contacts = 5000

    db_mock.query.return_value.get.return_value = trig_mock
    db_mock.query.return_value.filter.return_value.count.side_effect = [170, 56, 105]

    with patch("services.bulk_simulation.SessionLocal", return_value=db_mock):
        await notify_progress(999, force=True)

    mock_rabbit.publish_event.assert_awaited_once()
    event_name, payload = mock_rabbit.publish_event.call_args.args
    assert event_name == "bulk_progress"
    assert payload["queue_count"] == 56
    assert payload["cancelled_count"] == 170
    assert payload["retrying_count"] == 105
