import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

import models
from core.deps import get_current_user, get_db, get_validated_client_id
from core.logger import setup_logger
from schemas_domain.chat_auto_tag import ChatAutoTagRuleCreate, ChatAutoTagRuleUpdate
from services.chat_auto_tag_service import apply_rule_retroactively

logger = setup_logger("chat_auto_tag_rules")

router = APIRouter(prefix="/chat/auto-tag-rules", tags=["Chat Auto Tag Rules"])


def _serialize_rule(rule: models.ChatAutoTagRule, user_names: dict) -> dict:
    return {
        "id": rule.id,
        "client_id": rule.client_id,
        "name": rule.name,
        "keywords": rule.keywords or [],
        "match_type": rule.match_type or "contains",
        "trigger_scope": rule.trigger_scope or "any_message",
        "conversation_labels": rule.conversation_labels or [],
        "contact_tags": rule.contact_tags or [],
        "assign_user_id": rule.assign_user_id,
        "assign_user_name": user_names.get(rule.assign_user_id) if rule.assign_user_id else None,
        "assign_only_if_unassigned": bool(rule.assign_only_if_unassigned),
        "is_active": bool(rule.is_active),
        "triggered_count": int(rule.triggered_count or 0),
        "created_at": rule.created_at.isoformat() if rule.created_at else None,
        "updated_at": rule.updated_at.isoformat() if rule.updated_at else None,
    }


def _get_rule_or_404(db: Session, rule_id: int, client_id: int) -> models.ChatAutoTagRule:
    rule = (
        db.query(models.ChatAutoTagRule)
        .filter(models.ChatAutoTagRule.id == rule_id, models.ChatAutoTagRule.client_id == client_id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=404, detail="Regra de etiquetagem não encontrada.")
    return rule


def _validate_assignee(db: Session, assign_user_id: Optional[int]) -> Optional[str]:
    if not assign_user_id:
        return None
    user = db.query(models.User).filter(models.User.id == assign_user_id, models.User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=404, detail="Atendente selecionado não encontrado.")
    return user.full_name or user.email


def _validate_rule_actions(conversation_labels: list, contact_tags: list, assign_user_id: Optional[int], keywords: Optional[list] = None):
    if keywords is not None and not keywords:
        raise HTTPException(status_code=422, detail="Informe ao menos uma palavra ou frase gatilho.")
    for item in [*(conversation_labels or []), *(contact_tags or [])]:
        if len(item) > 25:
            raise HTTPException(status_code=422, detail=f"'{item}' excede o limite de 25 caracteres.")
    if not conversation_labels and not contact_tags and not assign_user_id:
        raise HTTPException(
            status_code=400,
            detail="Configure ao menos uma ação (marcador na conversa, etiqueta no contato ou atendente).",
        )


@router.get("", summary="Listar regras automáticas de etiquetagem do Chat (paginado)")
def list_auto_tag_rules(
    search: Optional[str] = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    query = db.query(models.ChatAutoTagRule).filter(models.ChatAutoTagRule.client_id == client_id)
    if search and search.strip():
        query = query.filter(models.ChatAutoTagRule.name.ilike(f"%{search.strip()}%"))

    total = int(query.count() or 0)
    total_pages = max(1, math.ceil(total / limit)) if total else 1
    rules = (
        query.order_by(models.ChatAutoTagRule.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    user_ids = {r.assign_user_id for r in rules if r.assign_user_id}
    user_names = {}
    if user_ids:
        users = db.query(models.User).filter(models.User.id.in_(list(user_ids))).all()
        user_names = {u.id: (u.full_name or u.email) for u in users}

    return {
        "items": [_serialize_rule(r, user_names) for r in rules],
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.post("", summary="Criar regra automática de etiquetagem")
def create_auto_tag_rule(
    payload: ChatAutoTagRuleCreate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _validate_rule_actions(payload.conversation_labels, payload.contact_tags, payload.assign_user_id, payload.keywords)
    assignee_name = _validate_assignee(db, payload.assign_user_id)

    rule = models.ChatAutoTagRule(
        client_id=client_id,
        name=payload.name,
        keywords=payload.keywords,
        match_type=payload.match_type,
        trigger_scope=payload.trigger_scope,
        conversation_labels=payload.conversation_labels,
        contact_tags=payload.contact_tags,
        assign_user_id=payload.assign_user_id,
        assign_only_if_unassigned=payload.assign_only_if_unassigned,
        is_active=payload.is_active,
        created_by_id=current_user.id,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    logger.info(f"➕ [AUTO_TAG] Regra '{rule.name}' criada (id={rule.id}, client_id={client_id})")
    return _serialize_rule(rule, {payload.assign_user_id: assignee_name} if assignee_name else {})


@router.put("/{rule_id}", summary="Atualizar regra automática de etiquetagem")
def update_auto_tag_rule(
    rule_id: int,
    payload: ChatAutoTagRuleUpdate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    rule = _get_rule_or_404(db, rule_id, client_id)

    if payload.name is not None:
        rule.name = payload.name
    if payload.keywords is not None:
        rule.keywords = payload.keywords
    if payload.match_type is not None:
        rule.match_type = payload.match_type
    if payload.trigger_scope is not None:
        rule.trigger_scope = payload.trigger_scope
    if payload.conversation_labels is not None:
        rule.conversation_labels = payload.conversation_labels
    if payload.contact_tags is not None:
        rule.contact_tags = payload.contact_tags

    if payload.clear_assign_user:
        rule.assign_user_id = None
    elif payload.assign_user_id is not None:
        _validate_assignee(db, payload.assign_user_id)
        rule.assign_user_id = payload.assign_user_id

    if payload.assign_only_if_unassigned is not None:
        rule.assign_only_if_unassigned = payload.assign_only_if_unassigned
    if payload.is_active is not None:
        rule.is_active = payload.is_active

    _validate_rule_actions(rule.conversation_labels or [], rule.contact_tags or [], rule.assign_user_id, rule.keywords or [])

    db.commit()
    db.refresh(rule)
    assignee_name = _validate_assignee(db, rule.assign_user_id)
    return _serialize_rule(rule, {rule.assign_user_id: assignee_name} if assignee_name else {})


@router.patch("/{rule_id}/toggle", summary="Ativar ou desativar regra automática")
def toggle_auto_tag_rule(
    rule_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    rule = _get_rule_or_404(db, rule_id, client_id)
    rule.is_active = not bool(rule.is_active)
    db.commit()
    db.refresh(rule)
    return {"id": rule.id, "is_active": rule.is_active}


@router.post("/{rule_id}/apply-retroactive", summary="Aplicar regra retroativamente nas conversas abertas")
def apply_auto_tag_rule_retroactive(
    rule_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    rule = _get_rule_or_404(db, rule_id, client_id)
    return apply_rule_retroactively(db, client_id, rule)


@router.delete("/{rule_id}", summary="Excluir regra automática de etiquetagem")
def delete_auto_tag_rule(
    rule_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    rule = _get_rule_or_404(db, rule_id, client_id)
    db.delete(rule)
    db.commit()
    logger.info(f"🗑️ [AUTO_TAG] Regra id={rule_id} excluída (client_id={client_id})")
    return {"status": "deleted", "id": rule_id}
