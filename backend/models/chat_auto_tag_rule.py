from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, JSON, String
from sqlalchemy.dialects.postgresql import JSONB

from .base import Base


class ChatAutoTagRule(Base):
    """Regras automáticas de etiquetagem e atribuição por mensagem recebida no Chat."""

    __tablename__ = "chat_auto_tag_rules"
    __table_args__ = (
        Index("ix_chat_auto_tag_rules_client_active", "client_id", "is_active", "id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)

    name = Column(String(120), nullable=False)
    keywords = Column(JSON().with_variant(JSONB, "postgresql"), default=list, nullable=False)
    match_type = Column(String(20), default="contains", nullable=False)  # contains, exact, starts_with
    trigger_scope = Column(String(20), default="any_message", nullable=False)  # any_message, first_message

    conversation_labels = Column(JSON().with_variant(JSONB, "postgresql"), default=list, nullable=False)
    contact_tags = Column(JSON().with_variant(JSONB, "postgresql"), default=list, nullable=False)

    assign_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    assign_only_if_unassigned = Column(Boolean, default=True, nullable=False)

    is_active = Column(Boolean, default=True, nullable=False)
    triggered_count = Column(Integer, default=0, nullable=False)

    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
