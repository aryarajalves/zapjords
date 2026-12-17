from datetime import datetime, timezone, timedelta
from types import SimpleNamespace

import models
from services.crm_modules.crm_board_service import build_pipeline_board_data, list_stage_deals_paginated
from services.crm_modules.crm_purchase_date import extract_purchase_datetime, parse_purchase_datetime
from services.crm_service import process_webhook_kanban_trigger


def _setup_board(db_session):
    client = models.Client(name="Cliente Kanban Busca")
    db_session.add(client)
    db_session.commit()
    pipeline = models.SalesPipeline(client_id=client.id, name="Pipe")
    db_session.add(pipeline)
    db_session.commit()
    stage = models.SalesPipelineStage(
        pipeline_id=pipeline.id, client_id=client.id, name="Venda", order_index=0, stage_type="won"
    )
    db_session.add(stage)
    db_session.commit()

    base = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    rows = [
        ("Carlos", "5511999990001", 100.0, 1),
        ("ana", "5511999990002", 500.0, 2),
        ("5511999990003", "5511999990003", 50.0, 3),
        ("Sem Nome", "5511999990004", 10.0, 4),
        ("Bruno", "5511999990005", 300.0, 5),
    ]
    for name, phone, value, day in rows:
        db_session.add(models.SalesDeal(
            client_id=client.id, pipeline_id=pipeline.id, stage_id=stage.id,
            contact_name=name, contact_phone=phone, value=value, status="won",
            stage_entered_at=base + timedelta(days=day),
        ))
    db_session.commit()
    return client, pipeline, stage


def _names(items):
    return [d["contact_name"] for d in items]


def test_ordenacao_por_nome_coloca_quem_so_tem_numero_no_fim(db_session):
    client, _, stage = _setup_board(db_session)
    page = list_stage_deals_paginated(db_session, client.id, stage.id, sort="name_asc")
    assert _names(page["items"])[:3] == ["ana", "Bruno", "Carlos"]
    assert set(_names(page["items"])[3:]) == {"5511999990003", "Sem Nome"}

    page_desc = list_stage_deals_paginated(db_session, client.id, stage.id, sort="name_desc")
    assert _names(page_desc["items"])[:3] == ["Carlos", "Bruno", "ana"]


def test_ordenacao_por_data_e_valor(db_session):
    client, _, stage = _setup_board(db_session)
    recent = list_stage_deals_paginated(db_session, client.id, stage.id, sort="recent")
    assert _names(recent["items"])[0] == "Bruno"
    oldest = list_stage_deals_paginated(db_session, client.id, stage.id, sort="oldest")
    assert _names(oldest["items"])[0] == "Carlos"
    by_value = list_stage_deals_paginated(db_session, client.id, stage.id, sort="value_desc")
    assert _names(by_value["items"])[0] == "ana"


def test_busca_no_servidor_por_nome_e_telefone_com_paginacao(db_session):
    client, pipeline, stage = _setup_board(db_session)
    by_name = list_stage_deals_paginated(db_session, client.id, stage.id, search="carl")
    assert _names(by_name["items"]) == ["Carlos"]
    by_phone = list_stage_deals_paginated(db_session, client.id, stage.id, search="99990005")
    assert _names(by_phone["items"]) == ["Bruno"]

    board = build_pipeline_board_data(db_session, client.id, pipeline.id, stage_limit=2, search="5511")
    col = board["stages"][0]
    assert col["matching_deals"] == 5 and len(col["deals"]) == 2 and col["has_more"] is True
    board_filtered = build_pipeline_board_data(db_session, client.id, pipeline.id, stage_limit=2, search="bruno")
    col = board_filtered["stages"][0]
    assert col["matching_deals"] == 1 and col["has_more"] is False
    assert board_filtered["total_deals"] == 5  # contador do topo continua com o total


def test_extrai_data_da_compra_hotmart_e_kiwify():
    hotmart = {"event": "PURCHASE_APPROVED", "data": {"purchase": {"approved_date": 1765900800000}}}
    assert extract_purchase_datetime(hotmart) == datetime(2025, 12, 16, 16, 0, tzinfo=timezone.utc)
    kiwify = {"order_status": "paid", "approved_date": "2025-12-16 13:00"}  # horário de Brasília
    assert extract_purchase_datetime(kiwify) == datetime(2025, 12, 16, 16, 0, tzinfo=timezone.utc)
    assert extract_purchase_datetime({"data": {"purchase": {"order_date": 1765900800000}}}) is None
    assert parse_purchase_datetime("lixo") is None


def test_webhook_grava_data_real_da_compra_no_card(db_session):
    client, _, stage = _setup_board(db_session)
    sale_at = datetime(2025, 12, 16, 16, 0, tzinfo=timezone.utc)
    mapping = SimpleNamespace(id=1, kanban_active=True, kanban_stage_id=stage.id,
                              kanban_product_name=None, kanban_value=0.0, kanban_lost_reason=None)
    deal = process_webhook_kanban_trigger(
        db_session, client.id, mapping, phone="5511988887777", name="Nova Compra",
        platform="hotmart", purchased_at=sale_at,
    )
    assert deal.purchased_at.replace(tzinfo=timezone.utc) == sale_at
