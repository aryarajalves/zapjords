import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

import models
from routers.chat.conversation_modules.list_routes import (
    get_conversation_by_id,
    list_conversations,
)
from routers.chat.conversation_modules.toggle_routes import (
    UpdateContactEmailPayload,
    update_conversation_contact_email,
)


@pytest.mark.asyncio
async def test_list_conversations_enriches_email_by_phone_suffix(db_session: Session):
    db = db_session
    client = models.Client(name="Cliente Email List")
    db.add(client)
    db.commit()
    db.refresh(client)

    convo = models.ChatConversation(
        client_id=client.id,
        phone="5521997933910",
        contact_name="Vanessa",
        status="open",
    )
    lead = models.WebhookLead(
        client_id=client.id,
        name="Vanessa Barbosa",
        phone="21997933910",
        email="vanessa@bussola.com",
    )
    db.add_all([convo, lead])
    db.commit()

    user = models.User(email="list_email@test.com", hashed_password="hash", role="admin")
    db.add(user)
    db.commit()

    res = await list_conversations(
        client_id=client.id,
        current_user=user,
        db=db,
    )

    assert res["total_count"] == 1
    assert len(res["conversations"]) == 1
    assert res["conversations"][0]["email"] == "vanessa@bussola.com"


@pytest.mark.asyncio
async def test_get_conversation_by_id_prefers_latest_non_empty_email(db_session: Session):
    db = db_session
    client = models.Client(name="Cliente Email Detail")
    db.add(client)
    db.commit()
    db.refresh(client)

    phone = "5511998887766"
    convo = models.ChatConversation(
        client_id=client.id,
        phone=phone,
        contact_name="Maria",
        status="open",
    )
    lead_old = models.WebhookLead(
        client_id=client.id,
        name="Maria Antiga",
        phone=phone,
        email="maria.antiga@teste.com",
    )
    lead_new_empty = models.WebhookLead(
        client_id=client.id,
        name="Maria Sem Email",
        phone=phone,
        email=None,
    )
    db.add_all([convo, lead_old, lead_new_empty])
    db.commit()
    db.refresh(convo)

    user = models.User(email="detail_email@test.com", hashed_password="hash", role="admin")
    db.add(user)
    db.commit()

    res = await get_conversation_by_id(
        conversation_id=convo.id,
        client_id=client.id,
        current_user=user,
        db=db,
    )

    assert res["id"] == convo.id
    assert res["email"] == "maria.antiga@teste.com"


@pytest.mark.asyncio
async def test_update_contact_email_syncs_lead_and_sales_deal(db_session: Session):
    db = db_session
    client = models.Client(name="Cliente Email Sync")
    db.add(client)
    db.commit()
    db.refresh(client)

    phone = "5511999991111"
    convo = models.ChatConversation(
        client_id=client.id,
        phone=phone,
        contact_name="Carlos",
    )
    lead = models.WebhookLead(
        client_id=client.id,
        name="Carlos",
        phone=phone,
        email=None,
    )
    pipeline = models.SalesPipeline(client_id=client.id, name="Funil Principal")
    db.add_all([convo, lead, pipeline])
    db.commit()
    db.refresh(convo)
    db.refresh(lead)
    db.refresh(pipeline)

    stage = models.SalesPipelineStage(pipeline_id=pipeline.id, client_id=client.id, name="Lead", order_index=0)
    db.add(stage)
    db.commit()
    db.refresh(stage)

    deal = models.SalesDeal(
        client_id=client.id,
        pipeline_id=pipeline.id,
        stage_id=stage.id,
        contact_name="Carlos",
        contact_phone=phone,
        contact_email=None,
    )
    user = models.User(email="sync_email@test.com", hashed_password="hash", role="admin")
    db.add_all([deal, user])
    db.commit()
    db.refresh(deal)

    payload = UpdateContactEmailPayload(email="  Carlos.Novo@Teste.COM ")
    res = await update_conversation_contact_email(
        conversation_id=convo.id,
        payload=payload,
        client_id=client.id,
        current_user=user,
        db=db,
    )

    assert res["status"] == "ok"
    assert res["email"] == "carlos.novo@teste.com"
    assert res["leads_updated"] == 1

    db.refresh(lead)
    db.refresh(deal)
    assert lead.email == "carlos.novo@teste.com"
    assert deal.contact_email == "carlos.novo@teste.com"


@pytest.mark.asyncio
async def test_update_contact_email_creates_lead_when_missing(db_session: Session):
    db = db_session
    client = models.Client(name="Cliente Email Create Lead")
    db.add(client)
    db.commit()
    db.refresh(client)

    phone = "5511999992222"
    convo = models.ChatConversation(
        client_id=client.id,
        phone=phone,
        contact_name="Ana",
    )
    user = models.User(email="create_lead_email@test.com", hashed_password="hash", role="admin")
    db.add_all([convo, user])
    db.commit()
    db.refresh(convo)

    payload = UpdateContactEmailPayload(email="ana@empresa.com")
    res = await update_conversation_contact_email(
        conversation_id=convo.id,
        payload=payload,
        client_id=client.id,
        current_user=user,
        db=db,
    )

    assert res["status"] == "ok"
    assert res["email"] == "ana@empresa.com"
    assert res["leads_updated"] == 1

    created_lead = db.query(models.WebhookLead).filter(
        models.WebhookLead.client_id == client.id,
        models.WebhookLead.phone == phone,
    ).first()
    assert created_lead is not None
    assert created_lead.email == "ana@empresa.com"
    assert created_lead.name == "Ana"


@pytest.mark.asyncio
async def test_update_contact_email_clears_when_empty(db_session: Session):
    db = db_session
    client = models.Client(name="Cliente Email Clear")
    db.add(client)
    db.commit()
    db.refresh(client)

    phone = "5511999993333"
    convo = models.ChatConversation(
        client_id=client.id,
        phone=phone,
        contact_name="Pedro",
    )
    lead = models.WebhookLead(
        client_id=client.id,
        name="Pedro",
        phone=phone,
        email="pedro@antigo.com",
    )
    user = models.User(email="clear_email@test.com", hashed_password="hash", role="admin")
    db.add_all([convo, lead, user])
    db.commit()
    db.refresh(convo)
    db.refresh(lead)

    payload = UpdateContactEmailPayload(email="   ")
    res = await update_conversation_contact_email(
        conversation_id=convo.id,
        payload=payload,
        client_id=client.id,
        current_user=user,
        db=db,
    )

    assert res["status"] == "ok"
    assert res["email"] is None
    db.refresh(lead)
    assert lead.email is None


@pytest.mark.asyncio
async def test_update_contact_email_rejects_invalid_email(db_session: Session):
    db = db_session
    client = models.Client(name="Cliente Email Invalido")
    db.add(client)
    db.commit()
    db.refresh(client)

    convo = models.ChatConversation(
        client_id=client.id,
        phone="5511999994444",
        contact_name="Contato Invalido",
    )
    user = models.User(email="invalid_email@test.com", hashed_password="hash", role="admin")
    db.add_all([convo, user])
    db.commit()
    db.refresh(convo)

    payload = UpdateContactEmailPayload(email="email_sem_arroba")
    with pytest.raises(HTTPException) as exc_info:
        await update_conversation_contact_email(
            conversation_id=convo.id,
            payload=payload,
            client_id=client.id,
            current_user=user,
            db=db,
        )

    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_update_contact_email_client_isolation(db_session: Session):
    db = db_session
    client1 = models.Client(name="Cliente Isolamento 1")
    client2 = models.Client(name="Cliente Isolamento 2")
    db.add_all([client1, client2])
    db.commit()
    db.refresh(client1)
    db.refresh(client2)

    convo = models.ChatConversation(
        client_id=client1.id,
        phone="5511999995555",
        contact_name="Contato Cliente 1",
    )
    user = models.User(email="isolation_email@test.com", hashed_password="hash", role="admin")
    db.add_all([convo, user])
    db.commit()
    db.refresh(convo)

    payload = UpdateContactEmailPayload(email="hacker@teste.com")
    with pytest.raises(HTTPException) as exc_info:
        await update_conversation_contact_email(
            conversation_id=convo.id,
            payload=payload,
            client_id=client2.id,
            current_user=user,
            db=db,
        )

    assert exc_info.value.status_code == 403
