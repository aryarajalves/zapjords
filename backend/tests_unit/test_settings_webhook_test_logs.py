from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from main import app
from routers.settings import fetch_memory_logs


def _override_admin():
    from core.deps import get_validated_client_id
    from core.permissions import require_admin

    admin = MagicMock(id=1, client_id=1, role="admin")
    app.dependency_overrides[require_admin] = lambda: admin
    app.dependency_overrides[get_validated_client_id] = lambda: 1


@patch("routers.settings._log_test_chat_webhook")
@patch("routers.settings.httpx.AsyncClient")
def test_chat_messages_webhook_logs_success_and_error(mock_client_cls, mock_log):
    _override_admin()
    client = TestClient(app)
    try:
        # 1) Sucesso 200
        mock_http = AsyncMock()
        mock_http.post.return_value = SimpleNamespace(status_code=200, text="ok")
        mock_client_cls.return_value.__aenter__.return_value = mock_http

        res = client.post(
            "/api/settings/test-chat-messages-webhook",
            json={"url": "https://example.com/hook"},
            headers={"Authorization": "Bearer fake", "X-Client-ID": "1"},
        )
        assert res.status_code == 200
        assert res.json()["success"] is True
        mock_log.assert_called_once_with(
            client_id=1,
            url="https://example.com/hook",
            success=True,
            status_code=200,
            error_msg=None,
        )

        # 2) Falha de conexão
        mock_log.reset_mock()
        mock_http.post.side_effect = RuntimeError("timeout")
        res_err = client.post(
            "/api/settings/test-chat-messages-webhook",
            json={"url": "https://example.com/hook"},
            headers={"Authorization": "Bearer fake", "X-Client-ID": "1"},
        )
        assert res_err.status_code == 200
        assert res_err.json()["success"] is False
        mock_log.assert_called_once_with(
            client_id=1,
            url="https://example.com/hook",
            success=False,
            status_code=500,
            error_msg="timeout",
        )
    finally:
        app.dependency_overrides.clear()


@patch("routers.settings._log_test_memory_webhook")
@patch("routers.settings.httpx.AsyncClient")
def test_memory_webhook_logs_success_and_http_error(mock_client_cls, mock_log):
    _override_admin()
    client = TestClient(app)
    try:
        mock_http = AsyncMock()
        mock_http.post.return_value = SimpleNamespace(status_code=200, text="ok")
        mock_client_cls.return_value.__aenter__.return_value = mock_http

        res = client.post(
            "/api/settings/test-memory-webhook",
            json={"url": "https://example.com/memory"},
            headers={"Authorization": "Bearer fake", "X-Client-ID": "1"},
        )
        assert res.status_code == 200
        assert res.json()["success"] is True
        assert mock_log.call_args.kwargs["success"] is True
        assert mock_log.call_args.kwargs["status_code"] == 200

        mock_log.reset_mock()
        mock_http.post.return_value = SimpleNamespace(status_code=400, text="bad payload")
        res_err = client.post(
            "/api/settings/test-memory-webhook",
            json={"url": "https://example.com/memory"},
            headers={"Authorization": "Bearer fake", "X-Client-ID": "1"},
        )
        assert res_err.status_code == 200
        assert res_err.json()["success"] is False
        assert mock_log.call_args.kwargs["success"] is False
        assert mock_log.call_args.kwargs["status_code"] == 400
        assert "bad payload" in mock_log.call_args.kwargs["error_msg"]
    finally:
        app.dependency_overrides.clear()


def test_fetch_memory_logs_classifies_teste_kind():
    fake_item = SimpleNamespace(
        id=99,
        trigger=SimpleNamespace(funnel_id=None, is_bulk=False),
        phone_number="5511999990000",
        content="[TESTE] HTTP 200 — https://example.com/memory",
        memory_webhook_status="success",
        memory_webhook_error=None,
        timestamp=None,
        template_name="template_teste",
        message_type="TESTE",
    )
    db = MagicMock()
    query = db.query.return_value.join.return_value.filter.return_value
    query.count.return_value = 1
    query.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [fake_item]

    result = fetch_memory_logs(skip=0, limit=20, x_client_id=1, current_user=MagicMock(), db=db)
    assert result["total"] == 1
    assert result["items"][0]["kind"] == "teste"
