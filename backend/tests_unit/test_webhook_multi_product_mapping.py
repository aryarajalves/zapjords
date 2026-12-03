import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base
import models
from routers.webhooks_public import GLOBAL_DEDUPLICATION_LOCKS, handle_external_webhook
from schemas_domain.webhooks import WebhookEventMappingBase
from services.webhooks_utils import mapping_matches_product, parse_mapping_products


def test_parse_mapping_products_variants():
    assert parse_mapping_products(None) == []
    assert parse_mapping_products("") == []
    assert parse_mapping_products("Bússola Astrológica") == ["Bússola Astrológica"]
    assert parse_mapping_products('["Bussola Astrologica", "Bússola Astrológica"]') == [
        "Bussola Astrologica",
        "Bússola Astrológica",
    ]
    assert parse_mapping_products(["Produto A, Edição Especial", "Produto B"]) == [
        "Produto A, Edição Especial",
        "Produto B",
    ]


def test_mapping_matches_product_or_logic_case_insensitive():
    raw = '["Bussola Astrologica", "Bússola Astrológica"]'
    assert mapping_matches_product(raw, "Bussola Astrologica") is True
    assert mapping_matches_product(raw, "  bússola astrológica ") is True
    assert mapping_matches_product(raw, "O timing da Lua") is False
    assert mapping_matches_product(None, "Bússola Astrológica") is False


def test_schema_normalizes_product_name_list():
    m0 = WebhookEventMappingBase(event_type="compra_aprovada", product_name=[])
    assert m0.product_name is None

    m1 = WebhookEventMappingBase(event_type="compra_aprovada", product_name=["Bússola Astrológica"])
    assert m1.product_name == "Bússola Astrológica"

    m2 = WebhookEventMappingBase(
        event_type="compra_aprovada",
        product_name=["Bussola Astrologica", "Bússola Astrológica", "Bussola Astrologica"],
    )
    assert json.loads(m2.product_name) == ["Bussola Astrologica", "Bússola Astrológica"]


@pytest.mark.asyncio
async def test_handle_external_webhook_matches_multi_product_or_logic():
    GLOBAL_DEDUPLICATION_LOCKS.clear()

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()

    try:
        client = models.Client(name="Cliente Multi Produto")
        db.add(client)
        db.commit()
        db.refresh(client)

        integration = models.WebhookIntegration(
            client_id=client.id,
            name="Bussula - Hotmart",
            platform="hotmart",
            status="active",
        )
        db.add(integration)
        db.commit()
        db.refresh(integration)

        mapping = models.WebhookEventMapping(
            integration_id=integration.id,
            event_type="compra_aprovada",
            product_name=json.dumps(["Bussola Astrologica", "Bússola Astrológica"], ensure_ascii=False),
            is_active=True,
            template_name="boas_vindas_bussola02",
        )
        db.add(mapping)
        db.commit()

        def make_req(phone, product_name):
            body = json.dumps({
                "id": f"tx-{phone}-{product_name}",
                "event": "PURCHASE_APPROVED",
                "data": {
                    "buyer": {
                        "name": "Cliente Teste",
                        "email": "cliente@teste.com",
                        "checkout_phone": phone,
                    },
                    "product": {"name": product_name},
                    "purchase": {"status": "APPROVED"},
                },
            }).encode("utf-8")
            req = MagicMock()
            req.method = "POST"
            req.headers = {}
            req.query_params = {}
            req.body = AsyncMock(return_value=body)
            return req

        bg_tasks = MagicMock()

        with patch("routers.webhooks_public.process_webhook_automation"), \
             patch("routers.webhooks_public.upsert_webhook_lead"):
            resp1 = await handle_external_webhook(
                integration_uuid=str(integration.id),
                request=make_req("5511999990001", "Bussola Astrologica"),
                background_tasks=bg_tasks,
                db=db,
            )
            resp2 = await handle_external_webhook(
                integration_uuid=str(integration.id),
                request=make_req("5511999990002", "Bússola Astrológica"),
                background_tasks=bg_tasks,
                db=db,
            )
            resp3 = await handle_external_webhook(
                integration_uuid=str(integration.id),
                request=make_req("5511999990003", "O timing da Lua"),
                background_tasks=bg_tasks,
                db=db,
            )

        assert resp1.get("status") == "success"
        assert resp2.get("status") == "success"
        assert resp3.get("status") == "skipped"
        assert resp3.get("reason") == "no_mapping_found"
    finally:
        db.close()
        engine.dispose()
