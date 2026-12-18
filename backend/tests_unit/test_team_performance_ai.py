from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

import models
from main import app
from services.team_performance_service import (
    compute_performance_data,
    conversation_has_ai_label,
)


def test_conversation_has_ai_label_case_insensitive_and_safe():
    assert conversation_has_ai_label(["VIP", "Agente IA"], "agente ia") is True
    assert conversation_has_ai_label(["  bot_ia  "], "bot_ia") is True
    assert conversation_has_ai_label(["outro"], "agente ia") is False
    assert conversation_has_ai_label(None, "agente ia") is False
    assert conversation_has_ai_label(["agente ia"], None) is False


def test_compute_performance_data_separates_ai_and_human_with_long_windows():
    base = datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)
    dt_start = base - timedelta(hours=1)
    dt_end = base + timedelta(hours=24)

    # Conversa 1: possui etiqueta de IA ("IA_ATIVA") -> mesmo com user_id=7, tudo conta como IA!
    # Conversa 2: sem etiqueta de IA -> apenas user_id != None conta como humano (user_id=None é ignorado).
    convo_rows = [
        (1, "Alice IA", "5511999990001", "open", ["IA_ATIVA", "lead"]),
        (2, "Bob Humano", "5511999990002", "open", ["suporte"]),
    ]

    messages = [
        # Conversa 1 (IA): contato manda 12:00, IA (user_id=7) responde 12:00:10 (10s),
        # manda msg seguida 12:00:20 (não conta novo delta), contato manda 12:01:00, IA (agent, user_id=None) responde 12:01:30 (30s)
        SimpleNamespace(id=1, conversation_id=1, sender_type="contact", user_id=None, timestamp=base),
        SimpleNamespace(id=2, conversation_id=1, sender_type="user", user_id=7, timestamp=base + timedelta(seconds=10)),
        SimpleNamespace(id=3, conversation_id=1, sender_type="agent", user_id=None, timestamp=base + timedelta(seconds=20)),
        SimpleNamespace(id=4, conversation_id=1, sender_type="contact", user_id=None, timestamp=base + timedelta(seconds=60)),
        SimpleNamespace(id=5, conversation_id=1, sender_type="agent", user_id=None, timestamp=base + timedelta(seconds=90)),
        # Conversa 2 (Humano): contato manda 12:00, template sem user_id (ignorado), vendedor 7 responde 12h depois (43200s - NÃO ignorado!)
        SimpleNamespace(id=6, conversation_id=2, sender_type="contact", user_id=None, timestamp=base),
        SimpleNamespace(id=7, conversation_id=2, sender_type="user", user_id=None, timestamp=base + timedelta(minutes=5)),
        SimpleNamespace(id=8, conversation_id=2, sender_type="user", user_id=7, timestamp=base + timedelta(hours=12)),
    ]

    user_mock = SimpleNamespace(id=7, full_name="Carlos Vendedor", email="carlos@example.com", role="vendedor")

    db = MagicMock()

    def query_side_effect(*args):
        q = MagicMock()
        first = args[0]
        if first is models.ChatConversation.id:
            q.join.return_value.filter.return_value.distinct.return_value.all.return_value = convo_rows
        elif first is models.ChatMessage.id:
            q.filter.return_value.order_by.return_value.all.return_value = messages
        elif first is models.User:
            q.filter.return_value.all.return_value = [user_mock]
        return q

    db.query.side_effect = query_side_effect

    all_res = compute_performance_data(db, client_id=1, dt_start=dt_start, dt_end=dt_end, ai_label="IA_ATIVA", actor_type="all")
    assert all_res["unique_contacts"] == 2
    assert all_res["total_messages"] == 4  # 3 da IA + 1 do humano (template user_id=None ignorado)

    # IA: deltas = [10, 30] -> avg=20.0, first=10.0, max=30.0
    assert all_res["ai_time_metrics"]["avg_response_seconds"] == 20.0
    assert all_res["ai_time_metrics"]["first_response_seconds"] == 10.0
    assert all_res["ai_time_metrics"]["max_response_seconds"] == 30.0

    # Humano: delta = [43200] (12h, sem ignorar janela longa!)
    assert all_res["human_time_metrics"]["avg_response_seconds"] == 43200.0
    assert all_res["human_time_metrics"]["first_response_seconds"] == 43200.0
    assert all_res["human_time_metrics"]["max_response_seconds"] == 43200.0

    # Filtro exclusivo IA
    ai_only = compute_performance_data(db, client_id=1, dt_start=dt_start, dt_end=dt_end, ai_label="IA_ATIVA", actor_type="ai")
    assert ai_only["unique_contacts"] == 1
    assert ai_only["total_messages"] == 3
    assert len(ai_only["sellers_breakdown"]) == 1
    assert ai_only["sellers_breakdown"][0]["is_ai"] is True

    # Filtro exclusivo Humano
    human_only = compute_performance_data(db, client_id=1, dt_start=dt_start, dt_end=dt_end, ai_label="IA_ATIVA", actor_type="human")
    assert human_only["unique_contacts"] == 1
    assert human_only["total_messages"] == 1
    assert len(human_only["sellers_breakdown"]) == 1
    assert human_only["sellers_breakdown"][0]["name"] == "Carlos Vendedor"


@patch("routers.team_performance.set_ai_label", return_value="atendimento_ia")
@patch("routers.team_performance.get_ai_label", return_value="atendimento_ia")
@patch("routers.team_performance.list_conversation_labels", return_value=["atendimento_ia", "suporte"])
def test_ai_config_endpoints(mock_list, mock_get, mock_set):
    from core.deps import get_db, get_validated_client_id
    from core.permissions import require_admin

    admin = MagicMock(id=1, client_id=1, role="admin")
    app.dependency_overrides[require_admin] = lambda: admin
    app.dependency_overrides[get_validated_client_id] = lambda: 1
    app.dependency_overrides[get_db] = lambda: MagicMock()
    client = TestClient(app)
    try:
        r_get = client.get("/api/team-performance/ai-config", headers={"Authorization": "Bearer fake", "X-Client-ID": "1"})
        assert r_get.status_code == 200
        assert r_get.json()["ai_label"] == "atendimento_ia"
        assert "atendimento_ia" in r_get.json()["available_labels"]

        r_put = client.put(
            "/api/team-performance/ai-config",
            json={"ai_label": "atendimento_ia"},
            headers={"Authorization": "Bearer fake", "X-Client-ID": "1"},
        )
        assert r_put.status_code == 200
        assert r_put.json()["ai_label"] == "atendimento_ia"
        mock_set.assert_called_once()
    finally:
        app.dependency_overrides.clear()
