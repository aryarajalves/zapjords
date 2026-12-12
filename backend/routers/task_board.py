from datetime import datetime, timezone
import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

import models
from core.deps import get_current_user, get_db, get_validated_client_id
from core.logger import setup_logger
from schemas_domain.task_board import (
    TaskCardCreate,
    TaskCardMovePayload,
    TaskCardTimerPayload,
    TaskCardUpdate,
    TaskColumnCreate,
    TaskColumnReorderPayload,
    TaskColumnUpdate,
    TaskCommentCreate,
    TaskToolCreate,
    TaskToolUpdate,
)

logger = setup_logger("task_board")

router = APIRouter(prefix="/task-board", tags=["Task Board"])

DEFAULT_COLUMNS = [
    ("O que falta fazer", "blue", 0),
    ("Fazendo", "amber", 1),
    ("Analisando Bugs", "rose", 2),
    ("Feito", "emerald", 3),
]


def _ensure_default_columns(db: Session, client_id: int) -> list:
    """Garante que o cliente possua as 4 colunas padrão do Quadro de Tarefas."""
    existing = (
        db.query(models.TaskBoardColumn)
        .filter(models.TaskBoardColumn.client_id == client_id)
        .order_by(models.TaskBoardColumn.order.asc(), models.TaskBoardColumn.id.asc())
        .all()
    )
    if existing:
        return existing

    created = []
    for name, color, order in DEFAULT_COLUMNS:
        col = models.TaskBoardColumn(
            client_id=client_id,
            name=name,
            color=color,
            order=order,
        )
        db.add(col)
        created.append(col)
    db.commit()
    for col in created:
        db.refresh(col)
    logger.info(f"📋 [TASK_BOARD] 4 colunas padrão criadas para client_id={client_id}")
    return created


def _normalize_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _compute_elapsed_seconds(card: models.TaskBoardCard, now: Optional[datetime] = None) -> int:
    base = int(card.tracked_seconds or 0)
    started = _normalize_utc(card.timer_started_at)
    if started is None:
        return base
    ref = now or datetime.now(timezone.utc)
    delta = int((ref - started).total_seconds())
    return base + max(0, delta)


DONE_COLUMN_NAMES = {
    "feito",
    "feitos",
    "concluido",
    "concluído",
    "concluidos",
    "concluídos",
    "finalizado",
    "finalizados",
    "done",
}


def _is_done_column(column: Optional[models.TaskBoardColumn]) -> bool:
    if not column or not column.name:
        return False
    return column.name.strip().lower() in DONE_COLUMN_NAMES


def _pause_timer_if_running(card: models.TaskBoardCard, now: Optional[datetime] = None) -> bool:
    if card.timer_started_at is None:
        return False
    ref_now = now or datetime.now(timezone.utc)
    card.tracked_seconds = _compute_elapsed_seconds(card, ref_now)
    card.timer_started_at = None
    card.timer_started_by_id = None
    return True


def _serialize_card(card: models.TaskBoardCard, comments_count: int = 0) -> dict:
    started = _normalize_utc(card.timer_started_at)
    return {
        "id": card.id,
        "client_id": card.client_id,
        "column_id": card.column_id,
        "title": card.title,
        "description": card.description or "",
        "priority": card.priority or "medium",
        "position": int(card.position or 0),
        "estimated_minutes": int(card.estimated_minutes or 0),
        "tracked_seconds": int(card.tracked_seconds or 0),
        "live_tracked_seconds": _compute_elapsed_seconds(card),
        "timer_started_at": started.isoformat() if started else None,
        "timer_started_by_id": card.timer_started_by_id,
        "due_date": card.due_date,
        "assignee_id": card.assignee_id,
        "assignee_name": card.assignee_name,
        "tool_id": card.tool_id,
        "tool_name": card.tool_name,
        "tool_color": card.tool_color,
        "labels": card.labels or [],
        "checklist": card.checklist or [],
        "attachments": card.attachments or [],
        "comments_count": int(comments_count or 0),
        "created_by_id": card.created_by_id,
        "created_at": card.created_at.isoformat() if card.created_at else None,
        "updated_at": card.updated_at.isoformat() if card.updated_at else None,
    }


def _resolve_assignee(db: Session, client_id: int, assignee_id: Optional[int]) -> tuple[Optional[int], Optional[str]]:
    if not assignee_id:
        return None, None
    user = db.query(models.User).filter(models.User.id == assignee_id, models.User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuário responsável não encontrado.")
    return user.id, (user.full_name or user.email)


def _resolve_tool(db: Session, client_id: int, tool_id: Optional[int]) -> tuple[Optional[int], Optional[str], Optional[str]]:
    if not tool_id:
        return None, None, None
    tool = (
        db.query(models.TaskBoardTool)
        .filter(models.TaskBoardTool.id == tool_id, models.TaskBoardTool.client_id == client_id)
        .first()
    )
    if not tool:
        raise HTTPException(status_code=404, detail="Ferramenta não encontrada.")
    return tool.id, tool.name, tool.color


def _get_tools(db: Session, client_id: int) -> list:
    tools = (
        db.query(models.TaskBoardTool)
        .filter(models.TaskBoardTool.client_id == client_id)
        .order_by(models.TaskBoardTool.name.asc(), models.TaskBoardTool.id.asc())
        .all()
    )
    return [
        {"id": t.id, "name": t.name, "color": t.color or "indigo"}
        for t in tools
    ]


def _get_tool_or_404(db: Session, tool_id: int, client_id: int) -> models.TaskBoardTool:
    tool = (
        db.query(models.TaskBoardTool)
        .filter(models.TaskBoardTool.id == tool_id, models.TaskBoardTool.client_id == client_id)
        .first()
    )
    if not tool:
        raise HTTPException(status_code=404, detail="Ferramenta não encontrada.")
    return tool


def _get_team_members(db: Session, client_id: int) -> list:
    users = (
        db.query(models.User)
        .filter(models.User.is_active.is_(True))
        .filter(
            or_(
                models.User.role.in_(["super_admin", "admin"]),
                models.User.client_id == client_id,
                models.User.accessible_clients.any(models.Client.id == client_id),
            )
        )
        .order_by(models.User.full_name.asc(), models.User.email.asc())
        .all()
    )
    return [
        {
            "id": u.id,
            "name": u.full_name or u.email,
            "email": u.email,
            "role": u.role,
        }
        for u in users
    ]


def _get_card_or_404(db: Session, card_id: int, client_id: int) -> models.TaskBoardCard:
    card = (
        db.query(models.TaskBoardCard)
        .filter(models.TaskBoardCard.id == card_id, models.TaskBoardCard.client_id == client_id)
        .first()
    )
    if not card:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada.")
    return card


def _get_column_or_404(db: Session, column_id: int, client_id: int) -> models.TaskBoardColumn:
    col = (
        db.query(models.TaskBoardColumn)
        .filter(models.TaskBoardColumn.id == column_id, models.TaskBoardColumn.client_id == client_id)
        .first()
    )
    if not col:
        raise HTTPException(status_code=404, detail="Coluna não encontrada.")
    return col


@router.get("", summary="Carregar Quadro de Tarefas compartilhado")
def get_task_board(
    search: Optional[str] = Query(default=None, max_length=120),
    priority: Optional[str] = Query(default=None, max_length=20),
    assignee_id: Optional[int] = Query(default=None, ge=1),
    tool_id: Optional[int] = Query(default=None, ge=1),
    limit: int = Query(default=200, ge=1, le=200),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    columns = _ensure_default_columns(db, client_id)

    cards_query = db.query(models.TaskBoardCard).filter(models.TaskBoardCard.client_id == client_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        cards_query = cards_query.filter(
            or_(
                models.TaskBoardCard.title.ilike(term),
                models.TaskBoardCard.description.ilike(term),
                models.TaskBoardCard.assignee_name.ilike(term),
            )
        )
    if priority and priority in ("low", "medium", "high", "urgent"):
        cards_query = cards_query.filter(models.TaskBoardCard.priority == priority)
    if assignee_id:
        cards_query = cards_query.filter(models.TaskBoardCard.assignee_id == assignee_id)
    if tool_id:
        cards_query = cards_query.filter(models.TaskBoardCard.tool_id == tool_id)

    cards = (
        cards_query
        .order_by(models.TaskBoardCard.position.asc(), models.TaskBoardCard.id.asc())
        .limit(limit)
        .all()
    )

    comment_counts = {}
    if cards:
        card_ids = [c.id for c in cards]
        rows = (
            db.query(models.TaskBoardComment.card_id, func.count(models.TaskBoardComment.id))
            .filter(
                models.TaskBoardComment.client_id == client_id,
                models.TaskBoardComment.card_id.in_(card_ids),
            )
            .group_by(models.TaskBoardComment.card_id)
            .all()
        )
        comment_counts = {cid: int(cnt) for cid, cnt in rows}

    cards_by_col = {col.id: [] for col in columns}
    for card in cards:
        cards_by_col.setdefault(card.column_id, []).append(
            _serialize_card(card, comment_counts.get(card.id, 0))
        )

    now = datetime.now(timezone.utc)
    serialized_columns = []
    for col in columns:
        col_cards = cards_by_col.get(col.id, [])
        total_est = sum(int(c.get("estimated_minutes") or 0) for c in col_cards)
        total_tracked = sum(int(c.get("live_tracked_seconds") or 0) for c in col_cards)
        serialized_columns.append({
            "id": col.id,
            "client_id": col.client_id,
            "name": col.name,
            "color": col.color or "blue",
            "order": int(col.order or 0),
            "total_estimated_minutes": total_est,
            "total_tracked_seconds": total_tracked,
            "cards": col_cards,
        })

    return {
        "columns": serialized_columns,
        "team_members": _get_team_members(db, client_id),
        "tools": _get_tools(db, client_id),
        "server_time": now.isoformat(),
    }


@router.post("/columns", summary="Criar nova coluna no Quadro de Tarefas")
def create_column(
    payload: TaskColumnCreate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    max_order = (
        db.query(func.max(models.TaskBoardColumn.order))
        .filter(models.TaskBoardColumn.client_id == client_id)
        .scalar()
    )
    next_order = (int(max_order) + 1) if max_order is not None else 0

    col = models.TaskBoardColumn(
        client_id=client_id,
        name=payload.name,
        color=payload.color,
        order=next_order,
    )
    db.add(col)
    db.commit()
    db.refresh(col)
    logger.info(f"➕ [TASK_BOARD] Coluna '{col.name}' criada (id={col.id}, client_id={client_id})")
    return {
        "id": col.id,
        "client_id": col.client_id,
        "name": col.name,
        "color": col.color,
        "order": col.order,
        "total_estimated_minutes": 0,
        "total_tracked_seconds": 0,
        "cards": [],
    }


@router.put("/columns/{column_id}", summary="Atualizar coluna do Quadro de Tarefas")
def update_column(
    column_id: int,
    payload: TaskColumnUpdate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    col = _get_column_or_404(db, column_id, client_id)
    if payload.name is not None:
        col.name = payload.name
    if payload.color is not None:
        col.color = payload.color
    db.commit()
    db.refresh(col)
    return {
        "id": col.id,
        "client_id": col.client_id,
        "name": col.name,
        "color": col.color,
        "order": col.order,
    }


@router.post("/columns/reorder", summary="Reordenar colunas do Quadro de Tarefas")
def reorder_columns(
    payload: TaskColumnReorderPayload,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    cols = (
        db.query(models.TaskBoardColumn)
        .filter(models.TaskBoardColumn.client_id == client_id)
        .all()
    )
    col_map = {c.id: c for c in cols}
    for idx, cid in enumerate(payload.column_ids):
        if cid in col_map:
            col_map[cid].order = idx
    db.commit()
    return {"status": "ok"}


@router.delete("/columns/{column_id}", summary="Excluir coluna do Quadro de Tarefas")
def delete_column(
    column_id: int,
    target_column_id: Optional[int] = Query(default=None, ge=1),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    col = _get_column_or_404(db, column_id, client_id)
    other_cols = (
        db.query(models.TaskBoardColumn)
        .filter(
            models.TaskBoardColumn.client_id == client_id,
            models.TaskBoardColumn.id != column_id,
        )
        .order_by(models.TaskBoardColumn.order.asc(), models.TaskBoardColumn.id.asc())
        .all()
    )
    if not other_cols:
        raise HTTPException(status_code=400, detail="Não é possível excluir a única coluna do quadro.")

    dest_col = next((c for c in other_cols if c.id == target_column_id), None) if target_column_id else other_cols[0]
    if dest_col is None:
        raise HTTPException(status_code=404, detail="Coluna de destino não encontrada.")

    cards_to_move = (
        db.query(models.TaskBoardCard)
        .filter(models.TaskBoardCard.client_id == client_id, models.TaskBoardCard.column_id == column_id)
        .order_by(models.TaskBoardCard.position.asc(), models.TaskBoardCard.id.asc())
        .all()
    )
    if cards_to_move:
        max_pos = (
            db.query(func.max(models.TaskBoardCard.position))
            .filter(models.TaskBoardCard.client_id == client_id, models.TaskBoardCard.column_id == dest_col.id)
            .scalar()
        )
        next_pos = (int(max_pos) + 1) if max_pos is not None else 0
        dest_is_done = _is_done_column(dest_col)
        for card in cards_to_move:
            card.column_id = dest_col.id
            card.position = next_pos
            next_pos += 1
            if dest_is_done:
                _pause_timer_if_running(card)
        db.flush()
        db.expire(col, ["cards"])

    db.delete(col)
    db.commit()
    logger.info(f"🗑️ [TASK_BOARD] Coluna id={column_id} excluída (cards movidos para id={dest_col.id})")
    return {"status": "deleted", "moved_cards": len(cards_to_move), "target_column_id": dest_col.id}


@router.post("/cards", summary="Criar nova tarefa no Quadro")
def create_card(
    payload: TaskCardCreate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _get_column_or_404(db, payload.column_id, client_id)
    assignee_id, assignee_name = _resolve_assignee(db, client_id, payload.assignee_id)
    tool_id, tool_name, tool_color = _resolve_tool(db, client_id, payload.tool_id)

    max_pos = (
        db.query(func.max(models.TaskBoardCard.position))
        .filter(models.TaskBoardCard.client_id == client_id, models.TaskBoardCard.column_id == payload.column_id)
        .scalar()
    )
    next_pos = (int(max_pos) + 1) if max_pos is not None else 0

    card = models.TaskBoardCard(
        client_id=client_id,
        column_id=payload.column_id,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        position=next_pos,
        estimated_minutes=payload.estimated_minutes,
        due_date=payload.due_date,
        assignee_id=assignee_id,
        assignee_name=assignee_name,
        tool_id=tool_id,
        tool_name=tool_name,
        tool_color=tool_color,
        labels=[lbl.model_dump() for lbl in payload.labels],
        checklist=[item.model_dump() for item in payload.checklist],
        attachments=[att.model_dump() for att in payload.attachments],
        created_by_id=current_user.id,
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    logger.info(f"✅ [TASK_BOARD] Tarefa '{card.title}' criada (id={card.id}, client_id={client_id})")
    return _serialize_card(card, 0)


@router.put("/cards/{card_id}", summary="Atualizar tarefa do Quadro")
def update_card(
    card_id: int,
    payload: TaskCardUpdate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    card = _get_card_or_404(db, card_id, client_id)
    timer_auto_paused = False

    if payload.column_id is not None and payload.column_id != card.column_id:
        dest_col = _get_column_or_404(db, payload.column_id, client_id)
        card.column_id = payload.column_id
        if _is_done_column(dest_col) and _pause_timer_if_running(card):
            timer_auto_paused = True
            logger.info(
                f"⏸️ [TASK_BOARD] Cronômetro da tarefa id={card.id} pausado automaticamente ao mover para '{dest_col.name}'"
            )

    if payload.title is not None:
        card.title = payload.title
    if payload.description is not None:
        card.description = payload.description
    if payload.priority is not None:
        card.priority = payload.priority
    if payload.estimated_minutes is not None:
        card.estimated_minutes = payload.estimated_minutes

    if payload.clear_due_date:
        card.due_date = None
    elif payload.due_date is not None:
        card.due_date = payload.due_date

    if payload.clear_assignee:
        card.assignee_id = None
        card.assignee_name = None
    elif payload.assignee_id is not None:
        aid, aname = _resolve_assignee(db, client_id, payload.assignee_id)
        card.assignee_id = aid
        card.assignee_name = aname

    if payload.clear_tool:
        card.tool_id = None
        card.tool_name = None
        card.tool_color = None
    elif payload.tool_id is not None:
        tid, tname, tcolor = _resolve_tool(db, client_id, payload.tool_id)
        card.tool_id = tid
        card.tool_name = tname
        card.tool_color = tcolor

    if payload.labels is not None:
        card.labels = [lbl.model_dump() for lbl in payload.labels]
    if payload.checklist is not None:
        card.checklist = [item.model_dump() for item in payload.checklist]
    if payload.attachments is not None:
        card.attachments = [att.model_dump() for att in payload.attachments]

    db.commit()
    db.refresh(card)
    count = (
        db.query(func.count(models.TaskBoardComment.id))
        .filter(models.TaskBoardComment.client_id == client_id, models.TaskBoardComment.card_id == card.id)
        .scalar()
    )
    serialized = _serialize_card(card, int(count or 0))
    serialized["timer_auto_paused"] = timer_auto_paused
    return serialized


@router.post("/cards/{card_id}/move", summary="Mover tarefa entre colunas ou reordenar")
def move_card(
    card_id: int,
    payload: TaskCardMovePayload,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    card = _get_card_or_404(db, card_id, client_id)
    dest_col = _get_column_or_404(db, payload.target_column_id, client_id)

    dest_cards = (
        db.query(models.TaskBoardCard)
        .filter(
            models.TaskBoardCard.client_id == client_id,
            models.TaskBoardCard.column_id == payload.target_column_id,
            models.TaskBoardCard.id != card.id,
        )
        .order_by(models.TaskBoardCard.position.asc(), models.TaskBoardCard.id.asc())
        .all()
    )

    insert_at = max(0, min(payload.target_position, len(dest_cards)))
    card.column_id = payload.target_column_id
    timer_auto_paused = False
    if _is_done_column(dest_col) and _pause_timer_if_running(card):
        timer_auto_paused = True
        logger.info(
            f"⏸️ [TASK_BOARD] Cronômetro da tarefa id={card.id} pausado automaticamente ao mover para '{dest_col.name}'"
        )

    dest_cards.insert(insert_at, card)
    for idx, item in enumerate(dest_cards):
        item.position = idx

    db.commit()
    db.refresh(card)
    serialized = _serialize_card(card)
    serialized["timer_auto_paused"] = timer_auto_paused
    return serialized


@router.post("/cards/{card_id}/timer", summary="Controlar cronômetro (start, pause, reset) da tarefa")
def control_card_timer(
    card_id: int,
    payload: TaskCardTimerPayload,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    card = _get_card_or_404(db, card_id, client_id)
    now = datetime.now(timezone.utc)

    if payload.action == "start":
        if card.timer_started_at is None:
            card.timer_started_at = now
            card.timer_started_by_id = current_user.id
    elif payload.action == "pause":
        if card.timer_started_at is not None:
            card.tracked_seconds = _compute_elapsed_seconds(card, now)
            card.timer_started_at = None
            card.timer_started_by_id = None
    elif payload.action == "reset":
        card.tracked_seconds = 0
        card.timer_started_at = None
        card.timer_started_by_id = None

    db.commit()
    db.refresh(card)
    return _serialize_card(card)


@router.delete("/cards/{card_id}", summary="Excluir tarefa do Quadro")
def delete_card(
    card_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    card = _get_card_or_404(db, card_id, client_id)
    db.delete(card)
    db.commit()
    logger.info(f"🗑️ [TASK_BOARD] Tarefa id={card_id} excluída (client_id={client_id})")
    return {"status": "deleted", "id": card_id}


@router.get("/cards/{card_id}/comments", summary="Listar comentários da tarefa (paginado)")
def list_card_comments(
    card_id: int,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _get_card_or_404(db, card_id, client_id)
    base_q = db.query(models.TaskBoardComment).filter(
        models.TaskBoardComment.client_id == client_id,
        models.TaskBoardComment.card_id == card_id,
    )
    total = int(base_q.count() or 0)
    total_pages = max(1, math.ceil(total / limit)) if total else 1
    items = (
        base_q.order_by(models.TaskBoardComment.created_at.desc(), models.TaskBoardComment.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return {
        "items": [
            {
                "id": c.id,
                "card_id": c.card_id,
                "user_id": c.user_id,
                "author_name": c.author_name,
                "content": c.content,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in items
        ],
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.post("/cards/{card_id}/comments", summary="Adicionar comentário na tarefa")
def add_card_comment(
    card_id: int,
    payload: TaskCommentCreate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _get_card_or_404(db, card_id, client_id)
    comment = models.TaskBoardComment(
        card_id=card_id,
        client_id=client_id,
        user_id=current_user.id,
        author_name=current_user.full_name or current_user.email,
        content=payload.content,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return {
        "id": comment.id,
        "card_id": comment.card_id,
        "user_id": comment.user_id,
        "author_name": comment.author_name,
        "content": comment.content,
        "created_at": comment.created_at.isoformat() if comment.created_at else None,
    }


@router.delete("/cards/{card_id}/comments/{comment_id}", summary="Excluir comentário da tarefa")
def delete_card_comment(
    card_id: int,
    comment_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    comment = (
        db.query(models.TaskBoardComment)
        .filter(
            models.TaskBoardComment.id == comment_id,
            models.TaskBoardComment.card_id == card_id,
            models.TaskBoardComment.client_id == client_id,
        )
        .first()
    )
    if not comment:
        raise HTTPException(status_code=404, detail="Comentário não encontrado.")
    db.delete(comment)
    db.commit()
    return {"status": "deleted", "id": comment_id}


@router.get("/tools", summary="Listar ferramentas cadastradas do Quadro de Tarefas")
def list_tools(
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return {"items": _get_tools(db, client_id)}


@router.post("/tools", summary="Cadastrar ferramenta do Quadro de Tarefas")
def create_tool(
    payload: TaskToolCreate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    existing = (
        db.query(models.TaskBoardTool)
        .filter(
            models.TaskBoardTool.client_id == client_id,
            func.lower(models.TaskBoardTool.name) == payload.name.lower(),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Já existe uma ferramenta com este nome.")

    tool = models.TaskBoardTool(
        client_id=client_id,
        name=payload.name,
        color=payload.color,
    )
    db.add(tool)
    db.commit()
    db.refresh(tool)
    logger.info(f"🛠️ [TASK_BOARD] Ferramenta '{tool.name}' criada (id={tool.id}, client_id={client_id})")
    return {"id": tool.id, "name": tool.name, "color": tool.color}


@router.put("/tools/{tool_id}", summary="Atualizar ferramenta do Quadro de Tarefas")
def update_tool(
    tool_id: int,
    payload: TaskToolUpdate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    tool = _get_tool_or_404(db, tool_id, client_id)
    if payload.name is not None:
        duplicate = (
            db.query(models.TaskBoardTool)
            .filter(
                models.TaskBoardTool.client_id == client_id,
                models.TaskBoardTool.id != tool_id,
                func.lower(models.TaskBoardTool.name) == payload.name.lower(),
            )
            .first()
        )
        if duplicate:
            raise HTTPException(status_code=400, detail="Já existe uma ferramenta com este nome.")
        tool.name = payload.name
    if payload.color is not None:
        tool.color = payload.color

    db.query(models.TaskBoardCard).filter(
        models.TaskBoardCard.client_id == client_id,
        models.TaskBoardCard.tool_id == tool.id,
    ).update({"tool_name": tool.name, "tool_color": tool.color}, synchronize_session=False)

    db.commit()
    db.refresh(tool)
    logger.info(f"🛠️ [TASK_BOARD] Ferramenta id={tool.id} atualizada para '{tool.name}'")
    return {"id": tool.id, "name": tool.name, "color": tool.color}


@router.delete("/tools/{tool_id}", summary="Excluir ferramenta do Quadro de Tarefas")
def delete_tool(
    tool_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    tool = _get_tool_or_404(db, tool_id, client_id)
    db.query(models.TaskBoardCard).filter(
        models.TaskBoardCard.client_id == client_id,
        models.TaskBoardCard.tool_id == tool.id,
    ).update({"tool_id": None, "tool_name": None, "tool_color": None}, synchronize_session=False)
    db.delete(tool)
    db.commit()
    logger.info(f"🗑️ [TASK_BOARD] Ferramenta id={tool_id} excluída (client_id={client_id})")
    return {"status": "deleted", "id": tool_id}
