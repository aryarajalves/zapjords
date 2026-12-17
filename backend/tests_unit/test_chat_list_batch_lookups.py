from datetime import datetime, timezone

import models
from routers.chat.conversation_modules.conversation_filter_helpers import get_active_funnels_map
from services.utils.contact_name_helpers import find_best_contact_names_for_phones


def _client(db, name):
    client = models.Client(name=name, is_active=True)
    db.add(client)
    db.flush()
    return client


def test_find_best_contact_names_for_phones_resolve_em_lote(db_session):
    client = _client(db_session, "Cliente Nomes Lote")
    now = datetime.now(timezone.utc)
    pipeline = models.SalesPipeline(client_id=client.id, name="Vendas")
    db_session.add(pipeline)
    db_session.flush()
    stage = models.SalesPipelineStage(client_id=client.id, pipeline_id=pipeline.id, name="Novo")
    db_session.add(stage)
    db_session.flush()
    db_session.add_all([
        models.WebhookLead(client_id=client.id, phone="5511987654321", name="Maria Souza", updated_at=now),
        models.WebhookLead(client_id=client.id, phone="5521912345678", name="Lead_123", updated_at=now),
        models.SalesDeal(
            client_id=client.id, pipeline_id=pipeline.id, stage_id=stage.id, contact_phone="5521912345678", contact_name="João CRM"
        ),
    ])
    db_session.flush()

    names = find_best_contact_names_for_phones(
        db_session, client.id, ["11987654321", "5521912345678", "5531900000000", None]
    )

    assert names == {"87654321": "Maria Souza", "12345678": "João CRM"}


def test_get_active_funnels_map_individual_e_em_massa(db_session):
    client = _client(db_session, "Cliente Funis Ativos")
    funnel = models.Funnel(client_id=client.id, name="Funil Boas-vindas")
    db_session.add(funnel)
    db_session.flush()
    db_session.add_all([
        models.ScheduledTrigger(
            client_id=client.id, funnel_id=funnel.id, status="queued",
            contact_phone="5511911112222", is_bulk=False
        ),
        models.ScheduledTrigger(
            client_id=client.id, funnel_id=funnel.id, status="processing", is_bulk=True,
            contacts_list=[{"phone": "5511933334444"}, "5511955556666"]
        ),
        models.ScheduledTrigger(
            client_id=client.id, funnel_id=funnel.id, status="completed",
            contact_phone="5511977778888", is_bulk=False
        ),
    ])
    db_session.flush()

    result = get_active_funnels_map(db_session, client.id)

    assert set(result.keys()) == {"11112222", "33334444", "55556666"}
    assert result["33334444"]["name"] == "Funil Boas-vindas"
    assert result["11112222"]["status"] == "queued"
