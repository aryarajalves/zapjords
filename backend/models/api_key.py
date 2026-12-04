from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, JSON, Text, Index, Float, text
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
    # Disparo em massa via MCP — opção B (confirmação automática, desligada por padrão).
    # Sem ela, todo rascunho criado pela chave precisa de aprovação humana no ZapVoice.
    dispatch_auto_confirm = Column(Boolean, default=False, nullable=False, server_default=text("false"))
    # Teto de contatos por disparo confirmado pela chave (obrigatório com a opção B ligada)
    dispatch_max_contacts = Column(Integer, nullable=True)
    # Teto opcional de contatos por dia (somando os disparos confirmados pela chave)
    dispatch_daily_max_contacts = Column(Integer, nullable=True)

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
    # Detalhes de ações administrativas na chave (ex: edição pelo painel: quem e escopos antes/depois)
    detail = Column(Text, nullable=True)
    ip = Column(String(64), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class McpDispatchDraft(Base):
    """
    Rascunho de disparo em massa criado por uma chave MCP (ferramenta preparar_disparo).

    Fica numa tabela própria, fora de scheduled_triggers: o scheduler/worker nunca o
    enxerga. Só depois de aprovado (humano no ZapVoice ou confirmação automática da
    chave) é criado o ScheduledTrigger 'queued' que entra na fila normal de envio.
    Status: pending_approval | approved | rejected | cancelled | expired
    """
    __tablename__ = "mcp_dispatch_drafts"
    __table_args__ = (
        Index("ix_mcp_dispatch_drafts_client_status", "client_id", "status", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    api_key_id = Column(Integer, ForeignKey("api_keys.id", ondelete="SET NULL"), nullable=True, index=True)
    status = Column(String(30), nullable=False, default="pending_approval")
    template_name = Column(String(255), nullable=False)
    template_language = Column(String(20), nullable=False, default="pt_BR")
    template_category = Column(String(40), nullable=True)
    components = Column(JSON, nullable=True)
    # Critério do público (telefones/etiquetas) — usado para revalidar na aprovação
    audience = Column(JSON, nullable=True)
    contacts = Column(JSON, nullable=True)
    total_contacts = Column(Integer, nullable=False, default=0)
    excluded = Column(JSON, nullable=True)
    estimated_cost = Column(Float, nullable=True)
    cost_per_unit = Column(Float, nullable=True)
    preview = Column(JSON, nullable=True)
    schedule_at = Column(DateTime(timezone=True), nullable=True)
    delay_seconds = Column(Integer, nullable=False, default=5)
    concurrency_limit = Column(Integer, nullable=False, default=1)
    # Hash SHA-256 do código de confirmação (opção B); o código cru nunca é salvo
    confirmation_hash = Column(String(64), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    # 'humano' (aprovado/rejeitado no ZapVoice) ou 'chave' (confirmação automática / cancelamento via MCP)
    decided_via = Column(String(20), nullable=True)
    decided_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decision_note = Column(Text, nullable=True)
    trigger_id = Column(Integer, ForeignKey("scheduled_triggers.id", ondelete="SET NULL"), nullable=True)

    api_key = relationship("ApiKey")
