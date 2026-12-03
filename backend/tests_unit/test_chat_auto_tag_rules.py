import os
import sys
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import models  # noqa: E402
from core.deps import get_current_user, get_db, get_validated_client_id  # noqa: E402
from database import auto_migrate  # noqa: E402
from main import app  # noqa: E402
from services.chat_auto_tag_service import apply_rules_to_inbound_message  # noqa: E402


def _make_memory_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    models.Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _setup_app(db, client_ref, user_id=10):
    app.dependency_overrides[get_db] = lambda: (yield db)
    app.dependency_overrides[get_validated_client_id] = lambda: client_ref["id"]
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=user_id,
        role="admin",
        email="admin@teste.com",
        full_name="Admin",
    )
    return TestClient(app)


def test_auto_migrate_cria_tabela_chat_auto_tag_rules():
    engine = create_engine("sqlite:///:memory:")
    auto_migrate(engine)
    assert "chat_auto_tag_rules" in inspect(engine).get_table_names()


def test_crud_paginado_e_validacao_25_chars():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    db.add(models.Client(id=1, name="Cliente 1"))
    db.add(models.User(id=20, email="atend@teste.com", hashed_password="x", full_name="Carla Atendente", role="vendedor", is_active=True))
    db.commit()

    client_ref = {"id": 1}
    api = _setup_app(db, client_ref)
    try:
        # Bloqueia etiqueta com mais de 25 caracteres
        res_long = api.post(
            "/api/chat/auto-tag-rules",
            json={
                "name": "Regra Inválida",
                "keywords": ["bussola"],
                "conversation_labels": ["etiqueta_com_mais_de_25_caracteres"],
            },
        )
        assert res_long.status_code == 422

        # Criar regra válida
        res_ok = api.post(
            "/api/chat/auto-tag-rules",
            json={
                "name": "Interesse Bússola",
                "keywords": ["Bussola Astrologica", "mapa astral"],
                "match_type": "contains",
                "trigger_scope": "any_message",
                "conversation_labels": ["lead_bussola"],
                "contact_tags": ["interesse_bussola"],
                "assign_user_id": 20,
                "assign_only_if_unassigned": True,
            },
        )
        assert res_ok.status_code == 200
        created = res_ok.json()
        assert created["assign_user_name"] == "Carla Atendente"

        # Listagem paginada
        res_list = api.get("/api/chat/auto-tag-rules?page=1&limit=20")
        assert res_list.status_code == 200
        body = res_list.json()
        assert body["total"] == 1
        assert body["items"][0]["name"] == "Interesse Bússola"

        # Toggle ativo/inativo
        res_toggle = api.patch(f"/api/chat/auto-tag-rules/{created['id']}/toggle")
        assert res_toggle.status_code == 200
        assert res_toggle.json()["is_active"] is False
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_motor_tempo_real_multiplas_regras_sem_acento_contato_e_atendente():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    db.add(models.Client(id=1, name="Cliente 1"))
    db.add(models.User(id=30, email="v1@teste.com", hashed_password="x", full_name="Vendedor 1", role="vendedor", is_active=True))
    convo = models.ChatConversation(client_id=1, phone="5511999998888", contact_name="Drika", status="open")
    db.add(convo)
    db.flush()

    r1 = models.ChatAutoTagRule(
        client_id=1,
        name="Regra Bússola",
        keywords=["bussola astrologica"],
        match_type="contains",
        trigger_scope="any_message",
        conversation_labels=["lead_bussola"],
        contact_tags=["tag_bussola"],
        assign_user_id=30,
        assign_only_if_unassigned=True,
        is_active=True,
    )
    r2 = models.ChatAutoTagRule(
        client_id=1,
        name="Regra Interesse",
        keywords=["saber mais"],
        match_type="contains",
        trigger_scope="any_message",
        conversation_labels=["quente"],
        contact_tags=["quente_lead"],
        is_active=True,
    )
    db.add_all([r1, r2])
    db.commit()

    res = apply_rules_to_inbound_message(
        db=db,
        client_id=1,
        convo=convo,
        message_text="Gostaria de SABER MAIS sobre o Bússola Astrológica!",
        is_first_message=False,
    )
    assert res["matched_rules"] == 2
    assert res["updated"] is True

    db.refresh(convo)
    assert "lead_bussola" in (convo.labels or [])
    assert "quente" in (convo.labels or [])
    assert convo.assigned_user_id == 30

    lead = db.query(models.WebhookLead).filter_by(client_id=1).first()
    assert lead is not None
    assert "tag_bussola" in lead.tags
    assert "quente_lead" in lead.tags
    db.close()


def test_escopo_first_message_e_aplicacao_retroativa_e_isolamento_tenant():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    db.add(models.Client(id=1, name="Cliente 1"))
    db.add(models.Client(id=2, name="Cliente 2"))

    convo_c1 = models.ChatConversation(client_id=1, phone="5511911112222", contact_name="Marília", status="open")
    convo_c2 = models.ChatConversation(client_id=2, phone="5511933334444", contact_name="Outro", status="open")
    db.add_all([convo_c1, convo_c2])
    db.flush()

    db.add(models.ChatMessage(conversation_id=convo_c1.id, sender_type="contact", content="Comprei o curso neste momento"))
    db.add(models.ChatMessage(conversation_id=convo_c2.id, sender_type="contact", content="Comprei o curso neste momento"))

    rule_first = models.ChatAutoTagRule(
        client_id=1,
        name="Compra no Chat",
        keywords=["comprei o curso"],
        match_type="contains",
        trigger_scope="first_message",
        conversation_labels=["aluno_novo"],
        contact_tags=[],
        is_active=True,
    )
    db.add(rule_first)
    db.commit()

    # Em tempo real com is_first_message=False não dispara first_message
    res_not_first = apply_rules_to_inbound_message(db, 1, convo_c1, "Comprei o curso", is_first_message=False)
    assert res_not_first["matched_rules"] == 0

    # Aplicação retroativa via endpoint
    client_ref = {"id": 1}
    api = _setup_app(db, client_ref)
    try:
        res_retro = api.post(f"/api/chat/auto-tag-rules/{rule_first.id}/apply-retroactive")
        assert res_retro.status_code == 200
        assert res_retro.json()["updated_conversations"] == 1

        db.refresh(convo_c1)
        db.refresh(convo_c2)
        assert "aluno_novo" in (convo_c1.labels or [])
        assert "aluno_novo" not in (convo_c2.labels or [])

        # Isolamento multi-tenant: Cliente 2 recebe 404 na regra do Cliente 1
        client_ref["id"] = 2
        res_cross = api.post(f"/api/chat/auto-tag-rules/{rule_first.id}/apply-retroactive")
        assert res_cross.status_code == 404
    finally:
        app.dependency_overrides.clear()
        db.close()
