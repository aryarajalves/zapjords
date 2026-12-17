"""Gatilho de etiqueta do CRM disparado por qualquer caminho de aplicação de etiqueta."""
import models
from services.unified_labels import sync_bulk_lead_tag_changes


def _setup(db, tag="comprou_astrowake_2.0"):
    client = models.Client(name="Cliente Gatilho Etiqueta")
    db.add(client)
    db.commit()
    pipeline = models.SalesPipeline(client_id=client.id, name="AstroWake", default_value=997.0)
    db.add(pipeline)
    db.commit()
    inicial = models.SalesPipelineStage(
        pipeline_id=pipeline.id, client_id=client.id, name="Lead", order_index=0, stage_type="initial"
    )
    venda = models.SalesPipelineStage(
        pipeline_id=pipeline.id, client_id=client.id, name="VENDA", order_index=1,
        stage_type="won", contact_tag_trigger=tag,
    )
    db.add_all([inicial, venda])
    db.commit()
    return client, pipeline, inicial, venda


def _deal(db, pipeline, phone):
    db.expire_all()
    return db.query(models.SalesDeal).filter_by(pipeline_id=pipeline.id, contact_phone=phone).first()


def test_etiqueta_no_contato_via_webhook_move_para_coluna(db_session):
    client, pipeline, _, venda = _setup(db_session)
    lead = models.WebhookLead(client_id=client.id, phone="5564999389724", name="Katia", tags="lead")
    db_session.add(lead)
    db_session.commit()
    assert _deal(db_session, pipeline, "5564999389724") is None

    lead.tags = "lead, comprou_astrowake_2.0"
    db_session.commit()

    deal = _deal(db_session, pipeline, "5564999389724")
    assert deal is not None
    assert deal.stage_id == venda.id
    assert deal.status == "won"


def test_contato_novo_ja_com_etiqueta_entra_na_coluna(db_session):
    client, pipeline, _, venda = _setup(db_session)
    db_session.add(models.WebhookLead(
        client_id=client.id, phone="5511977776666", name="Novo", tags="Comprou_AstroWake_2.0"
    ))
    db_session.commit()

    deal = _deal(db_session, pipeline, "5511977776666")
    assert deal is not None and deal.stage_id == venda.id


def test_deal_existente_em_outra_coluna_e_movido(db_session):
    client, pipeline, inicial, venda = _setup(db_session)
    db_session.add(models.SalesDeal(
        client_id=client.id, pipeline_id=pipeline.id, stage_id=inicial.id,
        contact_phone="5511955554444", contact_name="X", title="Oportunidade", status="open",
    ))
    lead = models.WebhookLead(client_id=client.id, phone="5511955554444", name="X", tags="")
    db_session.add(lead)
    db_session.commit()

    lead.tags = "comprou_astrowake_2.0"
    db_session.commit()

    deal = _deal(db_session, pipeline, "5511955554444")
    assert deal.stage_id == venda.id and deal.status == "won"


def test_etiqueta_na_conversa_tambem_dispara(db_session):
    client, pipeline, _, venda = _setup(db_session)
    convo = models.ChatConversation(client_id=client.id, phone="5511944443333", contact_name="Chat", labels=[])
    db_session.add(convo)
    db_session.commit()

    convo.labels = ["comprou_astrowake_2.0"]
    db_session.commit()

    deal = _deal(db_session, pipeline, "5511944443333")
    assert deal is not None and deal.stage_id == venda.id


def test_etiqueta_sem_gatilho_nao_cria_oportunidade(db_session):
    client, pipeline, _, _ = _setup(db_session)
    lead = models.WebhookLead(client_id=client.id, phone="5511933332222", name="Y", tags="")
    db_session.add(lead)
    db_session.commit()

    lead.tags = "outra_etiqueta"
    db_session.commit()

    assert _deal(db_session, pipeline, "5511933332222") is None


def test_rollback_descarta_gatilho(db_session):
    from services.unified_labels.crm_trigger import PENDING_KEY

    client, _, _, _ = _setup(db_session)
    lead = models.WebhookLead(client_id=client.id, phone="5511922221111", name="Z", tags="")
    db_session.add(lead)
    db_session.commit()

    lead.tags = "comprou_astrowake_2.0"
    db_session.flush()
    assert db_session.info.get(PENDING_KEY)
    db_session.rollback()
    assert not db_session.info.get(PENDING_KEY)


def test_gravacao_em_massa_dispara(db_session):
    client, pipeline, _, venda = _setup(db_session)
    sync_bulk_lead_tag_changes(db_session, client.id, [("5511911110000", "", "comprou_astrowake_2.0")])
    db_session.commit()

    deal = _deal(db_session, pipeline, "5511911110000")
    assert deal is not None and deal.stage_id == venda.id
