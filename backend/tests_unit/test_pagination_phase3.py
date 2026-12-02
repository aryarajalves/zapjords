from datetime import datetime, timedelta
import uuid
import models
from models.ai_usage import AIUsageLog
from models.crm import SalesDealActivity
from core.security import create_access_token, get_password_hash


def _setup_super_admin_and_client(db_session, suffix="p3"):
    client_obj = models.Client(name=f"Cliente Fase 3 {suffix}")
    db_session.add(client_obj)
    db_session.flush()

    user = models.User(
        email=f"phase3_{suffix}@test.com",
        hashed_password=get_password_hash("123456"),
        is_active=True,
        role="super_admin",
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
# BLOCO 3.1 — Histórico de Webhooks
# ---------------------------------------------------------------------------
def test_bloco31_webhook_history_pagination_and_sql_filters(client, db_session):
    _, client_obj, headers = _setup_super_admin_and_client(db_session, "b31")

    integ = models.WebhookIntegration(
        id=uuid.uuid4(),
        client_id=client_obj.id,
        name="Integração Fase 3",
        platform="hotmart",
    )
    db_session.add(integ)
    db_session.flush()

    now = datetime.utcnow()
    db_session.add_all([
        models.WebhookHistory(
            integration_id=integ.id,
            event_type="purchase_approved",
            status="processed",
            payload={"name": "Lead A"},
            processed_data={"name": "Lead A", "is_stress_test": False},
            created_at=now + timedelta(minutes=1),
        ),
        models.WebhookHistory(
            integration_id=integ.id,
            event_type="cart_abandoned",
            status="skipped",
            error_message="Sem mapeamento configurado",
            payload={"name": "Lead B"},
            processed_data={"name": "Lead B", "is_stress_test": True},
            created_at=now + timedelta(minutes=2),
        ),
        models.WebhookHistory(
            integration_id=integ.id,
            event_type="purchase_approved",
            status="processed",
            payload={"name": "Lead C"},
            processed_data={"name": "Lead C", "is_stress_test": False},
            created_at=now + timedelta(minutes=3),
        ),
    ])
    db_session.commit()

    # Paginação + event_types distintos
    r_p1 = client.get(f"/api/webhook-integrations/{integ.id}/history?page=1&limit=2", headers=headers)
    assert r_p1.status_code == 200
    d_p1 = r_p1.json()
    assert len(d_p1["items"]) == 2
    assert d_p1["total"] == 3
    assert d_p1["total_pages"] == 2
    assert set(d_p1["event_types"]) == {"cart_abandoned", "purchase_approved"}

    # Filtro SQL por mapping=unmapped e stress_test=only
    r_unmap = client.get(
        f"/api/webhook-integrations/{integ.id}/history?mapping=unmapped&stress_test=only",
        headers=headers,
    )
    assert r_unmap.status_code == 200
    assert r_unmap.json()["total"] == 1
    assert r_unmap.json()["items"][0]["event_type"] == "cart_abandoned"

    # Max limit > 100 -> 422
    assert client.get(f"/api/webhook-integrations/{integ.id}/history?limit=101", headers=headers).status_code == 422


# ---------------------------------------------------------------------------
# BLOCO 3.2 — Gestão Administrativa (Users, Invitations, Clients)
# ---------------------------------------------------------------------------
def test_bloco32_admin_users_invitations_and_clients_pagination(client, db_session):
    _, _, headers = _setup_super_admin_and_client(db_session, "b32")

    for i in range(3):
        db_session.add(
            models.User(
                email=f"u_p3_{i}@test.com",
                full_name=f"Usuário Busca {i}",
                hashed_password=get_password_hash("123456"),
                is_active=True,
                role="admin" if i < 2 else "user",
            )
        )
        db_session.add(
            models.UserInvitation(
                token=f"tok-p3-{i}-{uuid.uuid4().hex[:6]}",
                role="admin" if i < 2 else "user",
                is_used=False,
            )
        )
        db_session.add(models.Client(name=f"Cliente Busca {i}"))
    db_session.commit()

    # /auth/users paginado + search + role
    r_u = client.get("/api/auth/users?page=1&limit=1&search=Busca&role=admin", headers=headers)
    assert r_u.status_code == 200
    d_u = r_u.json()
    assert len(d_u["items"]) == 1
    assert d_u["total"] == 2
    assert d_u["total_pages"] == 2
    assert client.get("/api/auth/users?limit=101", headers=headers).status_code == 422

    # /auth/invitations paginado + search
    r_i = client.get("/api/auth/invitations?page=1&limit=2&search=tok-p3", headers=headers)
    assert r_i.status_code == 200
    d_i = r_i.json()
    assert len(d_i["items"]) == 2
    assert d_i["total"] == 3
    assert client.get("/api/auth/invitations?limit=101", headers=headers).status_code == 422

    # /clients/ modo lista retrocompatível + modo paginado opt-in
    r_cl_list = client.get("/api/clients/", headers=headers)
    assert r_cl_list.status_code == 200
    assert isinstance(r_cl_list.json(), list)

    r_cl_page = client.get("/api/clients/?page=1&limit=2&search=Cliente Busca", headers=headers)
    assert r_cl_page.status_code == 200
    d_cl = r_cl_page.json()
    assert len(d_cl["items"]) == 2
    assert d_cl["total"] == 3
    assert d_cl["total_pages"] == 2
    assert client.get("/api/clients/?limit=101", headers=headers).status_code == 422


# ---------------------------------------------------------------------------
# BLOCO 3.3 — Exportações CSV em Streaming & IDOR em failures-csv
# ---------------------------------------------------------------------------
def test_bloco33_csv_streaming_and_failures_idor(client, db_session):
    _, client_obj, headers = _setup_super_admin_and_client(db_session, "b33a")
    _, other_client, other_headers = _setup_super_admin_and_client(db_session, "b33b")

    db_session.add_all([
        models.WebhookLead(client_id=client_obj.id, name="Lead SP", phone="5511999991111", tags="vip"),
        models.WebhookLead(client_id=client_obj.id, name="Lead RJ", phone="5521988882222", tags="vip"),
    ])

    trig = models.ScheduledTrigger(
        client_id=client_obj.id,
        contact_phone="5511999990000",
        scheduled_time=datetime.utcnow(),
        status="completed",
    )
    db_session.add(trig)
    db_session.flush()

    db_session.add(
        models.MessageStatus(
            trigger_id=trig.id,
            phone_number="5511999991111",
            status="failed",
            failure_reason="Numero invalido",
        )
    )
    db_session.commit()

    # /leads/export streaming com filter_ddd=11
    r_exp = client.get("/api/leads/export?filter_ddd=11", headers=headers)
    assert r_exp.status_code == 200
    assert "text/csv" in r_exp.headers["content-type"]
    assert "Lead SP" in r_exp.text
    assert "Lead RJ" not in r_exp.text

    # /triggers/{id}/failures-csv IDOR -> 404 para outro client_id
    r_idor = client.get(f"/api/triggers/{trig.id}/failures-csv", headers=other_headers)
    assert r_idor.status_code == 404

    # /triggers/{id}/failures-csv para dono -> 200 CSV
    r_csv = client.get(f"/api/triggers/{trig.id}/failures-csv", headers=headers)
    assert r_csv.status_code == 200
    assert "5511999991111" in r_csv.text
    assert "Numero invalido" in r_csv.text


# ---------------------------------------------------------------------------
# BLOCO 3.4 — ORDER BY ..., id & Índices nos Models
# ---------------------------------------------------------------------------
def test_bloco34_max_limit_and_secondary_model_indexes(client, db_session):
    _, client_obj, headers = _setup_super_admin_and_client(db_session, "b34")

    assert client.get("/api/ai/financial?limit=101", headers=headers).status_code == 422
    assert client.get("/api/email/funnels/1/executions?page_size=101", headers=headers).status_code == 422

    assert "ix_scheduled_triggers_client_parent_created" in {i.name for i in models.ScheduledTrigger.__table__.indexes}
    assert "ix_webhook_leads_client_updated_id" in {i.name for i in models.WebhookLead.__table__.indexes}
    assert "ix_webhook_events_webhook_created_id" in {i.name for i in models.WebhookEvent.__table__.indexes}
    assert "ix_sales_deals_client_stage_updated_id" in {i.name for i in models.SalesDeal.__table__.indexes}
    assert "ix_sales_deal_activities_client_deal_created_id" in {i.name for i in SalesDealActivity.__table__.indexes}
    assert "ix_contact_import_history_client_created_id" in {i.name for i in models.ContactImportHistory.__table__.indexes}
    assert "ix_uploaded_medias_client_created_id" in {i.name for i in models.UploadedMedia.__table__.indexes}
    assert "ix_ai_usage_logs_client_created_id" in {i.name for i in AIUsageLog.__table__.indexes}


# ---------------------------------------------------------------------------
# BLOCO 3.5 — Kanban "Carregar mais" por Coluna
# ---------------------------------------------------------------------------
def test_bloco35_crm_stage_deals_pagination(client, db_session):
    _, client_obj, headers = _setup_super_admin_and_client(db_session, "b35a")
    _, _, other_headers = _setup_super_admin_and_client(db_session, "b35b")

    pipeline = models.SalesPipeline(client_id=client_obj.id, name="Pipe Col")
    db_session.add(pipeline)
    db_session.flush()

    stage = models.SalesPipelineStage(
        pipeline_id=pipeline.id,
        client_id=client_obj.id,
        name="Coluna 1",
        order_index=0,
    )
    db_session.add(stage)
    db_session.flush()

    now = datetime.utcnow()
    for i in range(5):
        db_session.add(
            models.SalesDeal(
                client_id=client_obj.id,
                pipeline_id=pipeline.id,
                stage_id=stage.id,
                contact_name=f"Card {i}",
                contact_phone=f"55119111000{i}",
                title=f"Deal {i}",
                value=50.0,
                updated_at=now + timedelta(minutes=i),
            )
        )
    db_session.commit()

    r_p2 = client.get(f"/api/crm/stages/{stage.id}/deals?page=2&limit=2", headers=headers)
    assert r_p2.status_code == 200
    d_p2 = r_p2.json()
    assert len(d_p2["items"]) == 2
    assert d_p2["total"] == 5
    assert d_p2["total_pages"] == 3
    assert d_p2["has_more"] is True

    assert client.get(f"/api/crm/stages/{stage.id}/deals?limit=101", headers=headers).status_code == 422
    assert client.get(f"/api/crm/stages/{stage.id}/deals", headers=other_headers).status_code == 404
