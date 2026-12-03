from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, JSON, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from models.base import Base

class EmailConfig(Base):
    __tablename__ = "email_configs"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    provider = Column(String(50), default="brevo", nullable=False)  # 'brevo', 'ses', 'resend', 'smtp'
    
    # Brevo credentials
    brevo_api_key = Column(String(255), nullable=True)

    # Amazon SES credentials
    aws_access_key_id = Column(String(255), nullable=True)
    aws_secret_access_key = Column(String(255), nullable=True)
    aws_region = Column(String(50), default="us-east-1", nullable=True)

    # Resend credentials
    resend_api_key = Column(String(255), nullable=True)

    # SMTP credentials
    smtp_host = Column(String(255), nullable=True)
    smtp_port = Column(Integer, default=587, nullable=True)
    smtp_user = Column(String(255), nullable=True)
    smtp_password = Column(String(255), nullable=True)
    smtp_encryption = Column(String(20), default="tls", nullable=True)  # 'tls', 'ssl', 'none'

    # Sender info
    from_email = Column(String(255), nullable=False)
    from_name = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class EmailTemplate(Base):
    __tablename__ = "email_templates"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    subject = Column(String(500), nullable=False)
    body_html = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    # Configurações de convite automático para variáveis {{link_cadastro}} e {{link_bussola}}
    auto_create_invite = Column(Boolean, default=True)
    bussola_auto_create_invite = Column(Boolean, default=True)
    invite_role = Column(String, default="aluno")
    invite_duration_hours = Column(Integer, default=0)
    invite_course_access = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    bussola_invite_role = Column(String, default="client")
    bussola_validity_type = Column(String, default="never")
    bussola_custom_api_key = Column(String, nullable=True)
    bussola_access_days = Column(Integer, nullable=True, default=None)
    bussola_request_limit_mode = Column(String, default="strict")
    bussola_max_total_requests = Column(Integer, nullable=True, default=None)
    bussola_daily_request_limit = Column(Integer, nullable=True, default=None)
    bussola_allow_multiple_profiles = Column(Boolean, default=False)
    bussola_max_extra_profiles = Column(Integer, nullable=True, default=None)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class EmailDispatch(Base):
    __tablename__ = "email_dispatches"
    __table_args__ = (
        Index("ix_email_dispatches_client_created", "client_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    template_id = Column(Integer, ForeignKey("email_templates.id", ondelete="SET NULL"), nullable=True)
    
    title = Column(String(255), nullable=False)
    subject = Column(String(500), nullable=False)
    tag_name = Column(String(255), nullable=True)  # Etiqueta da Aba de Contatos
    status = Column(String(50), default="queued", nullable=False)  # 'queued', 'processing', 'completed', 'failed', 'cancelled'
    
    total_contacts = Column(Integer, default=0)
    total_sent = Column(Integer, default=0)
    total_failed = Column(Integer, default=0)
    total_opened = Column(Integer, default=0, nullable=False)
    total_clicks = Column(Integer, default=0, nullable=False)
    
    scheduled_time = Column(DateTime, nullable=True)
    contacts_list = Column(JSON, nullable=True)
    analytics_data = Column(JSON, nullable=True)  # {"clicks_by_url": {...}, "opens_timeline": [...]}
    failure_reason = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class EmailInbound(Base):
    __tablename__ = "email_inbounds"
    __table_args__ = (
        Index("ix_email_inbounds_client_created", "client_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    dispatch_id = Column(Integer, ForeignKey("email_dispatches.id", ondelete="SET NULL"), nullable=True)
    lead_id = Column(Integer, ForeignKey("webhook_leads.id", ondelete="SET NULL"), nullable=True)

    from_email = Column(String(255), nullable=False, index=True)
    from_name = Column(String(255), nullable=True)
    to_email = Column(String(255), nullable=True)
    subject = Column(String(500), nullable=True)
    body_text = Column(Text, nullable=True)
    body_html = Column(Text, nullable=True)

    provider = Column(String(50), default="generic", nullable=True)  # 'resend', 'ses', 'brevo', 'generic'
    is_read = Column(Boolean, default=False, nullable=False)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class EmailFunnel(Base):
    __tablename__ = "email_funnels"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    trigger_type = Column(String(50), default="tag", nullable=False)  # 'tag', 'webhook_status', 'pipeline_stage', 'manual'
    trigger_config = Column(JSON, nullable=True)  # {"tag": "xyz"} ou {"status": "pix_gerado"} ou {"stage_id": 1}
    stop_tags = Column(JSON, nullable=True, default=list)  # ["comprou", "cancelou"]
    stop_on_purchase = Column(Boolean, default=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    steps = Column(JSON, nullable=False, default=list)  # lista sequencial de passos [email, delay, tag]
    
    total_enrolled = Column(Integer, default=0)
    total_completed = Column(Integer, default=0)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    executions = relationship("EmailFunnelExecution", back_populates="funnel", cascade="all, delete-orphan")


class EmailFunnelExecution(Base):
    __tablename__ = "email_funnel_executions"
    __table_args__ = (
        Index("ix_email_funnel_exec_status_sched", "status", "scheduled_for"),
        Index("ix_email_funnel_exec_client_funnel_status", "client_id", "funnel_id", "status"),
        Index("ix_email_funnel_exec_client_created", "client_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    funnel_id = Column(Integer, ForeignKey("email_funnels.id", ondelete="CASCADE"), nullable=False, index=True)
    lead_id = Column(Integer, ForeignKey("webhook_leads.id", ondelete="SET NULL"), nullable=True, index=True)

    contact_email = Column(String(255), nullable=False, index=True)
    contact_name = Column(String(255), nullable=True)
    current_step_index = Column(Integer, default=0, nullable=False)
    status = Column(String(50), default="active", nullable=False, index=True)  # 'active', 'waiting_delay', 'completed', 'stopped_tag', 'stopped_purchase', 'cancelled', 'failed'
    
    scheduled_for = Column(DateTime, nullable=True, index=True)
    history = Column(JSON, nullable=True, default=list)
    stop_reason = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    funnel = relationship("EmailFunnel", back_populates="executions")

