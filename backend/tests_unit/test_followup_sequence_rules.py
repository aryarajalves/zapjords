# -*- coding: utf-8 -*-
"""
Regras da sequência de follow-up corrigidas em 17/12/2026:
- clique em botão cancela só a sequência do disparo clicado (não outras campanhas);
- a etapa #N qualifica pela entrega da etapa #N-1 (não do disparo pai);
- disparo recorrente guarda follow-ups e recria a cada execução.
"""
from datetime import datetime, timezone, timedelta

import pytest

import models
from services.followup_service import (
    cancel_contact_from_pending_followups,
    create_recurring_followups,
    qualify_followup_contacts,
)

PHONE_A = "5511999990001"
PHONE_B = "5511999990002"


@pytest.fixture
def client(db_session):
    cl = models.Client(id=1, name="Cliente Sequência")
    db_session.add(cl)
    db_session.commit()
    return cl


def _trigger(db, **kw):
    base = dict(client_id=1, is_bulk=True, status="completed",
                scheduled_time=datetime.now(timezone.utc), exclusion_list=[])
    base.update(kw)
    t = models.ScheduledTrigger(**base)
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


def _status(db, trigger_id, phone, status, wamid):
    db.add(models.MessageStatus(message_id=wamid, trigger_id=trigger_id,
                                phone_number=phone, status=status))
    db.commit()


def test_clique_cancela_so_a_sequencia_do_disparo(db_session, client):
    pai_1 = _trigger(db_session, template_name="campanha_1")
    pai_2 = _trigger(db_session, template_name="campanha_2")
    fu_1 = _trigger(db_session, parent_id=pai_1.id, is_followup=True, status="queued")
    fu_2 = _trigger(db_session, parent_id=pai_2.id, is_followup=True, status="queued")

    count = cancel_contact_from_pending_followups(
        db_session, client_id=1, phone=PHONE_A, root_trigger_id=pai_1.id
    )

    assert count == 1
    assert PHONE_A in fu_1.exclusion_list
    assert PHONE_A not in (fu_2.exclusion_list or [])


def test_sem_raiz_nao_cancela_nada(db_session, client):
    pai = _trigger(db_session)
    fu = _trigger(db_session, parent_id=pai.id, is_followup=True, status="queued")

    assert cancel_contact_from_pending_followups(db_session, client_id=1, phone=PHONE_A) == 0
    assert PHONE_A not in (fu.exclusion_list or [])


def test_cancelamento_manual_afeta_todas_as_sequencias(db_session, client):
    pai_1 = _trigger(db_session)
    pai_2 = _trigger(db_session)
    _trigger(db_session, parent_id=pai_1.id, is_followup=True, status="queued")
    _trigger(db_session, parent_id=pai_2.id, is_followup=True, status="queued")

    count = cancel_contact_from_pending_followups(
        db_session, client_id=1, phone=PHONE_A, all_sequences=True
    )
    assert count == 2


def test_etapa_2_qualifica_pela_entrega_da_etapa_1(db_session, client):
    contacts = [{"phone": PHONE_A, "name": "A"}, {"phone": PHONE_B, "name": "B"}]
    pai = _trigger(db_session, contacts_list=contacts)
    _status(db_session, pai.id, PHONE_A, "delivered", "w_pai_a")
    _status(db_session, pai.id, PHONE_B, "read", "w_pai_b")

    fu_1 = _trigger(db_session, parent_id=pai.id, is_followup=True, followup_step_number=1)
    _status(db_session, fu_1.id, PHONE_A, "delivered", "w_fu1_a")
    _status(db_session, fu_1.id, PHONE_B, "failed", "w_fu1_b")

    fu_2 = _trigger(db_session, parent_id=pai.id, is_followup=True,
                    followup_step_number=2, status="queued")

    phones = [c["phone"] for c in qualify_followup_contacts(db_session, fu_2)]
    assert phones == [PHONE_A]


def test_etapa_2_usa_pai_quando_etapa_1_foi_cancelada(db_session, client):
    pai = _trigger(db_session, contacts_list=[{"phone": PHONE_A}])
    _status(db_session, pai.id, PHONE_A, "delivered", "w_pai_a2")
    _trigger(db_session, parent_id=pai.id, is_followup=True,
             followup_step_number=1, status="cancelled")
    fu_2 = _trigger(db_session, parent_id=pai.id, is_followup=True,
                    followup_step_number=2, status="queued")

    phones = [c["phone"] for c in qualify_followup_contacts(db_session, fu_2)]
    assert phones == [PHONE_A]


def test_recorrencia_recria_followups_e_ignora_data_fixa_passada(db_session, client):
    passado = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    futuro = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    rt = models.RecurringTrigger(
        client_id=1, frequency="weekly", template_name="principal",
        followups=[
            {"template_name": "fu_relativo", "schedule_type": "relative",
             "relative_delay_hours": 24, "stop_tags": ["comprou"]},
            {"template_name": "fu_fixo_passado", "schedule_type": "fixed", "scheduled_time": passado},
            {"template_name": "fu_fixo_futuro", "schedule_type": "fixed", "scheduled_time": futuro},
        ],
    )
    db_session.add(rt)
    db_session.commit()
    execucao = _trigger(db_session, status="queued", is_recurring=True, recurring_trigger_id=rt.id)

    fus = create_recurring_followups(db_session, rt, execucao)

    assert [f.template_name for f in fus] == ["fu_relativo", "fu_fixo_futuro"]
    assert all(f.parent_id == execucao.id and f.is_followup for f in fus)
    assert fus[0].stop_tags == ["comprou"]


def test_recorrencia_sem_followups_nao_cria_nada(db_session, client):
    rt = models.RecurringTrigger(client_id=1, frequency="weekly", template_name="x")
    db_session.add(rt)
    db_session.commit()
    execucao = _trigger(db_session, status="queued")
    assert create_recurring_followups(db_session, rt, execucao) == []


@pytest.mark.asyncio
async def test_scheduler_recorrente_grava_total_e_cria_followups(db_session, client):
    from services.scheduler import process_recurring_triggers

    now = datetime.now(timezone.utc)
    rt = models.RecurringTrigger(
        client_id=1, frequency="weekly", scheduled_time="12:00", is_active=True,
        template_name="principal", next_run_at=now - timedelta(minutes=5),
        contacts_list=[{"phone": PHONE_A, "name": "A"}, {"phone": PHONE_B, "name": "B"}],
        followups=[{"template_name": "fu_1", "schedule_type": "relative", "relative_delay_hours": 24}],
    )
    db_session.add(rt)
    db_session.commit()

    await process_recurring_triggers(db_session, now)

    execucao = db_session.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.recurring_trigger_id == rt.id
    ).one()
    assert execucao.total_contacts == 2
    fus = db_session.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.parent_id == execucao.id
    ).all()
    assert [f.template_name for f in fus] == ["fu_1"]
    assert fus[0].is_followup is True


def _conversa_com_mensagem(db, phone, quando):
    conv = models.ChatConversation(client_id=1, phone=phone)
    db.add(conv)
    db.commit()
    db.add(models.ChatMessage(conversation_id=conv.id, sender_type="contact",
                              message_type="text", content="oi", timestamp=quando))
    db.commit()


def test_resposta_do_contato_cancela_followups_da_sequencia_recebida(db_session, client):
    from services.followup_service import cancel_followups_on_contact_reply

    pai_recebido = _trigger(db_session)
    pai_outro = _trigger(db_session)
    _status(db_session, pai_recebido.id, PHONE_A, "delivered", "w_resp_1")
    fu_recebido = _trigger(db_session, parent_id=pai_recebido.id, is_followup=True, status="queued")
    fu_outro = _trigger(db_session, parent_id=pai_outro.id, is_followup=True, status="queued")

    assert cancel_followups_on_contact_reply(db_session, 1, PHONE_A) == 1
    assert PHONE_A in fu_recebido.exclusion_list
    assert PHONE_A not in (fu_outro.exclusion_list or [])


def test_qualificacao_descarta_quem_respondeu_depois_do_disparo(db_session, client):
    agora = datetime.now(timezone.utc)
    pai = _trigger(db_session, contacts_list=[{"phone": PHONE_A}, {"phone": PHONE_B}])
    db_session.add_all([
        models.MessageStatus(message_id="w_q_a", trigger_id=pai.id, phone_number=PHONE_A,
                             status="read", timestamp=agora - timedelta(hours=2)),
        models.MessageStatus(message_id="w_q_b", trigger_id=pai.id, phone_number=PHONE_B,
                             status="read", timestamp=agora - timedelta(hours=2)),
    ])
    db_session.commit()
    _conversa_com_mensagem(db_session, PHONE_A, agora - timedelta(hours=1))   # respondeu depois
    _conversa_com_mensagem(db_session, PHONE_B, agora - timedelta(hours=5))   # falou só antes
    fu = _trigger(db_session, parent_id=pai.id, is_followup=True, followup_step_number=1, status="queued")

    phones = [c["phone"] for c in qualify_followup_contacts(db_session, fu)]
    assert phones == [PHONE_B]


# --- Horário comercial e espera pela etapa anterior (17/12/2026) ---
from services.followup_service import (  # noqa: E402
    apply_business_hours,
    create_followup_triggers,
    normalize_business_hours,
    postpone_followup_step,
    previous_step_unfinished,
)

BH_SEMANA = {"enabled": True, "start": "09:00", "end": "18:00", "days": [0, 1, 2, 3, 4]}


def _utc_from_brt(y, mo, d, h, mi=0):
    # Brasília = UTC-3 (sem horário de verão)
    return datetime(y, mo, d, h + 3, mi, tzinfo=timezone.utc) if h + 3 < 24 else \
        datetime(y, mo, d, h, mi, tzinfo=timezone.utc) + timedelta(hours=3)


def test_normalize_business_hours_rejeita_config_invalida():
    assert normalize_business_hours(None) is None
    assert normalize_business_hours({"enabled": False}) is None
    assert normalize_business_hours({"enabled": True, "start": "18:00", "end": "09:00", "days": [0]}) is None
    assert normalize_business_hours({"enabled": True, "start": "09:00", "end": "18:00", "days": []}) is None
    assert normalize_business_hours(BH_SEMANA)["days"] == [0, 1, 2, 3, 4]


def test_dentro_do_horario_nao_muda():
    quarta_10h = _utc_from_brt(2026, 12, 16, 10)
    assert apply_business_hours(quarta_10h, BH_SEMANA) == quarta_10h


def test_depois_do_fim_vai_para_abertura_do_dia_seguinte():
    quarta_20h = _utc_from_brt(2026, 12, 16, 20)
    assert apply_business_hours(quarta_20h, BH_SEMANA) == _utc_from_brt(2026, 12, 17, 9)


def test_antes_da_abertura_espera_no_mesmo_dia():
    quinta_7h = _utc_from_brt(2026, 12, 17, 7)
    assert apply_business_hours(quinta_7h, BH_SEMANA) == _utc_from_brt(2026, 12, 17, 9)


def test_sexta_a_noite_pula_fim_de_semana():
    sexta_19h = _utc_from_brt(2026, 12, 18, 19)
    assert apply_business_hours(sexta_19h, BH_SEMANA) == _utc_from_brt(2026, 12, 21, 9)


def test_criacao_da_etapa_aplica_horario_comercial(db_session, client):
    pai = _trigger(db_session, scheduled_time=_utc_from_brt(2026, 12, 16, 20))  # quarta 20h
    fus = create_followup_triggers(db_session, pai, [
        {"template_name": "fu_1", "schedule_type": "relative", "relative_delay_hours": 24, "business_hours": BH_SEMANA}
    ], client_id=1)
    quando = fus[0].scheduled_time if fus[0].scheduled_time.tzinfo else fus[0].scheduled_time.replace(tzinfo=timezone.utc)
    assert quando == _utc_from_brt(2026, 12, 18, 9)  # quinta 20h → sexta 9h
    assert fus[0].processed_data["business_hours"]["start"] == "09:00"


def test_etapa_2_espera_enquanto_etapa_1_esta_enviando(db_session, client):
    pai = _trigger(db_session)
    _trigger(db_session, parent_id=pai.id, is_followup=True, followup_step_number=1, status="processing")
    fu_2 = _trigger(db_session, parent_id=pai.id, is_followup=True, followup_step_number=2, status="processing",
                    processed_data={"business_hours": BH_SEMANA})

    assert previous_step_unfinished(db_session, fu_2) is True
    agora = _utc_from_brt(2026, 12, 16, 17, 55)  # quarta 17:55 → +10 min cai fora do horário
    novo = postpone_followup_step(fu_2, agora)
    assert fu_2.status == "queued"
    assert novo == _utc_from_brt(2026, 12, 17, 9)


def test_etapa_2_nao_espera_se_etapa_1_terminou(db_session, client):
    pai = _trigger(db_session)
    _trigger(db_session, parent_id=pai.id, is_followup=True, followup_step_number=1, status="completed")
    fu_2 = _trigger(db_session, parent_id=pai.id, is_followup=True, followup_step_number=2, status="queued")
    assert previous_step_unfinished(db_session, fu_2) is False
