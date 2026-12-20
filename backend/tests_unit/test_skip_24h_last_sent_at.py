from datetime import datetime, timezone, timedelta

import models
from services.template_history_service import format_skip_24h_reason, get_last_template_sent_at


def test_format_skip_24h_reason_exibe_horario_brasilia():
    dt_utc = datetime(2026, 12, 19, 22, 30, 1, tzinfo=timezone.utc)
    msg = format_skip_24h_reason(dt_utc)
    assert msg == "Template já enviado nas últimas 24h (último envio em 19/12/2026 às 19:30:01)"
    assert format_skip_24h_reason(None) == "Template já enviado nas últimas 24h"


def test_get_last_template_sent_at_retorna_envio_mais_recente(db_session):
    client = models.Client(name="Empresa Skip 24h")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    trigger = models.ScheduledTrigger(
        client_id=client.id,
        template_name="mudanca_de_horario_dia_20",
        status="completed",
        scheduled_time=datetime.now(timezone.utc),
    )
    db_session.add(trigger)
    db_session.commit()
    db_session.refresh(trigger)

    sent_dt = datetime.now(timezone.utc) - timedelta(hours=5)
    db_session.add(
        models.MessageStatus(
            trigger_id=trigger.id,
            message_id="wamid_prev_1",
            phone_number="5585998259497",
            status="read",
            template_name="mudanca_de_horario_dia_20",
            timestamp=sent_dt,
        )
    )
    db_session.commit()

    found = get_last_template_sent_at(db_session, client.id, "5585998259497", "mudanca_de_horario_dia_20")
    assert found is not None
    assert abs((found - sent_dt).total_seconds()) < 2
    assert get_last_template_sent_at(db_session, client.id, "5511000000000", "mudanca_de_horario_dia_20") is None
