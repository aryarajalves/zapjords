from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, JSON, Text, Index
from sqlalchemy.orm import relationship, backref
from sqlalchemy.sql import func
from database import Base

class ApiKey(Base):
    __tablename__ = "api_keys"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    token_prefix = Column(String, nullable=False)
    token_hash = Column(String, nullable=False, unique=True, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    # Escopos de acesso (lista de strings, ex: ["contatos:ler"]).
    # NULL/vazio = chave legada da API REST (sem acesso ao servidor MCP).
    # Chaves com escopos são exclusivas do servidor MCP e não acessam a API REST.
    scopes = Column(JSON, nullable=True)
    # Data de expiração opcional (NULL = não expira)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    # Último uso registrado (atualizado com no máximo 1 escrita por minuto)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    # Data da revogação (soft delete para preservar o registro de uso)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    client = relationship("Client", backref="api_keys")
    user = relationship("User", backref=backref("api_keys", cascade="all, delete-orphan", passive_deletes=True))


class ApiKeyUsageLog(Base):
    """
    Registro de uso das chaves de API no servidor MCP do ZapVoice.
    Cada chamada de ferramenta gera uma linha (sucesso ou erro), para auditoria.
    """
    __tablename__ = "api_key_usage_logs"
    __table_args__ = (
        Index("ix_api_key_usage_logs_key_created", "api_key_id", "created_at"),
        Index("ix_api_key_usage_logs_client_created", "client_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    api_key_id = Column(Integer, ForeignKey("api_keys.id", ondelete="CASCADE"), nullable=False)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    tool = Column(String(120), nullable=False)
    success = Column(Boolean, default=True, nullable=False)
    error = Column(Text, nullable=True)
    ip = Column(String(64), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
