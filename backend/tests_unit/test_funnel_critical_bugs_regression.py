from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import models
from core.engine.graph_executor import execute_graph_funnel
from core.engine.nodes.wait_event import handle_wait_event_node


@pytest.mark.asyncio
async def test_wait_event_nao_confunde_conversao_de_outro_contato(db_session):
    """
    Regressão: wait_event.py calculava clean_phone mas não filtrava por telefone.
    Conversão de OUTRO lead (5511888888888) não pode disparar 'realizado' para 5511999999999.
    """
    client = models.Client(name="Empresa Teste")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    funnel = models.Funnel(client_id=client.id, name="Funil Wait", steps={"nodes": [], "edges": []})
    db_session.add(funnel)
    db_session.commit()
    db_session.refresh(funnel)

    integ = models.WebhookIntegration(client_id=client.id, name="Hotmart", platform="hotmart", custom_slug="slug-wait-test")
    db_session.add(integ)
    db_session.commit()
    db_session.refresh(integ)

    created = datetime.now(timezone.utc) - timedelta(minutes=5)
    trigger = models.ScheduledTrigger(
        client_id=client.id,
        funnel_id=funnel.id,
        status="processing",
        contact_phone="5511999999999",
        contact_name="Maria",
        scheduled_time=created,
        created_at=created,
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    # Conversão pertence a OUTRO contato
    other_history = models.WebhookHistory(
        integration_id=integ.id,
        event_type="compra_aprovada",
        status="processed",
        processed_data={"phone": "5511888888888", "name": "Outro Lead"},
        payload={"phone": "5511888888888"},
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(other_history)
    db_session.commit()

    node = {
        "id": "wait-1",
        "type": "waitEventNode",
        "data": {"eventType": "compra_aprovada", "waitValue": 2, "waitUnit": "hours"},
    }

    res = await handle_wait_event_node(db_session, trigger, node, chatwoot=None, contact_phone="5511999999999")
    assert res == "stop"
    assert trigger.status == "suspended"


@pytest.mark.asyncio
async def test_wait_event_reconhece_conversao_do_mesmo_contato(db_session):
    """Conversão do MESMO contato (com ou sem DDI 55) deve retornar 'realizado'."""
    client = models.Client(name="Empresa Teste 2")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    funnel = models.Funnel(client_id=client.id, name="Funil Wait 2", steps={"nodes": [], "edges": []})
    db_session.add(funnel)
    db_session.commit()
    db_session.refresh(funnel)

    integ = models.WebhookIntegration(client_id=client.id, name="Kiwify", platform="kiwify", custom_slug="slug-wait-test-2")
    db_session.add(integ)
    db_session.commit()
    db_session.refresh(integ)

    created = datetime.now(timezone.utc) - timedelta(minutes=5)
    trigger = models.ScheduledTrigger(
        client_id=client.id,
        funnel_id=funnel.id,
        status="processing",
        contact_phone="5511999999999",
        contact_name="Maria",
        scheduled_time=created,
        created_at=created,
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    own_history = models.WebhookHistory(
        integration_id=integ.id,
        event_type="compra_aprovada",
        status="processed",
        processed_data={"customer_phone": "(11) 99999-9999", "name": "Maria"},
        payload={},
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(own_history)
    db_session.commit()

    node = {
        "id": "wait-2",
        "type": "waitEventNode",
        "data": {"eventType": "compra_aprovada", "waitValue": 2, "waitUnit": "hours"},
    }

    res = await handle_wait_event_node(db_session, trigger, node, chatwoot=None, contact_phone="5511999999999")
    assert res == "realizado"


@pytest.mark.asyncio
async def test_graph_executor_para_quando_input_data_retorna_dict_stop(db_session):
    """
    Regressão: handle_input_data_node retorna {'status': 'stop', 'conversation_id': ...},
    mas graph_executor comparava `if res == 'stop':` (sempre False para dict) e
    sobrescrevia trigger.status de 'suspended' para 'completed'.
    """
    client = models.Client(name="Empresa Input")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    graph = {
        "nodes": [
            {
                "id": "input-1",
                "type": "inputDataNode",
                "data": {"question": "", "timeoutValue": 2, "timeoutUnit": "hours"},
            }
        ],
        "edges": [],
    }
    funnel = models.Funnel(client_id=client.id, name="Funil Input", steps=graph)
    db_session.add(funnel)
    db_session.commit()
    db_session.refresh(funnel)

    trigger = models.ScheduledTrigger(
        client_id=client.id,
        funnel_id=funnel.id,
        current_node_id="input-1",
        status="processing",
        contact_phone="5511999999999",
        contact_name="João",
        scheduled_time=datetime.now(timezone.utc),
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    await execute_graph_funnel(
        trigger=trigger,
        graph_data=graph,
        chatwoot=MagicMock(),
        conversation_id=42,
        contact_phone="5511999999999",
        db=db_session,
        apply_vars_func=lambda s: s,
    )

    db_session.refresh(trigger)
    assert trigger.status == "suspended"
    assert trigger.current_node_id == "input-1"


@pytest.mark.asyncio
async def test_graph_executor_aborta_quando_input_data_retorna_dict_abort(db_session):
    client = models.Client(name="Empresa Input Abort")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    graph = {
        "nodes": [
            {"id": "input-2", "type": "inputDataNode", "data": {"question": "Qual seu nome?"}},
            {"id": "next-1", "type": "messageNode", "data": {"content": "Não deveria rodar"}},
        ],
        "edges": [{"source": "input-2", "target": "next-1"}],
    }
    funnel = models.Funnel(client_id=client.id, name="Funil Abort", steps=graph)
    db_session.add(funnel)
    db_session.commit()
    db_session.refresh(funnel)

    trigger = models.ScheduledTrigger(
        client_id=client.id,
        funnel_id=funnel.id,
        current_node_id="input-2",
        status="processing",
        contact_phone="5511999999999",
        contact_name="João",
        scheduled_time=datetime.now(timezone.utc),
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    with patch(
        "core.engine.graph_executor.handle_input_data_node",
        new_callable=AsyncMock,
        return_value={"status": "abort", "conversation_id": 99},
    ):
        await execute_graph_funnel(
            trigger=trigger,
            graph_data=graph,
            chatwoot=MagicMock(),
            conversation_id=42,
            contact_phone="5511999999999",
            db=db_session,
            apply_vars_func=lambda s: s,
        )

    db_session.refresh(trigger)
    assert trigger.status != "completed"
    assert trigger.current_node_id == "input-2"
