import asyncio
import uuid
from datetime import datetime, timezone, timedelta

import pytest
from fastapi.testclient import TestClient

import models
from main import app
from core.deps import (
    get_db,
    get_current_user,
    get_validated_client_id,
)
from core.permissions import require_feature, require_user
from routers.chat import get_client_id as chat_get_client_id
from routers.chat import list_conversations, list_messages
from routers.chat.conversation_modules.list_routes import get_or_create_conversation
from routers.chat.notes_labels_modules.human_handover_routes import list_human_conversations
from routers.chat_labels import list_chat_labels, list_chat_labels_details
from routers.checkout_presell import list_checkout_leads
from routers.financial import get_financial_summary, get_financial_sales
from routers.leads.query_routes import get_lead_custom_variables, get_lead_ddi_ddd_filters
from routers.webhooks.dispatches.detail_routes import get_dispatch_contacts


def _make_client_and_user(db_session):
    client = db_session.query(models.Client).first()
    if not client:
        client = models.Client(name=f"Cliente Fase 1 {uuid.uuid4().hex[:6]}")
        db_session.add(client)
        db_session.commit()
        db_session.refresh(client)

    user = db_session.query(models.User).first()
    if not user:
        user = models.User(
            email=f"fase1_{uuid.uuid4().hex[:6]}@example.com",
            hashed_password="x",
            full_name="Tester Fase 1",
            role="admin",
            is_active=True,
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
    return client, user


def test_models_composite_indexes_registered():
    """Valida existência dos novos índices compostos e ausência de __table_args__ duplicado."""
    expected_indexes = {
        models.ChatConversation: {
            "idx_chat_convo_client_status_time",
            "ix_chat_convo_client_pinned_time",
            "ix_chat_convo_client_phone",
        },
        models.MessageStatus: {
            "ix_message_status_trigger_status",
            "ix_message_status_trigger_phone",
            "ix_message_status_trigger_time_id",
        },
        models.HotLead: {"ix_hot_leads_client_created"},
        models.SalesDeal: {
            "ix_sales_deals_client_pipeline_stage_created",
            "ix_sales_deals_client_status_created",
            "ix_sales_deals_client_phone",
        },
        models.EmailDispatch: {"ix_email_dispatches_client_created"},
        models.EmailInbound: {"ix_email_inbounds_client_created"},
        models.EmailFunnelExecution: {
            "ix_email_funnel_exec_status_sched",
            "ix_email_funnel_exec_client_funnel_status",
            "ix_email_funnel_exec_client_created",
        },
        models.InstagramLog: {"ix_instagram_logs_client_created"},
        models.AppConfig: {"ix_app_config_client_key"},
        models.BlockedContact: {
            "ix_blocked_contacts_client_created",
            "ix_blocked_contacts_client_phone",
        },
        models.ContactWindow: {
            "ix_contact_windows_client_phone",
            "ix_contact_windows_client_last_interaction",
        },
        models.RestingContact: {
            "ix_resting_contacts_client_phone_expires",
            "ix_resting_contacts_client_created",
        },
    }

    for model_cls, required_names in expected_indexes.items():
        actual_names = {idx.name for idx in model_cls.__table__.indexes}
        missing = required_names - actual_names
        assert not missing, f"{model_cls.__name__} sem índices: {missing}"


@pytest.mark.parametrize(
    "path",
    [
        "/api/chat/conversations?page=1&limit=101",
        "/api/chat/conversations/1/messages?limit=101",
        "/api/chat/conversations/1/messages?limit=0",
        "/api/chat/human-conversations?page=1&limit=101",
        "/api/uploads/list?page=1&limit=101",
        "/api/leads?skip=0&limit=101",
        "/api/triggers?skip=0&limit=101",
        "/api/triggers/1/messages?skip=0&limit=101",
        "/api/checkout-presell/leads?skip=0&limit=101",
        "/api/chat/capture-page/leads?page=1&limit=101",
        "/api/funnels?skip=0&limit=101",
        "/api/settings/contacts?skip=0&limit=101",
        "/api/settings/memory-logs?skip=0&limit=101",
        "/api/settings/chat-logs?skip=0&limit=101",
        "/api/webhook-integrations?skip=0&limit=101",
        "/api/webhook-integrations/00000000-0000-0000-0000-000000000001/history?skip=0&limit=101",
        "/api/webhook-integrations/00000000-0000-0000-0000-000000000001/dispatches?skip=0&limit=101",
        "/api/webhook-integrations/dispatches/1/contacts?page=1&limit=101",
    ],
)
def test_max_limit_validation_returns_422(db_session, path):
    """Todas as rotas paginadas blindadas devem rejeitar limit > 100 (ou 0) com HTTP 422."""
    client, user = _make_client_and_user(db_session)
    saved_overrides = dict(app.dependency_overrides)
    try:
        app.dependency_overrides[get_db] = lambda: db_session
        app.dependency_overrides[get_current_user] = lambda: user
        app.dependency_overrides[require_user] = lambda: user
        app.dependency_overrides[get_validated_client_id] = lambda: client.id
        app.dependency_overrides[chat_get_client_id] = lambda: client.id
        app.dependency_overrides[require_feature("leads")] = lambda: user
        app.dependency_overrides[require_feature("funnels")] = lambda: user

        test_client = TestClient(app)
        res = test_client.get(path)
        assert res.status_code == 422, f"{path} retornou {res.status_code}: {res.text}"
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved_overrides)


def test_chat_conversations_sql_fast_path_and_get_or_create(db_session):
    client, user = _make_client_and_user(db_session)
    now = datetime.now(timezone.utc)
    for i in range(15):
        db_session.add(
            models.ChatConversation(
                client_id=client.id,
                phone=f"55119777700{i:02d}",
                contact_name=f"Fast Path {i:02d}",
                status="open",
                last_message_at=now - timedelta(minutes=i),
            )
        )
    db_session.commit()

    p1 = asyncio.run(
        list_conversations(page=1, limit=5, client_id=client.id, current_user=user, db=db_session)
    )
    p2 = asyncio.run(
        list_conversations(page=2, limit=5, client_id=client.id, current_user=user, db=db_session)
    )
    assert p1["total_count"] == 15
    assert len(p1["conversations"]) == 5
    assert len(p2["conversations"]) == 5
    ids_p1 = {c["id"] for c in p1["conversations"]}
    ids_p2 = {c["id"] for c in p2["conversations"]}
    assert ids_p1.isdisjoint(ids_p2)

    found = asyncio.run(
        get_or_create_conversation(
            payload={"phone": "5511977770003"},
            client_id=client.id,
            current_user=user,
            db=db_session,
        )
    )
    assert found["phone"] == "5511977770003"


def test_human_conversations_search_and_pagination(db_session):
    client, user = _make_client_and_user(db_session)
    db_session.add(
        models.AppConfig(client_id=client.id, key="WA_HUMAN_LABEL", value="humano")
    )
    db_session.add_all(
        [
            models.ChatConversation(
                client_id=client.id,
                phone="5511911112222",
                contact_name="Maria Silva",
                status="open",
                labels=["humano"],
                human_handover_at=datetime.now(timezone.utc),
            ),
            models.ChatConversation(
                client_id=client.id,
                phone="5511933334444",
                contact_name="João Souza",
                status="open",
                labels=["humano"],
                human_handover_at=datetime.now(timezone.utc) - timedelta(minutes=5),
            ),
            models.ChatConversation(
                client_id=client.id,
                phone="5511955556666",
                contact_name="Carlos Robô",
                status="open",
                labels=["robo"],
            ),
        ]
    )
    db_session.commit()

    res_all = asyncio.run(
        list_human_conversations(
            page=1, limit=1, search=None, client_id=client.id, current_user=user, db=db_session
        )
    )
    assert res_all["total"] == 2
    assert len(res_all["data"]) == 1

    res_search = asyncio.run(
        list_human_conversations(
            page=1, limit=20, search="Maria", client_id=client.id, current_user=user, db=db_session
        )
    )
    assert res_search["total"] == 1
    assert res_search["data"][0]["contact_name"] == "Maria Silva"


def test_chat_labels_aggregation_and_legacy(db_session):
    client, user = _make_client_and_user(db_session)
    db_session.add(models.ChatLabel(client_id=client.id, name="VIP", color="#10B981"))
    db_session.add_all(
        [
            models.ChatConversation(
                client_id=client.id, phone="5511900010001", labels=["VIP", "Legada"]
            ),
            models.ChatConversation(
                client_id=client.id, phone="5511900010002", labels=["vip"]
            ),
        ]
    )
    db_session.commit()

    names = asyncio.run(list_chat_labels(client_id=client.id, db=db_session))
    assert "VIP" in names and "Legada" in names

    details = asyncio.run(
        list_chat_labels_details(client_id=client.id, db=db_session, current_user=user)
    )
    by_name = {d["name"].lower(): d for d in details}
    assert by_name["vip"]["usage_count"] == 2
    # Cadastro único: etiqueta usada na conversa entra sozinha no cadastro (deixa de ser legada)
    assert by_name["legada"]["is_legacy"] is False
    assert by_name["legada"]["usage_count"] == 1


def test_leads_filters_and_custom_variables(db_session):
    client, user = _make_client_and_user(db_session)
    db_session.add_all(
        [
            models.WebhookLead(
                client_id=client.id,
                phone="5511999990001",
                variables={"cidade": "SP", "plano": "pro"},
            ),
            models.WebhookLead(
                client_id=client.id,
                phone="5521999990002",
                variables={"cidade": "RJ"},
            ),
        ]
    )
    db_session.commit()

    vars_list = get_lead_custom_variables(client_id=client.id, db=db_session, current_user=user)
    assert vars_list == ["cidade", "plano"]

    ddi_ddd = get_lead_ddi_ddd_filters(client_id=client.id, db=db_session, current_user=user)
    assert "55" in ddi_ddd["ddis"]
    assert "11" in ddi_ddd["ddds"]
    assert "21" in ddi_ddd["ddds"]


def test_checkout_leads_and_dispatch_contacts_pagination(db_session):
    client, user = _make_client_and_user(db_session)
    db_session.add(
        models.ChatConversation(client_id=client.id, phone="5511988881111", contact_name="Lead Chat")
    )
    cfg = models.CheckoutConfig(
        client_id=client.id,
        slug=f"presell-{uuid.uuid4().hex[:6]}",
        title="Presell Teste",
    )
    db_session.add(cfg)
    db_session.commit()
    db_session.refresh(cfg)

    db_session.add(
        models.CheckoutLead(
            client_id=client.id,
            config_id=cfg.id,
            name="Comprador",
            email="comprador@example.com",
            phone="5511988881111",
        )
    )
    trigger = models.ScheduledTrigger(
        client_id=client.id,
        template_name="tpl_teste",
        status="completed",
        is_bulk=True,
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    db_session.add(
        models.WebhookLead(client_id=client.id, phone="5511988881111", tags="vip,pago")
    )
    for i in range(5):
        db_session.add(
            models.MessageStatus(
                trigger_id=trigger.id,
                message_id=f"wamid.test_{uuid.uuid4().hex[:8]}",
                phone_number="5511988881111" if i == 0 else f"551198888000{i}",
                status="delivered",
            )
        )
    db_session.commit()

    checkout_res = list_checkout_leads(
        search=None, skip=0, limit=10, x_client_id=client.id, db=db_session, current_user=user
    )
    assert checkout_res["total"] == 1
    assert checkout_res["items"][0]["has_chat"] is True

    dispatch_res = get_dispatch_contacts(
        trigger_id=trigger.id,
        status_filter=None,
        page=1,
        limit=2,
        x_client_id=client.id,
        db=db_session,
        current_user=user,
    )
    assert dispatch_res["total"] == 5
    assert len(dispatch_res["contacts"]) == 2
    assert dispatch_res["total_pages"] == 3


def test_financial_summary_and_sales_no_memory_all(db_session):
    client, user = _make_client_and_user(db_session)
    db_session.add(
        models.ScheduledTrigger(
            client_id=client.id,
            template_name="tpl_pago",
            status="completed",
            total_delivered=2,
            total_paid_templates=2,
            total_cost=0.70,
            cost_per_unit=0.35,
            created_at=datetime.now(timezone.utc),
        )
    )
    db_session.commit()

    summary = get_financial_summary(
        period="monthly",
        source="all",
        month=None,
        client_id=client.id,
        db=db_session,
        current_user=user,
    )
    assert summary["totals"]["total_triggers"] >= 1
    assert summary["totals"]["total_cost"] >= 0.70

    sales = get_financial_sales(
        period="monthly",
        start_date=None,
        end_date=None,
        platform="all",
        product="all",
        label="all",
        client_id=client.id,
        db=db_session,
        current_user=user,
    )
    assert "totals" in sales and "transactions" in sales
