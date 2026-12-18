import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import models
from core.worker.handlers.whatsapp_status import handle_deferred_post_delivery, handle_whatsapp_statuses

@pytest.mark.asyncio
async def test_handle_whatsapp_statuses_failed_cleanup_no_unbound_local_error(db_session):
    """Valida se status failed da Meta não causa UnboundLocalError com or_ na limpeza do histórico."""
    # Cria trigger e message_status reais na sessão de teste
    trigger = models.ScheduledTrigger(
        client_id=1,
        contact_phone="5559897347259",
        template_name="test_tpl",
        status="processing"
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    msg_record = models.MessageStatus(
        trigger_id=trigger.id,
        message_id="test_failed_msg_id",
        phone_number="5559897347259",
        status="sent",
        message_type="TEMPLATE",
        template_name="test_tpl"
    )
    db_session.add(msg_record)

    # Cria histórico no ContactTemplateHistory para simular limpeza
    hist = models.ContactTemplateHistory(
        client_id=1,
        phone="5559897347259",
        template_name="test_tpl"
    )
    db_session.add(hist)
    db_session.commit()

    statuses = [{
        "id": "wamid.test_failed_msg_id",
        "status": "failed",
        "recipient_id": "5559897347259",
        "errors": [{"code": 131026, "title": "Message undeliverable"}]
    }]

    # Deve executar perfeitamente sem levantar UnboundLocalError
    await handle_whatsapp_statuses(db_session, statuses, value={})
    db_session.refresh(msg_record)
    assert msg_record.status == "failed"
    assert "Message undeliverable" in msg_record.failure_reason

    # Valida que o histórico de 24h foi deletado após a falha
    remaining_hist = db_session.query(models.ContactTemplateHistory).filter(
        models.ContactTemplateHistory.template_name == "test_tpl",
        models.ContactTemplateHistory.phone == "5559897347259"
    ).first()
    assert remaining_hist is None
