"""Etiquetas do contato no disparo só entram após entrega/leitura confirmada (decisão de 17/12/2026)."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import models


async def _run_deferred(status):
    from core.worker.handlers.whatsapp import handle_deferred_post_delivery

    trigger_mock = models.ScheduledTrigger(id=10, client_id=1, is_bulk=True, contact_labels=["Comprador"])
    msg_mock = models.MessageStatus(id=200, phone_number="5585999999999", contact_name="Lead Individual")
    db_mock = MagicMock()
    db_mock.query.return_value.get.side_effect = lambda uid: trigger_mock if uid == 10 else msg_mock

    with patch("core.worker.handlers.whatsapp.SessionLocal", return_value=db_mock), \
         patch("core.worker.handlers.whatsapp.ChatwootClient") as mock_cw_class, \
         patch("services.contact_label_service.apply_contact_labels_locally") as mock_local, \
         patch("asyncio.sleep", return_value=None):
        await handle_deferred_post_delivery(
            trigger_id=10, message_id=200, status=status, msg_id="wamid.1", phone="5585999999999"
        )
    return mock_local, mock_cw_class


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["delivered", "read"])
async def test_pos_entrega_aplica_etiquetas_so_no_contato_local(status):
    mock_local, mock_cw_class = await _run_deferred(status)

    mock_local.assert_called_once()
    kwargs = mock_local.call_args.kwargs
    assert kwargs["raw_labels"] == ["Comprador"]
    assert kwargs["client_id"] == 1
    assert kwargs["contact_name"] == "Lead Individual"
    mock_cw_class.return_value.add_label_to_contact.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["failed", "sent"])
async def test_sem_entrega_nao_aplica_etiquetas(status):
    mock_local, _ = await _run_deferred(status)

    mock_local.assert_not_called()
