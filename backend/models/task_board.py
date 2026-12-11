from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from .base import Base


class TaskBoardColumn(Base):
    """Colunas do Quadro de Tarefas (Trello) compartilhado por cliente."""

    __tablename__ = "task_board_columns"
    __table_args__ = (
        Index("ix_task_board_columns_client_order", "client_id", "order"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    color = Column(String(30), default="blue", nullable=False)
    order = Column(Integer, default=0, nullable=False)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    cards = relationship(
        "TaskBoardCard",
        back_populates="column",
        cascade="all, delete-orphan",
        order_by="TaskBoardCard.position",
    )


class TaskBoardTool(Base):
    """Ferramentas cadastradas pelo cliente para categorizar tarefas do Quadro."""

    __tablename__ = "task_board_tools"
    __table_args__ = (
        Index("ix_task_board_tools_client_name", "client_id", "name"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(80), nullable=False)
    color = Column(String(30), default="indigo", nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class TaskBoardCard(Base):
    """Cards/tarefas do Quadro de Tarefas com estimativa, prazo, cronômetro, checklist e anexos."""

    __tablename__ = "task_board_cards"
    __table_args__ = (
        Index("ix_task_board_cards_client_col_pos", "client_id", "column_id", "position", "id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    column_id = Column(Integer, ForeignKey("task_board_columns.id", ondelete="CASCADE"), nullable=False, index=True)

    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    priority = Column(String(20), default="medium", nullable=False)
    position = Column(Integer, default=0, nullable=False)

    estimated_minutes = Column(Integer, default=0, nullable=False)
    tracked_seconds = Column(Integer, default=0, nullable=False)
    timer_started_at = Column(DateTime(timezone=True), nullable=True)
    timer_started_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    due_date = Column(String(20), nullable=True)

    assignee_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    assignee_name = Column(String(150), nullable=True)
    tool_id = Column(Integer, ForeignKey("task_board_tools.id", ondelete="SET NULL"), nullable=True, index=True)
    tool_name = Column(String(80), nullable=True)
    tool_color = Column(String(30), nullable=True)

    labels = Column(JSON().with_variant(JSONB, "postgresql"), default=list)
    checklist = Column(JSON().with_variant(JSONB, "postgresql"), default=list)
    attachments = Column(JSON().with_variant(JSONB, "postgresql"), default=list)

    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    column = relationship("TaskBoardColumn", back_populates="cards")
    comments = relationship(
        "TaskBoardComment",
        back_populates="card",
        cascade="all, delete-orphan",
        order_by="TaskBoardComment.created_at",
    )


class TaskBoardComment(Base):
    """Comentários vinculados a um card do Quadro de Tarefas."""

    __tablename__ = "task_board_comments"
    __table_args__ = (
        Index("ix_task_board_comments_card_created", "card_id", "created_at", "id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    card_id = Column(Integer, ForeignKey("task_board_cards.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    author_name = Column(String(150), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    card = relationship("TaskBoardCard", back_populates="comments")
