import os
import sys
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import database  # noqa: E402
import models  # noqa: E402
from services.bulk import process_bulk_send  # noqa: E402


def _make_memory_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    models.Base.metadata.create_all(bind=engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.mark.asyncio
async def test_bulk_send_nao_trava_quando_primeiro_e_meio_falham_na_meta():
    """
    Reproduz o bug de produção: 5 contatos em disparo real (não simulado),
    onde o 1º contato falha com 131026 e o 3º falha com erro genérico.
    Deve concluir normalmente sem NameError, mantendo variáveis isoladas por contato
    e enviando os demais 3 contatos.
    """
    SessionLocal = _make_memory_db()
    db = SessionLocal()
    try:
        db.add(models.Client(id=14, name="Cliente Produção"))
        trig = models.ScheduledTrigger(
            id=501,
            client_id=14,
            template_name="aviso_alunos_astrowake",
            status="queued",
            is_bulk=True,
            total_contacts=5,
        )
        db.add(trig)
        db.commit()

        contacts = [
            {"phone": "5511999990001", "name": "Contato Falha 1"},
            {"phone": "5511999990002", "name": "Contato OK 2"},
            {"phone": "5511999990003", "name": "Contato Falha 3"},
            {"phone": "5511999990004", "name": "Contato OK 4"},
            {"phone": "5511999990005", "name": "Contato OK 5"},
        ]

        async def fake_send_smart_message(_chatwoot, phone, *_args, **_kwargs):
            if phone.endswith("0001"):
                return {"error": True, "detail": "(#131026) Message undeliverable", "type": "TEMPLATE"}
            if phone.endswith("0003"):
                return {"error": True, "detail": "Erro genérico da Meta", "type": "TEMPLATE"}
            return {"result": {"messages": [{"id": f"wamid.ok_{phone}"}]}, "type": "TEMPLATE", "success": True}

        with (
            patch.object(database, "SessionLocal", SessionLocal),
            patch("services.bulk.send_smart_message", side_effect=fake_send_smart_message),
            patch("services.bulk.rabbitmq.publish_event", new_callable=AsyncMock),
            patch("services.bulk.resolve_template_body_with_sync", new_callable=AsyncMock, return_value=(None, {"quick_replies": [], "has_special_buttons": False})),
        ):
            await process_bulk_send(
                trigger_id=501,
                template_name="aviso_alunos_astrowake",
                contacts=contacts,
                delay=0,
                concurrency=5,
            )

        db_check = SessionLocal()
        try:
            trig_after = db_check.query(models.ScheduledTrigger).get(501)
            msgs = db_check.query(models.MessageStatus).filter_by(trigger_id=501).all()
            sent_msgs = [m for m in msgs if m.status == "sent"]
            failed_msgs = [m for m in msgs if m.status == "failed"]

            assert trig_after.status == "completed"
            assert len(sent_msgs) == 3
            assert len(failed_msgs) == 2

            # Contato 1 com 131026 deve ter ido para Blacklist do client_id=14
            blocked = db_check.query(models.BlockedContact).filter_by(client_id=14).all()
            assert any(b.phone.endswith("0001") for b in blocked)

            # Garantir que var1 de cada falha pertence ao próprio contato (não vazou do anterior)
            msg_fail_3 = next(m for m in failed_msgs if m.phone_number.endswith("0003"))
            assert msg_fail_3.var1 == "Contato Falha 3"
        finally:
            db_check.close()
    finally:
        db.close()


@pytest.mark.asyncio
async def test_scale_test_exercita_caminho_else_de_falhas_sincronas_sem_parar():
    """
    Valida que o Teste de Escala (SCALE_TEST) com STRESS_TEST_SYNC_ERROR_RATE=1.0
    cai no bloco else: do process_bulk_send, registra as falhas/retentativas sem travar
    e finaliza o disparo normalmente.
    """
    SessionLocal = _make_memory_db()
    db = SessionLocal()
    try:
        db.add(models.Client(id=15, name="Cliente Scale"))
        trig = models.ScheduledTrigger(
            id=502,
            client_id=15,
            template_name="teste_escala_tpl",
            product_name="SCALE_TEST",
            status="queued",
            is_bulk=True,
            total_contacts=3,
        )
        db.add(trig)
        db.commit()

        contacts = [
            {"phone": "5511988880001", "name": "Escala 1"},
            {"phone": "5511988880002", "name": "Escala 2"},
            {"phone": "5511988880003", "name": "Escala 3"},
        ]

        with (
            patch.dict(os.environ, {"STRESS_TEST_SYNC_ERROR_RATE": "1.0"}),
            patch.object(database, "SessionLocal", SessionLocal),
            patch("services.bulk.rabbitmq.publish_event", new_callable=AsyncMock),
            patch("services.bulk.resolve_template_body_with_sync", new_callable=AsyncMock, return_value=(None, {"quick_replies": [], "has_special_buttons": False})),
        ):
            await process_bulk_send(
                trigger_id=502,
                template_name="teste_escala_tpl",
                contacts=contacts,
                delay=0,
                concurrency=3,
            )

        db_check = SessionLocal()
        try:
            trig_after = db_check.query(models.ScheduledTrigger).get(502)
            msgs = db_check.query(models.MessageStatus).filter_by(trigger_id=502).all()
            assert trig_after.status == "completed"
            assert len(msgs) == 3
            assert all(m.status in ("failed", "retrying") for m in msgs)
        finally:
            db_check.close()
    finally:
        db.close()
