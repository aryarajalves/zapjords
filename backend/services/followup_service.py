# -*- coding: utf-8 -*-
"""
Serviço de Gestão e Execução de Follow-up em Disparos em Massa (ZapVoice).
Regras de Negócio:
1. Qualificação: Apenas contatos com entrega confirmada ('delivered' ou 'read') no disparo pai.
2. Descarte Automático: Contatos com falha no pai ou em lista de bloqueio são ignorados.
3. Critérios de Interrupção:
   - Clique em botão do template (interação ou bloqueio);
   - Presença de etiqueta de parada (stop_tags) na conversa (ChatConversation) ou no contato (WebhookLead);
   - Cancelamento manual (da etapa ou do contato específico).
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import or_

import models
from core.engine.business_hours import is_within_business_hours_generic, get_next_business_hour_start_generic
from core.logger import logger
from services.utils.phone_utils import normalize_phone

# Status em que uma etapa ainda não terminou (a próxima etapa precisa esperar)
UNFINISHED_STEP_STATUSES = ("queued", "pending", "processing", "paused")
PREVIOUS_STEP_WAIT_MINUTES = 10


def normalize_business_hours(raw: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Valida a config de horário comercial do follow-up. Retorna None se desligada ou inválida."""
    if not isinstance(raw, dict) or not raw.get("enabled"):
        return None
    start = str(raw.get("start") or "08:00")
    end = str(raw.get("end") or "18:00")
    try:
        sh, sm = (int(x) for x in start.split(":"))
        eh, em = (int(x) for x in end.split(":"))
    except (ValueError, TypeError):
        return None
    if not (0 <= sh <= 23 and 0 <= sm <= 59 and 0 <= eh <= 23 and 0 <= em <= 59) or (sh * 60 + sm) >= (eh * 60 + em):
        return None
    days = sorted({int(d) for d in (raw.get("days") or []) if str(d).isdigit() and 0 <= int(d) <= 6})
    if not days:
        return None
    return {"enabled": True, "start": f"{sh:02d}:{sm:02d}", "end": f"{eh:02d}:{em:02d}", "days": days}


def apply_business_hours(when: datetime, business_hours: Optional[Dict[str, Any]]) -> datetime:
    """Se `when` cair fora do horário comercial (horário de Brasília), empurra para a próxima abertura."""
    bh = normalize_business_hours(business_hours)
    if not bh or not when:
        return when
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    if is_within_business_hours_generic(when, bh["days"], bh["start"], bh["end"]):
        return when
    return get_next_business_hour_start_generic(when, bh["days"], bh["start"])


def previous_step_unfinished(db: Session, followup_trigger: models.ScheduledTrigger) -> bool:
    """True se a etapa anterior (N-1) da sequência ainda está na fila ou enviando."""
    step = followup_trigger.followup_step_number or 1
    if step <= 1 or not followup_trigger.parent_id:
        return False
    prev_step = db.query(models.ScheduledTrigger.status).filter(
        models.ScheduledTrigger.parent_id == followup_trigger.parent_id,
        models.ScheduledTrigger.is_followup == True,
        models.ScheduledTrigger.followup_step_number == step - 1,
    ).first()
    return bool(prev_step and (prev_step[0] or "").lower() in UNFINISHED_STEP_STATUSES)


def postpone_followup_step(followup_trigger: models.ScheduledTrigger, now_utc: datetime) -> datetime:
    """Adia a etapa (etapa anterior ainda rodando), respeitando o horário comercial salvo nela."""
    bh = (followup_trigger.processed_data or {}).get("business_hours")
    new_time = apply_business_hours(now_utc + timedelta(minutes=PREVIOUS_STEP_WAIT_MINUTES), bh)
    followup_trigger.scheduled_time = new_time
    followup_trigger.status = "queued"
    return new_time


def create_followup_triggers(
    db: Session,
    parent_trigger: models.ScheduledTrigger,
    followups_data: List[Dict[str, Any]],
    client_id: int
) -> List[models.ScheduledTrigger]:
    """
    Cria os agendamentos filhos de follow-up vinculados ao disparo pai.
    """
    if not followups_data:
        return []

    created_triggers = []
    base_time = parent_trigger.scheduled_time or datetime.now(timezone.utc)
    if base_time.tzinfo is None:
        base_time = base_time.replace(tzinfo=timezone.utc)

    for idx, fu in enumerate(followups_data, start=1):
        schedule_type = fu.get("schedule_type", "relative")
        relative_hours = fu.get("relative_delay_hours")
        
        if schedule_type == "relative":
            hours = int(relative_hours) if relative_hours is not None else 24
            fu_scheduled_time = base_time + timedelta(hours=hours)
        else:
            sched_str = fu.get("scheduled_time")
            if sched_str:
                try:
                    fu_scheduled_time = datetime.fromisoformat(str(sched_str).replace("Z", "+00:00"))
                except (ValueError, TypeError):
                    fu_scheduled_time = base_time + timedelta(hours=24)
            else:
                fu_scheduled_time = base_time + timedelta(hours=24)

        if fu_scheduled_time.tzinfo is None:
            fu_scheduled_time = fu_scheduled_time.replace(tzinfo=timezone.utc)

        business_hours = normalize_business_hours(fu.get("business_hours"))
        if business_hours:
            adjusted = apply_business_hours(fu_scheduled_time, business_hours)
            if adjusted != fu_scheduled_time:
                logger.info(
                    f"🕘 [FOLLOW-UP] Etapa #{idx} do disparo #{parent_trigger.id} caiu fora do horário comercial: "
                    f"{fu_scheduled_time.isoformat()} → {adjusted.isoformat()}"
                )
            fu_scheduled_time = adjusted

        template_name = fu.get("template_name")
        if not template_name:
            continue

        raw_stop_tags = fu.get("stop_tags") or []
        clean_stop_tags = [str(t).strip() for t in raw_stop_tags if str(t).strip()]

        fu_trigger = models.ScheduledTrigger(
            client_id=client_id,
            parent_id=parent_trigger.id,
            is_bulk=True,
            is_followup=True,
            followup_step_number=idx,
            template_name=template_name,
            template_language=fu.get("language") or parent_trigger.template_language or "pt_BR",
            template_components=fu.get("components"),
            button_actions=fu.get("button_actions"),
            stop_tags=clean_stop_tags,
            schedule_type=schedule_type,
            relative_delay_hours=int(relative_hours) if relative_hours is not None else None,
            scheduled_time=fu_scheduled_time,
            delay_seconds=parent_trigger.delay_seconds or 5,
            concurrency_limit=parent_trigger.concurrency_limit or 1,
            chatwoot_label=parent_trigger.chatwoot_label,
            contact_labels=parent_trigger.contact_labels,
            status="queued",
            contacts_list=[],
            total_contacts=0,
            processed_data={"business_hours": business_hours} if business_hours else {}
        )
        db.add(fu_trigger)
        created_triggers.append(fu_trigger)

    db.commit()
    for t in created_triggers:
        db.refresh(t)

    logger.info(f"✅ [FOLLOW-UP] Criados {len(created_triggers)} follow-ups vinculados ao disparo pai #{parent_trigger.id}")
    return created_triggers


def create_recurring_followups(
    db: Session,
    recurring_trigger: models.RecurringTrigger,
    execution_trigger: models.ScheduledTrigger,
) -> List[models.ScheduledTrigger]:
    """
    Recria as etapas de follow-up salvas na recorrência, vinculadas à execução atual.
    Etapas de data/hora fixa que já passaram são ignoradas (não fazem sentido em execuções futuras).
    """
    raw_followups = getattr(recurring_trigger, "followups", None) or []
    if not raw_followups:
        return []

    now_utc = datetime.now(timezone.utc)
    valid_followups = []
    for idx, fu in enumerate(raw_followups, start=1):
        if not isinstance(fu, dict) or not fu.get("template_name"):
            continue
        if fu.get("schedule_type") == "fixed":
            try:
                fixed_dt = datetime.fromisoformat(str(fu.get("scheduled_time")).replace("Z", "+00:00"))
                if fixed_dt.tzinfo is None:
                    fixed_dt = fixed_dt.replace(tzinfo=timezone.utc)
            except (ValueError, TypeError):
                fixed_dt = None
            if not fixed_dt or fixed_dt <= now_utc:
                logger.warning(
                    f"⚠️ [FOLLOW-UP RECORRENTE] Etapa #{idx} da recorrência #{recurring_trigger.id} ignorada: "
                    f"data fixa já passou ({fu.get('scheduled_time')})."
                )
                continue
        valid_followups.append(fu)

    if not valid_followups:
        return []

    logger.info(
        f"🔁 [FOLLOW-UP RECORRENTE] Criando {len(valid_followups)} etapa(s) para a execução #{execution_trigger.id} "
        f"da recorrência #{recurring_trigger.id}"
    )
    return create_followup_triggers(db, execution_trigger, valid_followups, recurring_trigger.client_id)


def _resolve_previous_step_trigger(
    db: Session,
    parent: models.ScheduledTrigger,
    followup_trigger: models.ScheduledTrigger,
) -> models.ScheduledTrigger:
    """
    Retorna o disparo cuja entrega qualifica esta etapa: a etapa anterior (N-1) da mesma sequência,
    ou o disparo pai quando esta é a etapa #1 ou a anterior foi cancelada por inteiro.
    """
    step = followup_trigger.followup_step_number or 1
    if step <= 1:
        return parent
    prev_step = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.parent_id == parent.id,
        models.ScheduledTrigger.is_followup == True,
        models.ScheduledTrigger.followup_step_number == step - 1,
    ).first()
    if not prev_step or (prev_step.status or "").lower() in ("cancelled", "canceled"):
        return parent
    return prev_step


def _contact_replied_after(db: Session, client_id: int, phone: str, since: Optional[datetime]) -> bool:
    """True se o contato mandou qualquer mensagem (texto, áudio, mídia, botão) no chat depois de `since`."""
    if not since:
        return False
    conv_ids = [cid for (cid,) in db.query(models.ChatConversation.id).filter(
        models.ChatConversation.client_id == client_id,
        models.ChatConversation.phone == phone
    ).all()]
    if not conv_ids:
        return False
    return db.query(models.ChatMessage.id).filter(
        models.ChatMessage.conversation_id.in_(conv_ids),
        models.ChatMessage.sender_type == "contact",
        models.ChatMessage.timestamp > since
    ).first() is not None


def cancel_followups_on_contact_reply(db: Session, client_id: int, phone: str) -> int:
    """
    O contato mandou uma mensagem: remove-o dos follow-ups pendentes de toda sequência
    cujo disparo (pai ou etapa) já foi enviado para ele. Sequências que ele não recebeu não mudam.
    """
    norm_phone = normalize_phone(phone)
    if not norm_phone or not client_id:
        return 0

    pending_fus = db.query(models.ScheduledTrigger.id, models.ScheduledTrigger.parent_id).filter(
        models.ScheduledTrigger.client_id == client_id,
        models.ScheduledTrigger.is_followup == True,
        models.ScheduledTrigger.status.in_(["queued", "pending"])
    ).all()
    root_ids = {parent_id for _, parent_id in pending_fus if parent_id}
    if not root_ids:
        return 0

    root_of = {rid: rid for rid in root_ids}
    for fu_id, fu_parent in db.query(models.ScheduledTrigger.id, models.ScheduledTrigger.parent_id).filter(
        models.ScheduledTrigger.parent_id.in_(root_ids)
    ).all():
        root_of[fu_id] = fu_parent

    suffix = norm_phone[-8:]
    hit_roots = set()
    for tid, ph in db.query(models.MessageStatus.trigger_id, models.MessageStatus.phone_number).filter(
        models.MessageStatus.trigger_id.in_(list(root_of.keys())),
        models.MessageStatus.phone_number.like(f"%{suffix}"),
        models.MessageStatus.status != "failed"
    ).all():
        if normalize_phone(ph) == norm_phone:
            hit_roots.add(root_of[tid])

    total = 0
    for root_id in hit_roots:
        total += cancel_contact_from_pending_followups(
            db, client_id, norm_phone, reason="respondeu", root_trigger_id=root_id
        )
    return total


def qualify_followup_contacts(db: Session, followup_trigger: models.ScheduledTrigger) -> List[Dict[str, Any]]:
    """
    Avalia os contatos do disparo pai e retorna apenas os contatos qualificados para receber o follow-up.
    Aplica filtros de entrega confirmada, lista de bloqueio, cliques em botões e etiquetas de parada.
    """
    parent = db.query(models.ScheduledTrigger).get(followup_trigger.parent_id)
    if not parent:
        logger.warning(f"⚠️ [FOLLOW-UP #{followup_trigger.id}] Disparo pai #{followup_trigger.parent_id} não encontrado.")
        return []

    # 1. Contatos que tiveram entrega confirmada na etapa anterior (pai para a etapa #1)
    source_trigger = _resolve_previous_step_trigger(db, parent, followup_trigger)
    delivered_statuses = db.query(models.MessageStatus).filter(
        models.MessageStatus.trigger_id == source_trigger.id,
        models.MessageStatus.status.in_(["delivered", "read"])
    ).all()

    if not delivered_statuses:
        logger.info(f"ℹ️ [FOLLOW-UP #{followup_trigger.id}] Nenhum contato entregue/lido na etapa anterior (disparo #{source_trigger.id}).")
        return []

    # Mapa de dados originais dos contatos do pai (para preservar variáveis dinâmicas)
    parent_contacts_map = {}
    if parent.contacts_list:
        for c in parent.contacts_list:
            p = normalize_phone(c.get("phone") or c.get("telefone") or "")
            if p:
                parent_contacts_map[p] = c

    # Horário em que o disparo pai foi enviado para cada contato (base da regra "respondeu depois")
    parent_sent_at = {}
    for ps_phone, ps_time in db.query(models.MessageStatus.phone_number, models.MessageStatus.timestamp).filter(
        models.MessageStatus.trigger_id == parent.id
    ).all():
        ps_norm = normalize_phone(ps_phone)
        if ps_norm and ps_time and (ps_norm not in parent_sent_at or ps_time < parent_sent_at[ps_norm]):
            parent_sent_at[ps_norm] = ps_time

    # 2. Blacklist do cliente
    blocked_phones = set()
    blocked_rows = db.query(models.BlockedContact.phone).filter(
        models.BlockedContact.client_id == followup_trigger.client_id
    ).all()
    for b in blocked_rows:
        bp = normalize_phone(b[0])
        if bp:
            blocked_phones.add(bp)

    # 3. Contatos que interagiram / clicaram em botão no disparo pai ou em follow-ups anteriores
    # Buscar triggers da mesma árvore (pai + outros follow-ups concluídos)
    related_trigger_ids = [parent.id]
    prev_fus = db.query(models.ScheduledTrigger.id).filter(
        models.ScheduledTrigger.parent_id == parent.id,
        models.ScheduledTrigger.id != followup_trigger.id
    ).all()
    for pf in prev_fus:
        related_trigger_ids.append(pf[0])

    interacted_phones = set()
    interacted_rows = db.query(models.MessageStatus.phone_number).filter(
        models.MessageStatus.trigger_id.in_(related_trigger_ids),
        models.MessageStatus.is_interaction == True
    ).all()
    for ir in interacted_rows:
        ip = normalize_phone(ir[0])
        if ip:
            interacted_phones.add(ip)

    # 4. Etiquetas de Parada (Stop Tags)
    stop_tags = [str(t).strip().lower() for t in (followup_trigger.stop_tags or []) if str(t).strip()]

    # 5. Lista de exclusão explícita do próprio follow-up
    exclusion_list = set()
    if followup_trigger.exclusion_list:
        for ex in followup_trigger.exclusion_list:
            exp = normalize_phone(ex)
            if exp:
                exclusion_list.add(exp)

    qualified_contacts = []
    seen_phones = set()

    for ms in delivered_statuses:
        phone = normalize_phone(ms.phone_number)
        if not phone or phone in seen_phones:
            continue
        seen_phones.add(phone)

        # Regra A: Descartar bloqueados
        if phone in blocked_phones:
            logger.info(f"🚫 [FOLLOW-UP #{followup_trigger.id}] {phone} descartado: na lista de bloqueio.")
            continue

        # Regra B: Descartar se foi excluído manualmente deste follow-up
        if phone in exclusion_list:
            logger.info(f"🚫 [FOLLOW-UP #{followup_trigger.id}] {phone} descartado: excluído manualmente do follow-up.")
            continue

        # Regra C: Descartar se clicou em botão do template
        if phone in interacted_phones:
            logger.info(f"🚫 [FOLLOW-UP #{followup_trigger.id}] {phone} cancelado: clicou em botão de template no disparo pai/anterior.")
            continue

        # Regra C2: Descartar se o contato mandou qualquer mensagem depois de receber o disparo
        if _contact_replied_after(db, followup_trigger.client_id, phone, parent_sent_at.get(phone) or parent.scheduled_time):
            logger.info(f"🚫 [FOLLOW-UP #{followup_trigger.id}] {phone} cancelado: respondeu depois do disparo.")
            continue

        # Regra D: Descartar se tiver Stop Tag
        if stop_tags:
            # D1: Na conversa do chat
            conv = db.query(models.ChatConversation).filter(
                models.ChatConversation.client_id == followup_trigger.client_id,
                models.ChatConversation.phone == phone
            ).first()
            if conv and conv.labels:
                if isinstance(conv.labels, list):
                    conv_labels = [str(l).strip().lower() for l in conv.labels]
                elif isinstance(conv.labels, str):
                    conv_labels = [str(l).strip().lower() for l in conv.labels.split(",") if str(l).strip()]
                else:
                    conv_labels = []
                if any(st in conv_labels for st in stop_tags):
                    logger.info(f"🚫 [FOLLOW-UP #{followup_trigger.id}] {phone} cancelado: possui etiqueta de parada no chat ({conv_labels}).")
                    continue

            # D2: No cadastro do lead
            lead = db.query(models.WebhookLead).filter(
                models.WebhookLead.client_id == followup_trigger.client_id,
                models.WebhookLead.phone == phone
            ).first()
            if lead and lead.tags:
                if isinstance(lead.tags, list):
                    lead_tags = [str(t).strip().lower() for t in lead.tags]
                elif isinstance(lead.tags, str):
                    lead_tags = [str(t).strip().lower() for t in lead.tags.split(",") if str(t).strip()]
                else:
                    lead_tags = []
                if any(st in lead_tags for st in stop_tags):
                    logger.info(f"🚫 [FOLLOW-UP #{followup_trigger.id}] {phone} cancelado: possui etiqueta de parada no lead ({lead_tags}).")
                    continue

        # Contato 100% qualificado!
        raw_base = parent_contacts_map.get(phone, {"phone": phone, "name": getattr(ms, "contact_name", None) or phone})
        base_contact = dict(raw_base) if isinstance(raw_base, dict) else {"phone": phone, "name": getattr(ms, "contact_name", None) or phone}
        base_contact["phone"] = phone
        # Não herdar components do template pai (pois o follow-up usa outro template com seus próprios parâmetros)
        if followup_trigger.template_components is not None:
            base_contact["components"] = followup_trigger.template_components
        else:
            base_contact.pop("components", None)
        qualified_contacts.append(base_contact)

    logger.info(f"🎯 [FOLLOW-UP #{followup_trigger.id}] Total qualificados: {len(qualified_contacts)} de {len(delivered_statuses)} entregues.")
    return qualified_contacts


def cancel_contact_from_pending_followups(
    db: Session,
    client_id: int,
    phone: str,
    reason: str = "interagiu_botao",
    root_trigger_id: Optional[int] = None,
    all_sequences: bool = False,
) -> int:
    """
    Remove um contato dos follow-ups pendentes.
    - Clique em botão: passe root_trigger_id (disparo pai) para afetar só a sequência daquele disparo.
    - Cancelamento manual do contato (Chat): passe all_sequences=True para afetar todas as sequências.
    Sem nenhum dos dois, nada é cancelado (não há como saber a sequência).
    """
    norm_phone = normalize_phone(phone)
    if not norm_phone or (not root_trigger_id and not all_sequences):
        return 0

    fu_query = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.client_id == client_id,
        models.ScheduledTrigger.is_followup == True,
        models.ScheduledTrigger.status.in_(["queued", "pending"])
    )
    if not all_sequences:
        fu_query = fu_query.filter(models.ScheduledTrigger.parent_id == root_trigger_id)
    pending_fus = fu_query.all()

    affected_count = 0
    for fu in pending_fus:
        cur_exclusions = list(fu.exclusion_list or [])
        if norm_phone not in cur_exclusions:
            cur_exclusions.append(norm_phone)
            fu.exclusion_list = cur_exclusions
            affected_count += 1
            logger.info(f"🚫 [FOLLOW-UP-AUTO-CANCEL] Contato {norm_phone} removido do Follow-up #{fu.id} (Motivo: {reason})")

    if affected_count > 0:
        db.commit()

    return affected_count
