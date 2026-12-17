"""Conversa criada pela primeira vez herda as etiquetas do contato (e backfill das antigas)."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import models
from services.unified_labels.backfill import backfill_client_conversation_labels
from services.unified_labels.sync import SKIP_SYNC_FLAG

ETIQUETA = "lead_grupo_14_astrowake"


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    models.Client.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


def _client(db, name="Cliente Teste"):
    client = models.Client(name=name)
    db.add(client)
    db.flush()
    return client


def test_conversa_nova_sem_etiqueta_herda_do_contato(db):
    client = _client(db)
    db.add(models.WebhookLead(client_id=client.id, phone="5562998373797", tags=f"{ETIQUETA}, VIP"))
    db.commit()

    convo = models.ChatConversation(client_id=client.id, phone="556298373797", contact_name="Marizete", status="open")
    db.add(convo)
    db.commit()
    db.refresh(convo)
    assert convo.labels == [ETIQUETA, "VIP"]


def test_conversa_nova_com_etiqueta_junta_as_do_contato(db):
    client = _client(db)
    db.add(models.WebhookLead(client_id=client.id, phone="5511988887777", tags=ETIQUETA))
    db.commit()

    convo = models.ChatConversation(client_id=client.id, phone="5511988887777", contact_name="X", labels=["Suporte"])
    db.add(convo)
    db.commit()
    db.refresh(convo)
    assert convo.labels == ["Suporte", ETIQUETA]


def test_contato_novo_sem_etiqueta_herda_da_conversa(db):
    client = _client(db)
    db.add(models.ChatConversation(client_id=client.id, phone="5511977776666", contact_name="Y", labels=["Aluno"]))
    db.commit()

    lead = models.WebhookLead(client_id=client.id, phone="5511977776666")
    db.add(lead)
    db.commit()
    db.refresh(lead)
    assert lead.tags == "Aluno"


def test_nao_mistura_clientes(db):
    c1, c2 = _client(db, "C1"), _client(db, "C2")
    db.add(models.WebhookLead(client_id=c1.id, phone="5511966665555", tags=ETIQUETA))
    db.commit()
    convo = models.ChatConversation(client_id=c2.id, phone="5511966665555", contact_name="Z")
    db.add(convo)
    db.commit()
    db.refresh(convo)
    assert not convo.labels


def test_backfill_copia_para_conversas_antigas_e_e_idempotente(db):
    client = _client(db)
    # Simula o estado criado pelo bug: conversa sem as etiquetas do contato
    db.info[SKIP_SYNC_FLAG] = True
    db.add(models.WebhookLead(client_id=client.id, phone="5562998373797", tags=ETIQUETA))
    convo = models.ChatConversation(client_id=client.id, phone="5562998373797", contact_name="M", labels=["Suporte"])
    outra = models.ChatConversation(client_id=client.id, phone="5511900001111", contact_name="N")
    db.add_all([convo, outra])
    db.commit()
    db.info.pop(SKIP_SYNC_FLAG)

    assert backfill_client_conversation_labels(db, client.id, dry_run=True)["conversations_updated"] == 1
    db.refresh(convo)
    assert convo.labels == ["Suporte"]

    assert backfill_client_conversation_labels(db, client.id)["conversations_updated"] == 1
    db.refresh(convo)
    db.refresh(outra)
    assert convo.labels == ["Suporte", ETIQUETA]
    assert not outra.labels
    backup = db.query(models.LabelUnificationBackup).filter_by(entity_id=convo.id).one()
    assert backup.entity_type == "conversation"

    assert backfill_client_conversation_labels(db, client.id)["conversations_updated"] == 0
