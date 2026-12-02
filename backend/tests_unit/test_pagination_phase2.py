from datetime import datetime, timedelta
import models
from models.crm import SalesDealActivity
from core.security import create_access_token, get_password_hash


def _setup_user_and_client(db_session, suffix="p2"):
    client_obj = models.Client(name=f"Cliente Fase 2 {suffix}")
    db_session.add(client_obj)
    db_session.flush()

    user = models.User(
        email=f"phase2_{suffix}@test.com",
        hashed_password=get_password_hash("123456"),
        is_active=True,
        role="admin",
        client_id=client_obj.id,
    )
    db_session.add(user)
    db_session.flush()

    token = create_access_token(data={"sub": user.email, "role": user.role})
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Client-ID": str(client_obj.id),
    }
    return user, client_obj, headers


# ---------------------------------------------------------------------------
# BLOCO 1 — Blocked & Resting
# ---------------------------------------------------------------------------
def test_bloco1_blocked_and_resting_pagination_and_max_limit(client, db_session):
    _, client_obj, headers = _setup_user_and_client(db_session, "b1")
    now = datetime.utcnow()

    for i in range(5):
        db_session.add(
            models.BlockedContact(
                client_id=client_obj.id,
                phone=f"55119999000{i}",
                name=f"Bloqueado {i}",
                reason="spam" if i < 3 else "optout",
                created_at=now + timedelta(minutes=i),
            )
        )
        db_session.add(
            models.RestingContact(
                client_id=client_obj.id,
                phone=f"55118888000{i}",
                name=f"Descanso {i}",
                reason="cooldown" if i < 2 else "manual",
                created_at=now + timedelta(minutes=i),
                expires_at=now + timedelta(days=7),
            )
        )
    db_session.commit()

    # Blocked: paginação + filtro SQL + limit=101 -> 422
    r_b = client.get("/api/blocked/?page=1&limit=2&reason=spam", headers=headers)
    assert r_b.status_code == 200
    data_b = r_b.json()
    assert len(data_b["items"]) == 2
    assert data_b["total"] == 3
    assert data_b["total_pages"] == 2
    assert set(data_b["reasons"]) == {"spam", "optout"}

    assert client.get("/api/blocked/?limit=101", headers=headers).status_code == 422

    # Resting: paginação + filtro SQL + limit=101 -> 422
    r_r = client.get("/api/resting/?page=2&limit=2&search=Descanso", headers=headers)
    assert r_r.status_code == 200
    data_r = r_r.json()
    assert len(data_r["items"]) == 2
    assert data_r["total"] == 5
    assert data_r["total_pages"] == 3

    assert client.get("/api/resting/?limit=101", headers=headers).status_code == 422


# ---------------------------------------------------------------------------
# BLOCO 2 — Hot Leads
# ---------------------------------------------------------------------------
def test_bloco2_hot_leads_pagination_and_filters(client, db_session):
    _, client_obj, headers = _setup_user_and_client(db_session, "b2")
    now = datetime.utcnow()

    for i in range(4):
        db_session.add(
            models.HotLead(
                client_id=client_obj.id,
                contact_phone=f"55119777000{i}",
                contact_name=f"Lead Quente {i}",
                alert_name="Alerta Teste",
                priority="ALTA" if i % 2 == 0 else "MEDIA",
                created_at=now + timedelta(minutes=i),
            )
        )
    db_session.commit()

    resp = client.get("/api/hot-leads?page=1&limit=1&priority=ALTA&search=Lead", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) == 1
    assert data["total"] == 2
    assert data["total_pages"] == 2

    assert client.get("/api/hot-leads?limit=101", headers=headers).status_code == 422


# ---------------------------------------------------------------------------
# BLOCO 3 — Chat Media & Docs
# ---------------------------------------------------------------------------
def test_bloco3_chat_media_and_docs_tab_pagination(client, db_session):
    _, client_obj, headers = _setup_user_and_client(db_session, "b3")
    conv = models.ChatConversation(
        client_id=client_obj.id,
        phone="5511966600001",
        contact_name="Contato Mídia",
    )
    db_session.add(conv)
    db_session.flush()

    now = datetime.utcnow()
    for i in range(3):
        db_session.add(
            models.ChatMessage(
                conversation_id=conv.id,
                sender_type="client",
                message_type="image",
                content=f"Foto {i}",
                media_url=f"https://cdn.test.com/img_{i}.jpg",
                timestamp=now + timedelta(minutes=i),
            )
        )
    db_session.add(
        models.ChatMessage(
            conversation_id=conv.id,
            sender_type="agent",
            message_type="text",
            content="Veja https://exemplo.com/oferta",
            timestamp=now + timedelta(minutes=10),
        )
    )
    db_session.commit()

    resp = client.get(
        f"/api/chat/conversations/{conv.id}/media-and-docs?tab=media&page=2&limit=2",
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["media"]) == 1
    assert data["total_media"] == 3
    assert data["total_links"] == 1
    assert data["total_pages"] == 2
    assert data["docs"] == []
    assert data["links"] == []
    assert data["page"] == 2
    assert data["limit"] == 2

    assert (
        client.get(
            f"/api/chat/conversations/{conv.id}/media-and-docs?limit=101",
            headers=headers,
        ).status_code
        == 422
    )


# ---------------------------------------------------------------------------
# BLOCO 4 — Trigger Failures & Children
# ---------------------------------------------------------------------------
def test_bloco4_trigger_failures_idor_and_children_pagination(client, db_session):
    _, client_obj, headers = _setup_user_and_client(db_session, "b4a")
    _, other_client, other_headers = _setup_user_and_client(db_session, "b4b")

    parent = models.ScheduledTrigger(
        client_id=client_obj.id,
        contact_phone="5511955500000",
        scheduled_time=datetime.utcnow(),
        status="queued",
        total_contacts=3,
    )
    db_session.add(parent)
    db_session.flush()

    for i in range(3):
        db_session.add(
            models.MessageStatus(
                trigger_id=parent.id,
                phone_number=f"551195550001{i}",
                contact_name=f"Falha {i}",
                status="failed",
                failure_reason="Erro simulado",
            )
        )
        db_session.add(
            models.ScheduledTrigger(
                client_id=client_obj.id,
                parent_id=parent.id,
                contact_phone=f"551195550002{i}",
                scheduled_time=datetime.utcnow(),
                status="completed" if i < 2 else "failed",
            )
        )
    db_session.commit()

    # IDOR check em /failures
    r_idor = client.get(f"/api/triggers/{parent.id}/failures", headers=other_headers)
    assert r_idor.status_code == 404

    # Paginação em /failures + limit=101 -> 422
    r_fail = client.get(f"/api/triggers/{parent.id}/failures?page=1&limit=2", headers=headers)
    assert r_fail.status_code == 200
    d_fail = r_fail.json()
    assert len(d_fail["items"]) == 2
    assert d_fail["total"] == 3
    assert d_fail["total_pages"] == 2
    assert client.get(f"/api/triggers/{parent.id}/failures?limit=101", headers=headers).status_code == 422

    # Paginação e counts em /children + limit=101 -> 422
    r_child = client.get(
        f"/api/triggers/{parent.id}/children?page=1&limit=2&status=completed",
        headers=headers,
    )
    assert r_child.status_code == 200
    d_child = r_child.json()
    assert len(d_child["items"]) == 2
    assert d_child["total"] == 2
    assert d_child["counts"]["all"] == 3
    assert set(d_child["counts"].keys()) == {"all", "followup", "interaction", "block"}
    assert client.get(f"/api/triggers/{parent.id}/children?limit=101", headers=headers).status_code == 422


# ---------------------------------------------------------------------------
# BLOCO 5 — Recurring Contacts
# ---------------------------------------------------------------------------
def test_bloco5_recurring_contacts_pagination(client, db_session):
    _, client_obj, headers = _setup_user_and_client(db_session, "b5")

    rt = models.RecurringTrigger(
        client_id=client_obj.id,
        tag="vip",
        frequency="daily",
        scheduled_time="09:00",
        is_active=True,
    )
    db_session.add(rt)
    db_session.flush()

    for i in range(4):
        db_session.add(
            models.WebhookLead(
                client_id=client_obj.id,
                phone=f"55119444000{i}",
                name=f"Contato Rec {i}",
                tags="vip",
            )
        )
    db_session.commit()

    resp = client.get(
        f"/api/schedules/recurring/{rt.id}/contacts?page=1&limit=2&search=Contato",
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["contacts"]) == 2
    assert data["total"] == 4
    assert data["total_pages"] == 2
    assert data["active_count"] == 4

    assert (
        client.get(
            f"/api/schedules/recurring/{rt.id}/contacts?limit=101",
            headers=headers,
        ).status_code
        == 422
    )


# ---------------------------------------------------------------------------
# BLOCO 6 — CRM / Kanban (Board, History, Contacts-Query)
# ---------------------------------------------------------------------------
def test_bloco6_crm_board_history_and_contacts_query(client, db_session):
    _, client_obj, headers = _setup_user_and_client(db_session, "b6")

    pipeline = models.SalesPipeline(client_id=client_obj.id, name="Funil Vendas")
    db_session.add(pipeline)
    db_session.flush()

    stage = models.SalesPipelineStage(
        pipeline_id=pipeline.id,
        client_id=client_obj.id,
        name="Qualificação",
        order_index=0,
    )
    db_session.add(stage)
    db_session.flush()

    deals = []
    for i in range(4):
        d = models.SalesDeal(
            client_id=client_obj.id,
            pipeline_id=pipeline.id,
            stage_id=stage.id,
            contact_name=f"Lead CRM {i}",
            contact_phone=f"55119333000{i}",
            title=f"Oportunidade {i}",
            value=100.0,
        )
        db_session.add(d)
        deals.append(d)
    db_session.flush()

    for i in range(3):
        db_session.add(
            SalesDealActivity(
                deal_id=deals[0].id,
                client_id=client_obj.id,
                activity_type="note",
                title=f"Atividade {i}",
            )
        )
    db_session.commit()

    # Board com stage_limit=2 mantém KPIs exatos (4 deals, valor 400.0)
    r_board = client.get(f"/api/crm/pipelines/{pipeline.id}/board?stage_limit=2", headers=headers)
    assert r_board.status_code == 200
    d_board = r_board.json()
    assert d_board["total_deals"] == 4
    assert d_board["total_value"] == 400.0
    assert len(d_board["stages"][0]["deals"]) == 2
    assert d_board["stages"][0]["total_deals"] == 4
    assert d_board["stages"][0]["has_more"] is True

    assert client.get(f"/api/crm/pipelines/{pipeline.id}/board?stage_limit=101", headers=headers).status_code == 422

    # History paginado
    r_hist = client.get(f"/api/crm/deals/{deals[0].id}/history?page=1&limit=2", headers=headers)
    assert r_hist.status_code == 200
    d_hist = r_hist.json()
    act_items = [item for item in d_hist["timeline"] if str(item["id"]).startswith("act_")]
    assert len(act_items) == 2
    assert d_hist["total"] == 3
    assert d_hist["has_more"] is True
    assert client.get(f"/api/crm/deals/{deals[0].id}/history?limit=101", headers=headers).status_code == 422

    # Contacts-query paginado (POST)
    r_cq = client.post(
        "/api/crm/deals/contacts-query",
        json={"pipeline_ids": [pipeline.id], "page": 1, "limit": 2},
        headers=headers,
    )
    assert r_cq.status_code == 200
    d_cq = r_cq.json()
    assert len(d_cq["items"]) == 2
    assert d_cq["total"] == 4
    assert d_cq["has_more"] is True
    assert (
        client.post(
            "/api/crm/deals/contacts-query",
            json={"pipeline_ids": [pipeline.id], "page": 1, "limit": 101},
            headers=headers,
        ).status_code
        == 422
    )


# ---------------------------------------------------------------------------
# BLOCO 7 — Email History & Inbounds
# ---------------------------------------------------------------------------
def test_bloco7_email_history_and_inbounds_pagination(client, db_session):
    _, client_obj, headers = _setup_user_and_client(db_session, "b7")
    now = datetime(2026, 11, 20, 15, 0, 0)

    for i in range(3):
        db_session.add(
            models.EmailDispatch(
                client_id=client_obj.id,
                title=f"Campanha Email {i}",
                subject=f"Assunto {i}",
                tag_name="vip" if i < 2 else "geral",
                status="completed" if i < 2 else "failed",
                total_contacts=10,
                total_sent=10 if i < 2 else 0,
                created_at=now + timedelta(hours=i),
            )
        )
        db_session.add(
            models.EmailInbound(
                client_id=client_obj.id,
                from_email=f"lead{i}@teste.com",
                from_name=f"Remetente {i}",
                subject=f"Re: Oferta {i}",
                is_read=(i == 2),
                created_at=now + timedelta(hours=i),
            )
        )
    db_session.commit()

    # Email history com filtros + paginação
    r_eh = client.get(
        "/api/email/history?page=1&limit=1&status=completed&search=Campanha&date_from=2026-11-20&date_to=2026-11-20",
        headers=headers,
    )
    assert r_eh.status_code == 200
    d_eh = r_eh.json()
    assert len(d_eh["items"]) == 1
    assert d_eh["total"] == 2
    assert d_eh["total_unfiltered"] == 3
    assert d_eh["total_pages"] == 2
    assert client.get("/api/email/history?limit=101", headers=headers).status_code == 422

    # Email inbounds com search + paginação
    r_ei = client.get("/api/email/inbounds?page=1&limit=2&search=Remetente", headers=headers)
    assert r_ei.status_code == 200
    d_ei = r_ei.json()
    assert len(d_ei["items"]) == 2
    assert d_ei["total"] == 3
    assert d_ei["total_pages"] == 2
    assert d_ei["total_unread"] == 2
    assert client.get("/api/email/inbounds?limit=101", headers=headers).status_code == 422
