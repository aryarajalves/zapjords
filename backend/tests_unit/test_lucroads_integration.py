# Grupo 1: Bibliotecas padrão do Python
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

# Grupo 2: Bibliotecas externas
import pytest
from sqlalchemy import create_engine, inspect, text

# Grupo 3: Módulos locais
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from schemas_domain.webhooks import WebhookEventMappingBase
from scripts.database.add_webhook_mapping_lucroads_column import migrate as run_lucroads_migration
from services.lucroads_service import (
    forward_batch_to_lucroads,
    forward_event_to_lucroads,
    get_lucroads_config,
    normalize_lucroads_webhook_url,
    test_lucroads_connection as run_lucroads_connection_check,
)

SAMPLE_HOTMART_PAYLOAD = {
    "event": "PURCHASE_APPROVED",
    "creation_date": 1735420800000,
    "data": {
        "product": {"id": 123456, "name": "Produto Teste"},
        "buyer": {"name": "João Teste", "email": "joao@teste.com"},
        "purchase": {
            "transaction": "HP1234567890",
            "status": "APPROVED",
            "price": {"value": 97.0, "currency_value": "BRL"},
            "origin": {
                "utm_source": "FB",
                "utm_campaign": "Campanha Quiz|120210998877",
                "utm_medium": "Conjunto Aberto|120210998878",
                "utm_content": "Criativo 01|120210998879",
                "utm_term": "Instagram_Stories",
                "sck": "FB|120210998877|120210998878|120210998879",
            },
        },
    },
}


class _DummyResponse:
    def __init__(self, status_code=200, json_data=None, text_body="ok"):
        self.status_code = status_code
        self._json_data = json_data if json_data is not None else {"status": "received", "processed": 1, "failed": 0, "errors": []}
        self.text = text_body

    def json(self):
        return self._json_data


@pytest.mark.asyncio
async def test_forward_event_preserves_raw_payload_and_headers(monkeypatch):
    monkeypatch.setenv("LUCROADS_WEBHOOK_URL", "http://host.docker.internal:8042/api/webhooks/zapjords")
    monkeypatch.setenv("LUCROADS_WEBHOOK_SECRET", "segredo-super-teste")

    mock_post = AsyncMock(return_value=_DummyResponse(200))
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.post = mock_post

    with patch("services.lucroads_service.httpx.AsyncClient", return_value=mock_client), \
         patch("services.lucroads_service._update_history_lucroads_sync") as mock_update:
        result = await forward_event_to_lucroads(
            platform="Hotmart",
            raw_payload=SAMPLE_HOTMART_PAYLOAD,
            history_id=42,
            integration_id="integ-1",
            retry_base_delay=0,
        )

    assert result["status"] == "sent"
    assert result["http_status"] == 200
    assert result["attempts"] == 1
    mock_post.assert_awaited_once()
    call_kwargs = mock_post.call_args.kwargs
    assert call_kwargs["headers"]["X-ZAPJORDS-SECRET"] == "segredo-super-teste"
    assert call_kwargs["json"]["platform"] == "hotmart"
    assert call_kwargs["json"]["payload"] == SAMPLE_HOTMART_PAYLOAD
    assert call_kwargs["json"]["payload"]["data"]["purchase"]["origin"]["sck"] == "FB|120210998877|120210998878|120210998879"
    mock_update.assert_called_once()


@pytest.mark.asyncio
async def test_forward_event_skips_when_env_missing(monkeypatch):
    monkeypatch.delenv("LUCROADS_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("LUCROADS_WEBHOOK_SECRET", raising=False)

    with patch("services.lucroads_service.httpx.AsyncClient") as mock_cls, \
         patch("services.lucroads_service._update_history_lucroads_sync"):
        result = await forward_event_to_lucroads(
            platform="hotmart",
            raw_payload=SAMPLE_HOTMART_PAYLOAD,
            history_id=10,
        )

    assert result["status"] == "skipped"
    assert result["reason"] == "missing_env_config"
    mock_cls.assert_not_called()


@pytest.mark.asyncio
async def test_forward_event_rejects_invalid_url(monkeypatch):
    monkeypatch.setenv("LUCROADS_WEBHOOK_URL", "ftp://invalid-scheme")
    monkeypatch.setenv("LUCROADS_WEBHOOK_SECRET", "segredo")

    with patch("services.lucroads_service.httpx.AsyncClient") as mock_cls, \
         patch("services.lucroads_service._update_history_lucroads_sync"):
        result = await forward_event_to_lucroads(
            platform="hotmart",
            raw_payload=SAMPLE_HOTMART_PAYLOAD,
        )

    assert result["status"] == "failed"
    mock_cls.assert_not_called()


@pytest.mark.asyncio
async def test_forward_event_401_does_not_retry(monkeypatch):
    monkeypatch.setenv("LUCROADS_WEBHOOK_URL", "http://localhost:8042/api/webhooks/zapjords")
    monkeypatch.setenv("LUCROADS_WEBHOOK_SECRET", "segredo-errado")

    mock_post = AsyncMock(return_value=_DummyResponse(401, text_body='{"detail":"Segredo inválido"}'))
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.post = mock_post

    with patch("services.lucroads_service.httpx.AsyncClient", return_value=mock_client), \
         patch("services.lucroads_service._update_history_lucroads_sync"):
        result = await forward_event_to_lucroads(
            platform="hotmart",
            raw_payload=SAMPLE_HOTMART_PAYLOAD,
            max_retries=3,
            retry_base_delay=0,
        )

    assert result["status"] == "failed"
    assert result["http_status"] == 401
    assert mock_post.await_count == 1


@pytest.mark.asyncio
async def test_forward_event_retries_on_503_and_recovers(monkeypatch):
    monkeypatch.setenv("LUCROADS_WEBHOOK_URL", "http://localhost:8042/api/webhooks/zapjords")
    monkeypatch.setenv("LUCROADS_WEBHOOK_SECRET", "segredo-ok")

    mock_post = AsyncMock(side_effect=[
        _DummyResponse(503, text_body="Service Unavailable"),
        _DummyResponse(200),
    ])
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.post = mock_post

    with patch("services.lucroads_service.httpx.AsyncClient", return_value=mock_client), \
         patch("services.lucroads_service._update_history_lucroads_sync"):
        result = await forward_event_to_lucroads(
            platform="hotmart",
            raw_payload=SAMPLE_HOTMART_PAYLOAD,
            max_retries=3,
            retry_base_delay=0,
        )

    assert result["status"] == "sent"
    assert result["attempts"] == 2
    assert mock_post.await_count == 2


@pytest.mark.asyncio
async def test_forward_batch_empty_list(monkeypatch):
    monkeypatch.setenv("LUCROADS_WEBHOOK_URL", "http://localhost:8042/api/webhooks/zapjords")
    monkeypatch.setenv("LUCROADS_WEBHOOK_SECRET", "segredo-ok")

    result = await forward_batch_to_lucroads([])
    assert result["status"] == "received"
    assert result["total"] == 0
    assert result["batches"] == 0


@pytest.mark.asyncio
async def test_forward_batch_chunks_with_remainder_and_partial_failure(monkeypatch):
    monkeypatch.setenv("LUCROADS_WEBHOOK_URL", "http://localhost:8042/api/webhooks/zapjords")
    monkeypatch.setenv("LUCROADS_WEBHOOK_SECRET", "segredo-ok")

    events = [{"platform": "hotmart", "payload": {"id": i}} for i in range(11)]

    # 3 lotes (5, 5, 1): lote 1 falha (500), lotes 2 e 3 sucedem
    mock_post = AsyncMock(side_effect=[
        _DummyResponse(500, text_body="Internal Error"),
        _DummyResponse(200, json_data={"status": "received", "processed": 5, "failed": 0, "errors": []}),
        _DummyResponse(200, json_data={"status": "received", "processed": 1, "failed": 0, "errors": []}),
    ])
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.post = mock_post

    with patch("services.lucroads_service.httpx.AsyncClient", return_value=mock_client):
        result = await forward_batch_to_lucroads(events, batch_size=5)

    assert result["status"] == "partial"
    assert result["total"] == 11
    assert result["batches"] == 3
    assert result["processed"] == 6
    assert result["failed"] == 5
    assert len(result["errors"]) == 1
    assert mock_post.await_count == 3


def test_schema_accepts_lucroads_active_boolean_variants():
    m_default = WebhookEventMappingBase(event_type="compra_aprovada")
    assert m_default.lucroads_active is False

    m_true = WebhookEventMappingBase(event_type="compra_aprovada", lucroads_active="true")
    assert m_true.lucroads_active is True

    m_false = WebhookEventMappingBase(event_type="compra_aprovada", lucroads_active="false")
    assert m_false.lucroads_active is False


def test_lucroads_migration_is_idempotent_on_sqlite():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE webhook_event_mappings (id INTEGER PRIMARY KEY, event_type VARCHAR)"))

    run_lucroads_migration(target_engine=engine)
    run_lucroads_migration(target_engine=engine)  # 2ª execução não pode falhar

    cols = [c["name"] for c in inspect(engine).get_columns("webhook_event_mappings")]
    assert "lucroads_active" in cols


@pytest.mark.asyncio
@pytest.mark.parametrize("lucroads_active,expected_scheduled", [(True, True), (False, False)])
async def test_webhook_public_respects_lucroads_active_toggle(lucroads_active, expected_scheduled):
    import json
    import uuid
    from fastapi import BackgroundTasks
    from routers.webhooks_public import GLOBAL_DEDUPLICATION_LOCKS, GLOBAL_WEBHOOK_LOCKS, handle_external_webhook

    GLOBAL_WEBHOOK_LOCKS.clear()
    GLOBAL_DEDUPLICATION_LOCKS.clear()

    integ_id = uuid.uuid4()
    fake_integration = MagicMock()
    fake_integration.id = integ_id
    fake_integration.client_id = 1
    fake_integration.name = "Hotmart Principal"
    fake_integration.platform = "hotmart"
    fake_integration.status = "active"
    fake_integration.custom_fields_mapping = {}
    fake_integration.upsell_products = []
    fake_integration.discovered_products = ["Produto Teste"]

    fake_mapping = MagicMock()
    fake_mapping.id = 77
    fake_mapping.event_type = "compra_aprovada"
    fake_mapping.product_name = None
    fake_mapping.feedback_filter = None
    fake_mapping.is_active = True
    fake_mapping.manychat_active = False
    fake_mapping.kanban_active = False
    fake_mapping.lucroads_active = lucroads_active
    fake_mapping.private_note = None
    fake_mapping.chatwoot_label = []
    fake_mapping.send_as_free_message = False
    fake_mapping.internal_tags = ""
    fake_mapping.update_contact_on_trigger = False

    fake_db = MagicMock()
    fake_query_integ = MagicMock()
    fake_query_integ.filter.return_value.first.return_value = fake_integration
    fake_query_map = MagicMock()
    fake_query_map.filter.return_value.all.return_value = [fake_mapping]

    def query_side_effect(model_cls):
        name = getattr(model_cls, "__name__", "")
        if name == "WebhookIntegration":
            return fake_query_integ
        if name == "WebhookEventMapping":
            return fake_query_map
        return MagicMock()

    fake_db.query.side_effect = query_side_effect
    fake_db.refresh.side_effect = lambda obj: setattr(obj, "id", 999)

    body_bytes = json.dumps(SAMPLE_HOTMART_PAYLOAD).encode("utf-8")
    fake_request = MagicMock()
    fake_request.method = "POST"
    fake_request.headers = {"content-type": "application/json"}
    fake_request.query_params = {}
    fake_request.body = AsyncMock(return_value=body_bytes)

    bg_tasks = BackgroundTasks()

    with patch("routers.webhooks_public.rabbitmq.publish_event", new_callable=AsyncMock), \
         patch("routers.webhooks_public.forward_event_to_lucroads") as mock_forward:
        resp = await handle_external_webhook(
            integration_uuid=str(integ_id),
            request=fake_request,
            background_tasks=bg_tasks,
            db=fake_db,
        )

    assert resp["status"] == "success"
    lucroads_tasks = [t for t in bg_tasks.tasks if t.func is mock_forward]
    assert bool(lucroads_tasks) is expected_scheduled
    if expected_scheduled:
        assert lucroads_tasks[0].kwargs["platform"] == "hotmart"
        assert lucroads_tasks[0].kwargs["raw_payload"] == SAMPLE_HOTMART_PAYLOAD
        assert lucroads_tasks[0].kwargs["client_id"] == 1


def test_normalize_lucroads_webhook_url_accepts_base_and_full_url():
    assert normalize_lucroads_webhook_url("https://lucroads.clientea.com.br") == "https://lucroads.clientea.com.br/api/webhooks/zapjords"
    assert normalize_lucroads_webhook_url("https://lucroads.clientea.com.br/") == "https://lucroads.clientea.com.br/api/webhooks/zapjords"
    assert normalize_lucroads_webhook_url("https://lucroads.clientea.com.br/api/webhooks/zapjords") == "https://lucroads.clientea.com.br/api/webhooks/zapjords"
    assert normalize_lucroads_webhook_url("") == ""


def test_get_lucroads_config_isolates_clients_and_decrypts_secret(monkeypatch):
    from core.encryption import encrypt_token

    monkeypatch.setenv("LUCROADS_WEBHOOK_URL", "https://fallback-global.com")
    monkeypatch.setenv("LUCROADS_WEBHOOK_SECRET", "global-secret")

    row_url_c1 = MagicMock(key="LUCROADS_WEBHOOK_URL", value="https://cliente1.lucroads.com")
    row_sec_c1 = MagicMock(key="LUCROADS_WEBHOOK_SECRET", value=encrypt_token("segredo-cliente-1"))
    row_url_c2 = MagicMock(key="LUCROADS_WEBHOOK_URL", value="https://cliente2.lucroads.com/api/webhooks/zapjords")
    row_sec_c2 = MagicMock(key="LUCROADS_WEBHOOK_SECRET", value=encrypt_token("segredo-cliente-2"))

    fake_db_1 = MagicMock()
    fake_db_1.query.return_value.filter.return_value.all.return_value = [row_url_c1, row_sec_c1]

    fake_db_2 = MagicMock()
    fake_db_2.query.return_value.filter.return_value.all.return_value = [row_url_c2, row_sec_c2]

    url1, sec1 = get_lucroads_config(client_id=1, db=fake_db_1)
    url2, sec2 = get_lucroads_config(client_id=2, db=fake_db_2)

    assert url1 == "https://cliente1.lucroads.com/api/webhooks/zapjords"
    assert sec1 == "segredo-cliente-1"
    assert url2 == "https://cliente2.lucroads.com/api/webhooks/zapjords"
    assert sec2 == "segredo-cliente-2"


@pytest.mark.asyncio
async def test_lucroads_connection_validates_and_blocks_metadata_ssrf():
    blocked = await run_lucroads_connection_check(
        client_id=1,
        raw_url="http://169.254.169.254/latest/meta-data",
        raw_secret="abc",
        db=MagicMock(),
    )
    assert blocked["success"] is False

    mock_post = AsyncMock(return_value=_DummyResponse(200))
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.post = mock_post

    with patch("services.lucroads_service.httpx.AsyncClient", return_value=mock_client):
        ok = await run_lucroads_connection_check(
            client_id=1,
            raw_url="https://cliente1.lucroads.com",
            raw_secret="segredo-valido",
            db=MagicMock(),
        )

    assert ok["success"] is True
    assert ok["endpoint"] == "https://cliente1.lucroads.com/api/webhooks/zapjords"
    assert mock_post.call_args.kwargs["json"] == {"events": []}
    assert mock_post.call_args.kwargs["headers"]["X-ZAPJORDS-SECRET"] == "segredo-valido"


@pytest.mark.asyncio
async def test_sync_history_to_lucroads_requires_client_config():
    import uuid
    from fastapi import BackgroundTasks, HTTPException
    from routers.webhooks.actions import SyncLucroAdsHistoryRequest, sync_history_to_lucroads

    integ_id = uuid.uuid4()
    fake_integ = MagicMock(id=integ_id, client_id=5, platform="hotmart")
    fake_db = MagicMock()
    fake_db.query.return_value.filter.return_value.first.return_value = fake_integ

    with patch("routers.webhooks.actions.get_lucroads_config", return_value=("", "")):
        with pytest.raises(HTTPException) as exc_info:
            await sync_history_to_lucroads(
                integration_id=str(integ_id),
                req=SyncLucroAdsHistoryRequest(),
                background_tasks=BackgroundTasks(),
                x_client_id=5,
                db=fake_db,
                current_user=MagicMock(),
            )

    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_sync_history_to_lucroads_enqueues_job_and_prevents_concurrent_duplicate():
    import uuid
    from fastapi import BackgroundTasks
    from routers.webhooks.actions import SyncLucroAdsHistoryRequest, sync_history_to_lucroads
    from services.lucroads_service import LUCROADS_SYNC_JOBS

    integ_id = uuid.uuid4()
    LUCROADS_SYNC_JOBS.pop(str(integ_id), None)

    fake_integ = MagicMock(id=integ_id, client_id=7, platform="Hotmart")
    q_integ = MagicMock()
    q_integ.filter.return_value.first.return_value = fake_integ
    q_hist = MagicMock()
    q_hist.filter.return_value.filter.return_value.count.return_value = 3

    fake_db = MagicMock()
    fake_db.query.side_effect = lambda m: q_integ if getattr(m, "__name__", "") == "WebhookIntegration" else q_hist

    bg = BackgroundTasks()
    with patch("routers.webhooks.actions.get_lucroads_config", return_value=("https://c7.lucroads.com/api/webhooks/zapjords", "sec")):
        res = await sync_history_to_lucroads(
            integration_id=str(integ_id),
            req=SyncLucroAdsHistoryRequest(history_ids=[1, 2, 3]),
            background_tasks=bg,
            x_client_id=7,
            db=fake_db,
            current_user=MagicMock(),
        )

    assert res["status"] == "queued"
    assert res["total"] == 3
    assert len(bg.tasks) == 1

    # Simula job em andamento: nova chamada não deve duplicar task
    LUCROADS_SYNC_JOBS[str(integ_id)] = {"integration_id": str(integ_id), "client_id": 7, "status": "running", "total": 3}
    bg2 = BackgroundTasks()
    with patch("routers.webhooks.actions.get_lucroads_config", return_value=("https://c7.lucroads.com/api/webhooks/zapjords", "sec")):
        res2 = await sync_history_to_lucroads(
            integration_id=str(integ_id),
            req=SyncLucroAdsHistoryRequest(history_ids=[1, 2, 3]),
            background_tasks=bg2,
            x_client_id=7,
            db=fake_db,
            current_user=MagicMock(),
        )

    assert res2["status"] == "running"
    assert len(bg2.tasks) == 0
    LUCROADS_SYNC_JOBS.pop(str(integ_id), None)


@pytest.mark.asyncio
async def test_run_lucroads_history_sync_job_paginates_cursor_and_skips_non_sales():
    import uuid
    from services.lucroads_service import LUCROADS_SYNC_JOBS, run_lucroads_history_sync_job

    integ_id = str(uuid.uuid4())
    LUCROADS_SYNC_JOBS.pop(integ_id, None)

    page1 = [
        MagicMock(id=1, payload=SAMPLE_HOTMART_PAYLOAD),
        MagicMock(id=2, payload={"lead": {"id": 900001, "name": "Lead Perf 1"}, "event": "joined_webinar"}),
    ]
    page2 = [
        MagicMock(id=3, payload={"event": "PURCHASE_APPROVED", "test": True}),
        MagicMock(id=4, payload=SAMPLE_HOTMART_PAYLOAD),
    ]

    fake_db = MagicMock()
    q = fake_db.query.return_value
    q.filter.return_value = q
    q.order_by.return_value.limit.return_value.all.side_effect = [page1, page2, []]

    with patch("services.lucroads_service.SessionLocal", return_value=fake_db), \
         patch("services.lucroads_service.forward_batch_to_lucroads", new_callable=AsyncMock) as mock_batch:
        mock_batch.return_value = {"status": "received", "total": 2, "batches": 1, "processed": 2, "failed": 0, "errors": []}
        result = await run_lucroads_history_sync_job(
            integration_id=integ_id,
            client_id=9,
            platform="hotmart",
            total_candidates=4,
            batch_size=50,
            page_size=2,
        )

    assert result["status"] == "completed"
    assert result["scanned"] == 4
    assert result["sent"] == 2
    assert result["skipped"] == 2
    assert result["failed"] == 0
    mock_batch.assert_awaited_once()
    LUCROADS_SYNC_JOBS.pop(integ_id, None)


def _make_hotmart_payload(transaction: str, product_name: str, is_ob: bool = False, parent_tx: str = None, event: str = "PURCHASE_APPROVED"):
    purchase = {
        "transaction": transaction,
        "status": "APPROVED",
        "price": {"value": 47.0 if is_ob else 97.0, "currency_value": "BRL"},
        "origin": {
            "utm_source": "FB",
            "utm_campaign": "Campanha Real|123",
            "sck": "FB|123|456|789",
        },
    }
    if is_ob:
        purchase["order_bump"] = {
            "is_order_bump": True,
            "parent_purchase_transaction": parent_tx,
        }
    return {
        "event": event,
        "creation_date": 1735564380000,
        "data": {
            "product": {"id": 222 if is_ob else 111, "name": product_name},
            "buyer": {
                "name": "Comprador Real",
                "email": "comprador@teste.com",
                "checkout_phone": "5551992358086",
            },
            "purchase": purchase,
        },
    }


@pytest.mark.asyncio
async def test_realtime_lucroads_forwards_order_bumps_c2_c3_even_without_ob_mapping():
    """
    Teste de regressão (cenário real de produção):
    Integração Hotmart tem apenas gatilho de `compra_aprovada` com `lucroads_active=True`
    (sem gatilho de `compra_aprovada_ob`).
    Quando chegam C1 (HP0279528929C1), C2 (HP0279528929C2) e C3 (HP0279528929C3) no mesmo segundo:
      - C1, C2 e C3 devem TODOS ser salvos no WebhookHistory e encaminhados em tempo real ao LucroAds.
      - Evento não-venda (CLUB_FIRST_ACCESS) NÃO deve ser encaminhado ao LucroAds.
    """
    import json
    from fastapi import BackgroundTasks
    from sqlalchemy.orm import sessionmaker
    import models
    from routers.webhooks_public import GLOBAL_DEDUPLICATION_LOCKS, GLOBAL_WEBHOOK_LOCKS, handle_external_webhook

    GLOBAL_WEBHOOK_LOCKS.clear()
    GLOBAL_DEDUPLICATION_LOCKS.clear()

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    models.Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestSession()

    try:
        client = models.Client(name="Crassus Teste")
        db.add(client)
        db.flush()

        integration = models.WebhookIntegration(
            client_id=client.id,
            name="Bussula - Hotmart",
            platform="hotmart",
            status="active",
            custom_slug="bussula-hotmart-reg",
        )
        db.add(integration)
        db.flush()

        # Apenas o gatilho do produto principal tem lucroads_active=True (nenhum gatilho para compra_aprovada_ob!)
        mapping_main = models.WebhookEventMapping(
            integration_id=integration.id,
            event_type="compra_aprovada",
            product_name="Bússola Astrológica",
            is_active=True,
            lucroads_active=True,
            update_contact_on_trigger=False,
        )
        db.add(mapping_main)
        db.commit()

        payloads = [
            _make_hotmart_payload("HP0279528929C1", "Bússola Astrológica", is_ob=False),
            _make_hotmart_payload("HP0279528929C2", "Order Bump Guia Extra", is_ob=True, parent_tx="HP0279528929C1"),
            _make_hotmart_payload("HP0279528929C3", "Order Bump Guia Extra", is_ob=True, parent_tx="HP0279528929C1"),
            {"event": "CLUB_FIRST_ACCESS", "data": {"buyer": {"email": "comprador@teste.com"}}},
        ]

        forwarded_txs = []
        with patch("routers.webhooks_public.rabbitmq.publish_event", new_callable=AsyncMock), \
             patch("routers.webhooks_public.forward_event_to_lucroads") as mock_forward:
            for p in payloads:
                body_bytes = json.dumps(p).encode("utf-8")
                req = MagicMock()
                req.method = "POST"
                req.headers = {"content-type": "application/json"}
                req.query_params = {}
                req.body = AsyncMock(return_value=body_bytes)
                bg = BackgroundTasks()

                await handle_external_webhook(
                    integration_uuid="bussula-hotmart-reg",
                    request=req,
                    background_tasks=bg,
                    db=db,
                )

                for task in bg.tasks:
                    if task.func is mock_forward:
                        raw = task.kwargs["raw_payload"]
                        tx = raw.get("data", {}).get("purchase", {}).get("transaction")
                        forwarded_txs.append(tx)

        assert forwarded_txs == ["HP0279528929C1", "HP0279528929C2", "HP0279528929C3"]
        histories = db.query(models.WebhookHistory).filter(
            models.WebhookHistory.integration_id == integration.id
        ).all()
        # C1, C2, C3 e CLUB_FIRST_ACCESS todos salvos sem C3 ser engolido pela deduplicação de C2
        assert len(histories) == 4
    finally:
        db.close()
        engine.dispose()


@pytest.mark.asyncio
async def test_realtime_lucroads_does_not_forward_when_integration_has_lucroads_disabled():
    """Se nenhum gatilho ativo da integração tiver lucroads_active=True, nem C1 nem C2 são enviados."""
    import json
    from fastapi import BackgroundTasks
    from sqlalchemy.orm import sessionmaker
    import models
    from routers.webhooks_public import GLOBAL_DEDUPLICATION_LOCKS, GLOBAL_WEBHOOK_LOCKS, handle_external_webhook

    GLOBAL_WEBHOOK_LOCKS.clear()
    GLOBAL_DEDUPLICATION_LOCKS.clear()

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    models.Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestSession()

    try:
        client = models.Client(name="Cliente Sem LucroAds")
        db.add(client)
        db.flush()

        integration = models.WebhookIntegration(
            client_id=client.id,
            name="Hotmart Sem LucroAds",
            platform="hotmart",
            status="active",
            custom_slug="hotmart-no-lucroads",
        )
        db.add(integration)
        db.flush()

        mapping_main = models.WebhookEventMapping(
            integration_id=integration.id,
            event_type="compra_aprovada",
            is_active=True,
            lucroads_active=False,
            update_contact_on_trigger=False,
        )
        db.add(mapping_main)
        db.commit()

        forwarded_count = 0
        with patch("routers.webhooks_public.rabbitmq.publish_event", new_callable=AsyncMock), \
             patch("routers.webhooks_public.forward_event_to_lucroads") as mock_forward:
            for p in [
                _make_hotmart_payload("HP999C1", "Produto A", is_ob=False),
                _make_hotmart_payload("HP999C2", "Order Bump B", is_ob=True, parent_tx="HP999C1"),
            ]:
                req = MagicMock()
                req.method = "POST"
                req.headers = {"content-type": "application/json"}
                req.query_params = {}
                req.body = AsyncMock(return_value=json.dumps(p).encode("utf-8"))
                bg = BackgroundTasks()
                await handle_external_webhook("hotmart-no-lucroads", req, bg, db)
                forwarded_count += sum(1 for t in bg.tasks if t.func is mock_forward)

        assert forwarded_count == 0
    finally:
        db.close()
        engine.dispose()

