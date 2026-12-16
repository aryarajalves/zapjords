"""
Verificações antes de excluir funis: devolve o motivo claro quando a exclusão
não é permitida (funil fixado, usado em outro funil, automação do Instagram,
disparos em andamento) e desvincula o histórico que pode ficar sem o funil.
"""

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

import models
from core.logger import logger

# Status de disparo que ainda vão executar o funil
ACTIVE_TRIGGER_STATUSES = ("pending", "queued", "processing", "running")
MAX_NAMES = 3


def _names_list(names):
    names = [n for n in names if n]
    shown = ", ".join(f'"{n}"' for n in names[:MAX_NAMES])
    extra = len(names) - MAX_NAMES
    return f"{shown} e mais {extra}" if extra > 0 else shown


def _iter_nodes(steps):
    if isinstance(steps, dict):
        return steps.get("nodes") or []
    if isinstance(steps, list):
        return steps
    return []


def _funnels_linking_to(db: Session, client_id: int, funnel_ids: set):
    """Funis (fora da lista) com nó 'Direcionar para outro funil' apontando para algum dos funis."""
    others = db.query(models.Funnel.id, models.Funnel.name, models.Funnel.steps).filter(
        models.Funnel.client_id == client_id,
        ~models.Funnel.id.in_(funnel_ids),
    ).all()
    names = []
    for _id, name, steps in others:
        for node in _iter_nodes(steps):
            target = (node.get("data") or {}).get("funnelId") if isinstance(node, dict) else None
            try:
                if target is not None and int(target) in funnel_ids:
                    names.append(name)
                    break
            except (TypeError, ValueError):
                continue
    return names


def check_funnels_deletable(db: Session, funnels: list, client_id: int):
    """Levanta HTTPException com o motivo se algum funil não puder ser excluído."""
    single = len(funnels) == 1
    funnel_ids = {f.id for f in funnels}

    pinned = [f.name for f in funnels if f.is_pinned]
    if pinned:
        msg = ("Este funil está fixado. Desafixe o funil antes de excluir."
               if single else
               f"Desafixe antes de excluir: {_names_list(pinned)}.")
        raise HTTPException(status_code=400, detail=msg)

    linking = _funnels_linking_to(db, client_id, funnel_ids)
    if linking:
        raise HTTPException(
            status_code=409,
            detail=(f"Este funil está em uso nos funis: {_names_list(linking)} (bloco 'Direcionar para outro funil'). "
                    "Remova esse bloco antes de excluir."),
        )

    insta = [a.name for a in db.query(models.InstagramAutomation.name).filter(
        models.InstagramAutomation.client_id == client_id,
        models.InstagramAutomation.funnel_id.in_(funnel_ids),
    ).all()]
    if insta:
        raise HTTPException(
            status_code=409,
            detail=f"Este funil está em uso nas automações do Instagram: {_names_list(insta)}. Troque o funil delas antes de excluir.",
        )

    active = db.query(models.ScheduledTrigger.id).filter(
        models.ScheduledTrigger.client_id == client_id,
        models.ScheduledTrigger.status.in_(ACTIVE_TRIGGER_STATUSES),
        or_(
            models.ScheduledTrigger.funnel_id.in_(funnel_ids),
            models.ScheduledTrigger.interaction_funnel_id.in_(funnel_ids),
            models.ScheduledTrigger.block_funnel_id.in_(funnel_ids),
        ),
    ).count()
    if active:
        raise HTTPException(
            status_code=409,
            detail=f"Este funil tem {active} disparo(s) em andamento. Aguarde terminar ou cancele os disparos antes de excluir.",
        )


def detach_funnel_history(db: Session, funnel_ids: list):
    """Desvincula do funil o histórico (disparos, mapeamentos, recorrentes) e apaga webhooks do funil."""
    for col in (models.ScheduledTrigger.funnel_id,
                models.ScheduledTrigger.interaction_funnel_id,
                models.ScheduledTrigger.block_funnel_id):
        db.query(models.ScheduledTrigger).filter(col.in_(funnel_ids)).update(
            {col: None}, synchronize_session=False)

    db.query(models.WebhookEventMapping).filter(
        models.WebhookEventMapping.funnel_id.in_(funnel_ids)
    ).update({models.WebhookEventMapping.funnel_id: None}, synchronize_session=False)

    db.query(models.RecurringTrigger).filter(
        models.RecurringTrigger.funnel_id.in_(funnel_ids)
    ).update({models.RecurringTrigger.funnel_id: None}, synchronize_session=False)

    # Webhooks não existem sem o funil: apaga eventos primeiro (FK) e depois a config
    webhook_ids = [w[0] for w in db.query(models.WebhookConfig.id).filter(
        models.WebhookConfig.funnel_id.in_(funnel_ids)).all()]
    if webhook_ids:
        db.query(models.WebhookEvent).filter(
            models.WebhookEvent.webhook_id.in_(webhook_ids)
        ).delete(synchronize_session=False)
    db.query(models.WebhookConfig).filter(
        models.WebhookConfig.funnel_id.in_(funnel_ids)
    ).delete(synchronize_session=False)


def integrity_error_detail(error: Exception, funnel_ids: list) -> str:
    """Mensagem para FK não prevista (o funil ainda é referenciado em outra tabela)."""
    logger.error(f"❌ Exclusão de funil(s) {funnel_ids} bloqueada por vínculo no banco: {error}")
    return ("Não foi possível excluir: o funil ainda está vinculado a outros registros do sistema. "
            "Arquive o funil ou fale com o suporte.")
