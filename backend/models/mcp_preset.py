from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from .base import Base


class McpPreset(Base):
    """
    Preset (combo) salvo de ações MCP externas para execução rápida pelo Chat
    (ex.: liberar acesso na Área de Membros + App Bússola com senha compartilhada).
    """

    __tablename__ = "mcp_presets"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    description = Column(String(300), nullable=True)
    mcp_actions = Column(JSON().with_variant(JSONB, "postgresql"), nullable=False, default=list)
    default_delivery_mode = Column(String(20), default="template", nullable=False)
    template_name = Column(String(150), nullable=True)
    template_language = Column(String(20), default="pt_BR", nullable=True)
    template_variables = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    free_message_template = Column(Text, nullable=True)
    save_private_note = Column(Boolean, default=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    client = relationship("Client", backref="mcp_presets")
