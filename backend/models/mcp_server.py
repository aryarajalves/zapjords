from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from .base import Base


class McpServer(Base):
    """
    Servidor MCP externo (Streamable HTTP) cadastrado por cliente/tenant
    para descoberta e execução direta de ferramentas em automações.
    """
    __tablename__ = "mcp_servers"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    url = Column(String(500), nullable=False)
    auth_type = Column(String(30), default="api_key", nullable=False)
    auth_header = Column(String(100), default="X-API-Key", nullable=True)
    auth_token_encrypted = Column(Text, nullable=True)
    timeout_seconds = Column(Integer, default=15, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    cached_tools = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    client = relationship("Client", backref="mcp_servers")
