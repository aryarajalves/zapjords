"""Cadastro único de etiquetas: contato <-> conversa, junção automática e renomear/excluir."""
import json

import models
from services.unified_labels import (
    UNIFIED_MARKER_KEY,
    is_client_unified,
    label_key,
    replace_label_everywhere,
    unify_client_labels,
)
from services.unified_labels.helpers import add_names, parse_lead_tags


def _client(db, name):
    c = models.Client(name=name, is_active=True)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def test_label_key_ignora_maiusculas_acentos_e_espacos():
    assert label_key("Clíente  VIP ") == label_key("cliente vip")
    assert add_names(["Cliente VIP"], ["cliente vip", "Novo"]) == ["Cliente VIP", "Novo"]


def test_etiqueta_no_contato_aparece_na_conversa(db_session):
    c = _client(db_session, "UL sync contato")
    convo = models.ChatConversation(client_id=c.id, phone="5511988881111", status="open", labels=["Suporte"])
    lead = models.WebhookLead(client_id=c.id, phone="11988881111", name="Ana", tags="Comprador")
    db_session.add_all([convo, lead])
    db_session.commit()

    # Ao cadastrar, cada lado herda o que o outro já tinha
    db_session.refresh(convo)
    db_session.refresh(lead)
    assert set(convo.labels) == {"Suporte", "Comprador"}
    assert set(parse_lead_tags(lead.tags)) == {"Suporte", "Comprador"}

    lead.tags = "Suporte, Comprador, VIP"
    db_session.commit()
    db_session.refresh(convo)
    assert "VIP" in convo.labels

    # Remover na conversa remove também do contato
    convo.labels = [l for l in convo.labels if l != "Comprador"]
    db_session.commit()
    db_session.refresh(lead)
    assert "Comprador" not in parse_lead_tags(lead.tags)

    # Nome novo vai para o cadastro único
    names = {l.name for l in db_session.query(models.ChatLabel).filter_by(client_id=c.id)}
    assert "VIP" in names


def test_sincronia_respeita_cliente(db_session):
    c1 = _client(db_session, "UL cliente 1")
    c2 = _client(db_session, "UL cliente 2")
    convo_c2 = models.ChatConversation(client_id=c2.id, phone="5511977772222", status="open", labels=[])
    db_session.add(convo_c2)
    db_session.commit()

    db_session.add(models.WebhookLead(client_id=c1.id, phone="5511977772222", name="X", tags="Só C1"))
    db_session.commit()
    db_session.refresh(convo_c2)
    assert convo_c2.labels == []


def test_juncao_une_sem_perder_e_cria_backup(db_session):
    c = _client(db_session, "UL junção")
    db_session.info["skip_unified_label_sync"] = True  # simula dados antigos, separados
    try:
        db_session.add(models.ChatLabel(client_id=c.id, name="Cliente VIP", color="#EF4444"))
        db_session.add(models.ChatLabel(client_id=c.id, name="clíente vip", color="#000000"))
        convo = models.ChatConversation(client_id=c.id, phone="5521966663333", status="open", labels=["Suporte"])
        lead = models.WebhookLead(client_id=c.id, phone="21966663333", name="Bia", tags="cliente vip, Lead Frio")
        db_session.add_all([convo, lead])
        db_session.commit()
    finally:
        db_session.info.pop("skip_unified_label_sync", None)

    stats = unify_client_labels(db_session, c.id)
    assert stats["duplicate_labels_merged"] == 1
    assert is_client_unified(db_session, c.id)

    db_session.refresh(convo)
    db_session.refresh(lead)
    # Grafia e cor do cadastro de conversa vencem; nada se perde
    assert set(convo.labels) == {"Suporte", "Cliente VIP", "Lead Frio"}
    assert set(parse_lead_tags(lead.tags)) == {"Suporte", "Cliente VIP", "Lead Frio"}
    labels = {l.name: l.color for l in db_session.query(models.ChatLabel).filter_by(client_id=c.id)}
    assert labels["Cliente VIP"] == "#EF4444"
    assert {"Suporte", "Lead Frio"} <= set(labels)

    backup_lead = db_session.query(models.LabelUnificationBackup).filter_by(
        client_id=c.id, entity_type="lead", entity_id=lead.id
    ).one()
    assert json.loads(backup_lead.original_value) == "cliente vip, Lead Frio"

    # Segunda execução não faz nada (idempotente)
    assert unify_client_labels(db_session, c.id) is None
    markers = db_session.query(models.AppConfig).filter_by(client_id=c.id, key=UNIFIED_MARKER_KEY).count()
    assert markers == 1


def test_renomear_e_excluir_vale_para_contato_e_conversa(db_session):
    c = _client(db_session, "UL renomear")
    convo = models.ChatConversation(client_id=c.id, phone="5531955554444", status="open", labels=["Antiga"])
    db_session.add(convo)
    db_session.commit()
    lead = db_session.query(models.WebhookLead).filter_by(client_id=c.id).first()
    if lead is None:
        lead = models.WebhookLead(client_id=c.id, phone="5531955554444", name="C", tags="antiga")
        db_session.add(lead)
        db_session.commit()

    replace_label_everywhere(db_session, c.id, "Antiga", "Nova")
    db_session.commit()
    db_session.refresh(convo)
    db_session.refresh(lead)
    assert convo.labels == ["Nova"]
    assert parse_lead_tags(lead.tags) == ["Nova"]

    replace_label_everywhere(db_session, c.id, "nova", None)
    db_session.commit()
    db_session.refresh(convo)
    db_session.refresh(lead)
    assert convo.labels == []
    assert lead.tags is None


def test_gravacao_em_massa_de_contatos_espelha_na_conversa(db_session):
    from services.unified_labels import sync_bulk_lead_tag_changes

    c = _client(db_session, "UL massa")
    convo = models.ChatConversation(client_id=c.id, phone="5541944445555", status="open", labels=["Antiga"])
    db_session.add(convo)
    db_session.commit()

    # bulk_insert_mappings não passa pelo before_flush; o helper cobre esse caminho
    db_session.bulk_insert_mappings(models.WebhookLead, [
        {"client_id": c.id, "phone": "5541944445555", "name": "D", "tags": "Importado"}
    ])
    sync_bulk_lead_tag_changes(db_session, c.id, [("5541944445555", None, "Importado")])
    db_session.commit()

    db_session.refresh(convo)
    assert set(convo.labels) == {"Antiga", "Importado"}
    names = {l.name for l in db_session.query(models.ChatLabel).filter_by(client_id=c.id)}
    assert "Importado" in names
