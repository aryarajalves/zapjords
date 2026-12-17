from datetime import datetime, timezone

import pytest

from models import Client, ScheduledTrigger, MessageStatus
from services.triggers_service import reconcile_trigger_stats_logic


def _mk_client(db):
    client = Client(name="EarlyFailRaceClient")
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def _mk_bulk(db, client, status, total_contacts):
    trig = ScheduledTrigger(
        client_id=client.id,
        status=status,
        is_bulk=True,
        total_contacts=total_contacts,
        scheduled_time=datetime.now(timezone.utc),
    )
    db.add(trig)
    db.commit()
    db.refresh(trig)
    return trig


def _msg(db, trig, idx, status, reason=None):
    db.add(MessageStatus(
        trigger_id=trig.id,
        message_id=f"wamid_race_{trig.id}_{idx}",
        phone_number=f"55119990000{idx:02d}",
        status=status,
        failure_reason=reason,
        timestamp=datetime.now(timezone.utc),
    ))
    db.commit()


@pytest.mark.asyncio
async def test_bulk_em_andamento_nao_vira_failed_por_falha_precoce(db_session):
    """1ª resposta da Meta é falha e ainda há contatos pendentes: o disparo NÃO pode virar 'failed'."""
    client = _mk_client(db_session)
    trig = _mk_bulk(db_session, client, "processing", total_contacts=11)
    _msg(db_session, trig, 1, "failed", "Erro Meta 131026: Message undeliverable")
    for i in range(2, 11):
        _msg(db_session, trig, i, "sent")

    await reconcile_trigger_stats_logic(trig.id, client.id, db_session)
    db_session.refresh(trig)

    assert trig.status == "processing"


@pytest.mark.asyncio
async def test_bulk_failed_por_engano_com_envios_e_tudo_processado_vira_completed(db_session):
    """Disparo marcado 'failed' por engano, mas com envios e todos os contatos processados, é corrigido."""
    client = _mk_client(db_session)
    trig = _mk_bulk(db_session, client, "failed", total_contacts=3)
    _msg(db_session, trig, 1, "failed", "Erro Meta 130472: User's number is part of an experiment")
    _msg(db_session, trig, 2, "delivered")
    _msg(db_session, trig, 3, "delivered")

    await reconcile_trigger_stats_logic(trig.id, client.id, db_session)
    db_session.refresh(trig)

    assert trig.status == "completed"
    assert trig.total_failed == 1


@pytest.mark.asyncio
async def test_bulk_com_contato_restante_permanece_failed(db_session):
    """Se ainda restam contatos não processados, o status 'failed' é mantido (permite retomar)."""
    client = _mk_client(db_session)
    trig = _mk_bulk(db_session, client, "failed", total_contacts=11)
    _msg(db_session, trig, 1, "failed", "Erro Meta 131026: Message undeliverable")
    for i in range(2, 10):
        _msg(db_session, trig, i, "delivered")

    await reconcile_trigger_stats_logic(trig.id, client.id, db_session)
    db_session.refresh(trig)

    assert trig.status == "failed"


@pytest.mark.asyncio
async def test_bulk_todos_falharam_continua_failed(db_session):
    """Todos os contatos falharam e nenhum foi enviado: o disparo é 'failed'."""
    client = _mk_client(db_session)
    trig = _mk_bulk(db_session, client, "processing", total_contacts=2)
    _msg(db_session, trig, 1, "failed", "Erro Meta 131026: Message undeliverable")
    _msg(db_session, trig, 2, "failed", "Erro Meta 131026: Message undeliverable")

    await reconcile_trigger_stats_logic(trig.id, client.id, db_session)
    db_session.refresh(trig)

    assert trig.status == "failed"
