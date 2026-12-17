import os
import sys
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import models
from database import Base
from routers.leads.crud_routes import check_contacts_whatsapp_names

engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def _seed(db):
    db.add_all([models.Client(id=1, name="A"), models.Client(id=2, name="B")])
    now = datetime.now(timezone.utc)
    db.add_all([
        # Nome real vindo do perfil do WhatsApp (sem o 9º dígito no chat)
        models.ChatConversation(client_id=1, phone="553584297193", contact_name="Douglas", last_contact_message_at=now),
        # Escreveu, mas o perfil não tem nome utilizável
        models.ChatConversation(client_id=1, phone="5511984913214", contact_name="5511984913214", last_contact_message_at=now),
        # Conversa só de saída (nunca escreveu) e sem nome
        models.ChatConversation(client_id=1, phone="5521911112222", contact_name="Contato", last_contact_message_at=None),
        # Mesmo telefone em outro cliente não pode vazar (anti-IDOR)
        models.ChatConversation(client_id=2, phone="5531933334444", contact_name="Outro Cliente", last_contact_message_at=now),
    ])
    db.commit()


def test_status_por_contato(db):
    _seed(db)
    user = models.User(id=1, email="t@example.com")
    phones = ["5535984297193", "5511984913214", "5521911112222", "5531933334444"]
    res = check_contacts_whatsapp_names({"phones": phones}, client_id=1, db=db, current_user=user)

    assert res["5535984297193"] == {"status": "found", "name": "Douglas"}
    assert res["5511984913214"] == {"status": "no_name", "name": None}
    assert res["5521911112222"] == {"status": "no_chat", "name": None}
    assert res["5531933334444"] == {"status": "no_chat", "name": None}


def test_lista_vazia_e_limite(db):
    user = models.User(id=1, email="t@example.com")
    assert check_contacts_whatsapp_names({"phones": []}, client_id=1, db=db, current_user=user) == {}
    with pytest.raises(HTTPException):
        check_contacts_whatsapp_names({"phones": ["1"] * 501}, client_id=1, db=db, current_user=user)
