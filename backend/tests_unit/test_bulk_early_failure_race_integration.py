"""
Teste de regressão: falha precoce (webhook assíncrono da Meta) em disparo em massa.

Cenário real (disparo #2077, 17/12/2026): 11 contatos, lotes de 10. Entre o 1º e o 2º lote chegou
um webhook 'failed' (131026) ANTES de qualquer 'delivered'. O handler marcava o disparo inteiro como
'failed', o loop encerrava silenciosamente e o 11º contato nunca era enviado.

Sem custo: Meta simulada (mock), webhook montado no teste, banco SQLite em memória.
"""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import models
from core.worker.handlers.whatsapp_status import handle_whatsapp_statuses
from database import Base
from services.bulk import process_bulk_send


class _NonClosingSession:
    def __init__(self, session):
        self._session = session

    def close(self):
        pass

    def __getattr__(self, name):
        return getattr(self._session, name)


@pytest.fixture
def race_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    yield session
    session.close()
    engine.dispose()


@pytest.mark.asyncio
async def test_webhook_failed_entre_lotes_nao_derruba_disparo_em_massa(race_db):
    session = race_db
    client = models.Client(name="Cliente Regressao Race", is_active=True)
    session.add(client)
    session.commit()

    contacts = [{"phone": f"551199900{i:04d}", "name": f"Contato {i}"} for i in range(1, 12)]  # 11 contatos
    trig = models.ScheduledTrigger(
        client_id=client.id,
        template_name="tpl_regressao",
        template_language="pt_BR",
        status="queued",
        is_bulk=True,
        contacts_list=contacts,
        total_contacts=len(contacts),
        delay_seconds=1,
        concurrency_limit=10,
    )
    session.add(trig)
    session.commit()

    attempted = []

    async def fake_send_smart_message(chatwoot, phone, trigger_id, tpl_name, lang, **kwargs):
        attempted.append(phone)
        return {"type": "TEMPLATE", "result": {"messages": [{"id": f"wamid.race_{phone}"}]}}

    wrapped_db = _NonClosingSession(session)
    injected = {"done": False}
    real_sleep_calls = []

    async def inject_failed_webhook_between_batches(seconds, *args, **kwargs):
        """Executado no intervalo entre lotes: chega o 1º webhook da Meta e é uma FALHA."""
        real_sleep_calls.append(seconds)
        if injected["done"]:
            return
        sent_msgs = session.query(models.MessageStatus).filter_by(trigger_id=trig.id).all()
        if len(sent_msgs) < 10:
            return
        injected["done"] = True
        victim = sent_msgs[0]
        payload = [{
            "id": victim.message_id,
            "status": "failed",
            "recipient_id": victim.phone_number,
            "errors": [{"code": 131026, "title": "Message undeliverable"}],
        }]
        with (
            patch("rabbitmq_client.rabbitmq", AsyncMock()),
            patch("core.worker.handlers.whatsapp_status.asyncio.sleep", AsyncMock()),
            patch("services.triggers_service.reconcile_trigger_stats_logic", new_callable=AsyncMock),
        ):
            await handle_whatsapp_statuses(wrapped_db, payload, {})

    with (
        patch("services.bulk.SessionLocal", return_value=wrapped_db),
        patch("services.bulk.ChatwootClient", return_value=MagicMock(simulate=False)),
        patch("services.bulk.resolve_template_body_with_sync", new_callable=AsyncMock, return_value=("Oi", {"quick_replies": [], "has_special_buttons": False})),
        patch("services.bulk.send_smart_message", side_effect=fake_send_smart_message),
        patch("services.bulk.rabbitmq.publish_event", new_callable=AsyncMock),
        patch("services.bulk.random.shuffle", side_effect=lambda x: None),
        patch("services.bulk.asyncio.sleep", side_effect=inject_failed_webhook_between_batches),
        patch("services.triggers_service.reconcile_trigger_stats_logic", new_callable=AsyncMock),
    ):
        await process_bulk_send(
            trigger_id=trig.id,
            template_name="tpl_regressao",
            contacts=contacts,
            delay=1,
            concurrency=10,
            db=wrapped_db,
        )

    session.refresh(trig)

    assert injected["done"] is True, "O webhook de falha precisava ser injetado entre os lotes"
    # Perda zero: os 11 contatos foram tentados (antes da correção, o 11º ficava para trás)
    assert len(set(attempted)) == 11
    assert trig.status != "failed"
    assert trig.status == "completed"
