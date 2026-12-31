from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, JSON, Float, Text, BigInteger, event, Index, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from sqlalchemy.orm import relationship, backref, Session
from sqlalchemy.sql import func
from database import Base
import uuid

class ScheduledTrigger(Base):
    __tablename__ = "scheduled_triggers"
    __table_args__ = (
        Index("ix_scheduled_triggers_client_status_time", "client_id", "status", "scheduled_time"),
        Index("ix_scheduled_triggers_client_created", "client_id", "created_at"),
        Index("ix_scheduled_triggers_client_is_bulk", "client_id", "is_bulk"),
        Index("ix_scheduled_triggers_client_parent_created", "client_id", "parent_id", "created_at", "id"),
        Index("ix_scheduled_triggers_client_integ_created", "client_id", "integration_id", "parent_id", "created_at"),
        Index("ix_scheduled_triggers_client_pinned_created", "client_id", "is_pinned", "created_at"),
        Index("ix_scheduled_triggers_client_folder_created", "client_id", "folder_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    funnel_id = Column(Integer, ForeignKey("funnels.id"))
    conversation_id = Column(Integer)
    chatwoot_contact_id = Column(BigInteger, nullable=True)
    chatwoot_account_id = Column(Integer, nullable=True)
    chatwoot_inbox_id = Column(Integer, nullable=True)
    scheduled_time = Column(DateTime(timezone=True), index=True)
    max_dispatch_time = Column(DateTime(timezone=True), nullable=True, index=True)
    status = Column(String, default="pending") 
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    contact_name = Column(String, nullable=True)
    contact_phone = Column(String, nullable=True)
    product_name = Column(String, nullable=True)
    
    is_bulk = Column(Boolean, default=False)
    template_name = Column(String, nullable=True)
    total_sent = Column(Integer, default=0)
    total_failed = Column(Integer, default=0)
    total_contacts = Column(Integer, default=0)
    contacts_list = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    delay_seconds = Column(Integer, default=5)
    concurrency_limit = Column(Integer, default=1)
    template_language = Column(String, default="pt_BR")
    template_components = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    private_message = Column(String, nullable=True)
    private_message_delay = Column(Integer, default=5)
    private_message_concurrency = Column(Integer, default=1)
    
    direct_message = Column(String, nullable=True) 
    direct_message_params = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    
    cost_per_unit = Column(Float, default=0.0)
    total_cost = Column(Float, default=0.0)
    total_delivered = Column(Integer, default=0)
    total_read = Column(Integer, default=0)
    total_interactions = Column(Integer, default=0)
    total_paid_templates = Column(Integer, default=0)
    total_blocked = Column(Integer, default=0)
    total_skipped = Column(Integer, default=0)  # Contatos pulados pelo check de 24h
    total_memory_sent = Column(Integer, default=0)
    total_private_notes = Column(Integer, default=0)
    execution_history = Column(JSON().with_variant(JSONB, "postgresql"), default=list)
    processed_data = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True, default=dict)
    
    processed_contacts = Column(JSON().with_variant(JSONB, "postgresql"), default=list)
    pending_contacts = Column(JSON().with_variant(JSONB, "postgresql"), default=list)
    current_step_index = Column(Integer, default=0)
    current_node_id = Column(String, nullable=True)
    failure_reason = Column(String, nullable=True)
    label_added = Column(Boolean, default=False)
    publish_external_event = Column(Boolean, default=False)
    chatwoot_label = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    contact_labels = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    idempotency_key = Column(String, nullable=True, index=True, unique=True)

    event_type = Column(String, nullable=True)
    integration_id = Column(String, nullable=True, index=True)
    is_free_message = Column(Boolean, default=False)
    is_interaction = Column(Boolean, default=False)
    skip_block_check = Column(Boolean, default=False)
    sent_as = Column(String, nullable=True)
    waba_card_last4 = Column(String, nullable=True)
    
    interaction_funnel_id = Column(Integer, ForeignKey("funnels.id"), nullable=True)
    block_funnel_id = Column(Integer, ForeignKey("funnels.id"), nullable=True)
    button_actions = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    
    parent_id = Column(Integer, ForeignKey("scheduled_triggers.id", ondelete="CASCADE"), nullable=True, index=True)
    is_followup = Column(Boolean, default=False)
    followup_step_number = Column(Integer, default=0, nullable=True)
    stop_tags = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    schedule_type = Column(String, default="fixed", nullable=True)
    relative_delay_hours = Column(Integer, nullable=True)
    is_recurring = Column(Boolean, default=False)
    is_stress_test = Column(Boolean, default=False)
    recurring_trigger_id = Column(Integer, ForeignKey("recurring_triggers.id", ondelete="SET NULL"), nullable=True, index=True)
    ab_test_config = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    
    funnel_snapshot = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)

    is_pinned = Column(Boolean, default=False, nullable=False, server_default="false")
    folder_id = Column(Integer, ForeignKey("trigger_folders.id", ondelete="SET NULL"), nullable=True, index=True)

    is_dynamic_label = Column(Boolean, default=False, nullable=False, server_default="false")
    dynamic_label_name = Column(String, nullable=True)
    exclusion_tags = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    exclusion_tag_mode = Column(String, default="OR", nullable=True)
    exclusion_list = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)

    # Configurações de convite automático ({{link_cadastro}} e {{link_bussola}})
    invite_role = Column(String, default="aluno")
    invite_duration_hours = Column(Integer, default=0)
    invite_course_access = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    bussola_invite_role = Column(String, default="client")
    bussola_validity_type = Column(String, default="never")
    bussola_access_days = Column(Integer, nullable=True, default=None)
    bussola_request_limit_mode = Column(String, default="strict")
    bussola_max_total_requests = Column(Integer, nullable=True, default=None)
    bussola_daily_request_limit = Column(Integer, nullable=True, default=None)
    bussola_allow_multiple_profiles = Column(Boolean, default=False)
    bussola_max_extra_profiles = Column(Integer, nullable=True, default=None)

    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    client = relationship("Client", back_populates="triggers")
    funnel = relationship("Funnel", back_populates="triggers", foreign_keys=[funnel_id])
    interaction_funnel = relationship("Funnel", foreign_keys=[interaction_funnel_id])
    block_funnel = relationship("Funnel", foreign_keys=[block_funnel_id])
    messages = relationship("MessageStatus", back_populates="trigger", cascade="all, delete-orphan")
    children = relationship("ScheduledTrigger", backref=backref("parent", remote_side=[id]), cascade="all, delete-orphan")
    folder = relationship("TriggerFolder", back_populates="triggers")


class TriggerFolder(Base):
    __tablename__ = "trigger_folders"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    color = Column(String, nullable=True, default="#6366f1", server_default="#6366f1")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    client = relationship("Client")
    triggers = relationship("ScheduledTrigger", back_populates="folder")

class MessageStatus(Base):
    __tablename__ = "message_status"
    __table_args__ = (
        # Índice para filtros por status
        Index("ix_message_status_trigger_status", "trigger_id", "status"),
        # Índice composto para a subquery de deduplicação bulk (GROUP BY phone_number WHERE trigger_id IN (...))
        Index("ix_message_status_trigger_phone", "trigger_id", "phone_number"),
        # Índice composto para paginação determinística ordenada por timestamp
        Index("ix_message_status_trigger_time_id", "trigger_id", "timestamp", "id"),
        # Índice para fila de retentativas automáticas da Meta (3 min)
        Index("ix_message_status_retry_queue", "status", "next_retry_at"),
        # Índice composto para métricas de Teste A/B por variante
        Index("ix_message_status_trigger_variant", "trigger_id", "ab_variant"),
    )
    
    id = Column(Integer, primary_key=True, index=True)
    trigger_id = Column(Integer, ForeignKey("scheduled_triggers.id", ondelete="CASCADE"), index=True)
    message_id = Column(String, unique=True, index=True)
    phone_number = Column(String, index=True)
    contact_name = Column(String, nullable=True)
    status = Column(String, default="sent", index=True)
    failure_reason = Column(String, nullable=True)

    # Quando uma falha é "resolvida" a partir do relatório de falhas (bloquear, colocar
    # em repouso, ou reenviar/disparar de novo), NÃO apagamos mais o registro — apenas
    # marcamos aqui a ação tomada, para o relatório continuar mostrando o contato (só que
    # travado, sem poder repetir a ação). Valores: 'blocked' | 'resting' | 'resent' | None.
    failure_resolution = Column(String, nullable=True)
    failure_resolved_at = Column(DateTime(timezone=True), nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=3, nullable=False)
    next_retry_at = Column(DateTime(timezone=True), nullable=True, index=True)
    is_interaction = Column(Boolean, default=False)
    message_type = Column(String, nullable=True)
    meta_price_category = Column(String, nullable=True)
    meta_price_brl = Column(Float, nullable=True)
    content = Column(Text, nullable=True)
    pending_private_note = Column(String, nullable=True)
    private_note_posted = Column(Boolean, default=False)
    
    var1 = Column(String, nullable=True)
    var2 = Column(String, nullable=True)
    var3 = Column(String, nullable=True)
    var4 = Column(String, nullable=True)
    var5 = Column(String, nullable=True)
    
    template_name = Column(String, nullable=True)
    ab_variant = Column(String(16), nullable=True, index=True)
    
    memory_webhook_status = Column(String, nullable=True)
    memory_webhook_error = Column(String, nullable=True)
    
    chatwoot_conversation_id = Column(Integer, nullable=True)
    chatwoot_account_id = Column(Integer, nullable=True)
    chatwoot_inbox_id = Column(Integer, nullable=True)
    
    delivered_counted = Column(Boolean, default=False)
    read_counted = Column(Boolean, default=False)
    interaction_counted = Column(Boolean, default=False)
    
    publish_external_event = Column(Boolean, default=False)
    
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    trigger = relationship("ScheduledTrigger", back_populates="messages")


class WebhookIntegration(Base):
    __tablename__ = "webhook_integrations"
    __table_args__ = (
        Index("ix_webhook_integrations_client_status", "client_id", "status"),
        Index("ix_webhook_integrations_client_pinned", "client_id", "is_pinned", "pinned_at"),
    )

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    platform = Column(String, nullable=False)
    status = Column(String, default="active")
    custom_fields_mapping = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    custom_slug = Column(String, nullable=True, index=True, unique=True)
    
    product_filtering = Column(Boolean, default=False)
    product_whitelist = Column(JSON().with_variant(JSONB, "postgresql"), default=list)
    discovered_products = Column(JSON().with_variant(JSONB, "postgresql"), default=list)
    upsell_products = Column(JSON().with_variant(JSONB, "postgresql"), default=list)
    
    is_pinned = Column(Boolean, default=False, nullable=False, server_default=text("false"))
    pinned_at = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    client = relationship("Client", backref="webhook_integrations")
    mappings = relationship(
        "WebhookEventMapping",
        back_populates="integration",
        cascade="all, delete-orphan",
        order_by="desc(WebhookEventMapping.is_pinned), desc(WebhookEventMapping.pinned_at), WebhookEventMapping.id",
    )
    history = relationship("WebhookHistory", back_populates="integration", cascade="all, delete-orphan")

class WebhookEventMapping(Base):
    __tablename__ = "webhook_event_mappings"
    __table_args__ = (
        Index("ix_webhook_event_mappings_integ_pinned", "integration_id", "is_pinned", "pinned_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    integration_id = Column(PG_UUID(as_uuid=True), ForeignKey("webhook_integrations.id"), nullable=False, index=True)
    event_type = Column(String, nullable=False)
    product_name = Column(String, nullable=True)
    template_id = Column(BigInteger, nullable=True)
    template_name = Column(String, nullable=True)
    template_language = Column(String, default="pt_BR")
    template_components = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    funnel_id = Column(Integer, ForeignKey("funnels.id"), nullable=True)
    delay_minutes = Column(Integer, default=0)
    delay_seconds = Column(Integer, default=0)
    private_note = Column(String, nullable=True)
    variables_mapping = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    cancel_events = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    cancel_pending_on_trigger = Column(Boolean, default=False)
    cancel_event_types = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    chatwoot_label = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    internal_tags = Column(String, nullable=True)
    update_contact_on_trigger = Column(Boolean, default=True)
    contact_save_fields = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    publish_external_event = Column(Boolean, default=False)
    send_as_free_message = Column(Boolean, default=False)
    trigger_once = Column(Boolean, default=False)
    
    manychat_active = Column(Boolean, default=False)
    manychat_name = Column(String, nullable=True)
    manychat_phone = Column(String, nullable=True)
    manychat_tag = Column(String, nullable=True)
    manychat_start_date = Column(DateTime(timezone=True), nullable=True)
    manychat_tag_alternative = Column(String, nullable=True)
    
    manychat_tag_automation = Column(Boolean, default=False)
    manychat_tag_include_date = Column(Boolean, default=True)
    manychat_tag_prefix = Column(String, nullable=True)
    manychat_tag_rotation_time = Column(String, default="08:00")
    manychat_tag_rotation_day = Column(Integer, default=4)
    
    followup_active = Column(Boolean, default=False)
    followup_template_name = Column(String, nullable=True)
    followup_template_id = Column(BigInteger, nullable=True)
    followup_delay_value = Column(Integer, default=0)
    followup_delay_unit = Column(String, default="minutes")
    followup_variables_mapping = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    followup_business_hours_active = Column(Boolean, default=False)
    followup_business_hours_start = Column(String, nullable=True, default="08:00")
    followup_business_hours_end = Column(String, nullable=True, default="18:00")
    followup_business_hours_days = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True, default=lambda: [0, 1, 2, 3, 4])
    button_actions = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    feedback_filter = Column(String, nullable=True, default=None)
    
    # Criação Automática de Acesso / Convite na Plataforma (Área de Membros)
    auto_create_invite = Column(Boolean, default=False)
    invite_role = Column(String, default="aluno")
    invite_duration_hours = Column(Integer, default=0)
    invite_course_access = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    
    # Criação Automática de Acesso / Convite no App Bússola Astrológica
    bussola_auto_create_invite = Column(Boolean, default=False)
    bussola_invite_role = Column(String, default="client")
    bussola_validity_type = Column(String, default="never")
    bussola_custom_api_key = Column(String, nullable=True)
    bussola_access_days = Column(Integer, nullable=True, default=None)
    bussola_request_limit_mode = Column(String, default="strict")
    bussola_max_total_requests = Column(Integer, nullable=True, default=None)
    bussola_daily_request_limit = Column(Integer, nullable=True, default=None)
    bussola_allow_multiple_profiles = Column(Boolean, default=False)
    bussola_max_extra_profiles = Column(Integer, nullable=True, default=None)
    
    # Mover / Criar Contato no Kanban de Vendas (CRM)
    kanban_active = Column(Boolean, default=False)
    kanban_pipeline_id = Column(Integer, nullable=True)
    kanban_stage_id = Column(Integer, nullable=True)
    kanban_product_name = Column(String, nullable=True)
    kanban_value = Column(Float, nullable=True, default=0.0)
    kanban_lost_reason = Column(String, nullable=True)

    # Disparo por E-mail Marketing Integrado ao Webhook
    email_active = Column(Boolean, default=False)
    email_template_id = Column(Integer, ForeignKey("email_templates.id", ondelete="SET NULL"), nullable=True)

    # Teste A/B de Templates com Failover e Proteção Utilidade -> Marketing
    ab_test_config = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    abort_on_utility_to_marketing = Column(Boolean, default=True, nullable=False, server_default="true")
    email_funnel_id = Column(Integer, ForeignKey("email_funnels.id", ondelete="SET NULL"), nullable=True)
    email_subject = Column(String, nullable=True)

    # Ações de Cliente MCP Externo (Streamable HTTP) executadas antes do disparo
    mcp_actions = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    mcp_fallback_template_id = Column(BigInteger, nullable=True)
    mcp_fallback_template_name = Column(String, nullable=True)
    mcp_fallback_variables_mapping = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    mcp_fallback_button_actions = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    mcp_fallback_email_template_id = Column(Integer, ForeignKey("email_templates.id", ondelete="SET NULL"), nullable=True)
    mcp_fallback_email_subject = Column(String, nullable=True)

    # Encaminhamento de vendas (JSON bruto) para o LucroAds
    lucroads_active = Column(Boolean, default=False, nullable=False, server_default=text("false"))

    # Fixação do gatilho no topo da lista
    is_pinned = Column(Boolean, default=False, nullable=False, server_default=text("false"))
    pinned_at = Column(DateTime(timezone=True), nullable=True)
    
    is_active = Column(Boolean, default=True)
    cost_per_message = Column(Float, default=0.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    integration = relationship("WebhookIntegration", back_populates="mappings")
    funnel = relationship("Funnel")

class WebhookHistory(Base):
    __tablename__ = "webhook_history"
    __table_args__ = (
        Index("ix_webhook_history_integration_created", "integration_id", "created_at"),
        Index("ix_webhook_history_integration_status", "integration_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    integration_id = Column(PG_UUID(as_uuid=True), ForeignKey("webhook_integrations.id"), nullable=False, index=True)
    event_type = Column(String, nullable=True)
    payload = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    processed_data = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    status = Column(String, default="received")
    error_message = Column(String, nullable=True)
    duplicate_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    integration = relationship("WebhookIntegration", back_populates="history")

class WhatsAppTemplateCache(Base):
    __tablename__ = "whatsapp_template_cache"

    id = Column(BigInteger, primary_key=True)
    client_id = Column(Integer, ForeignKey("clients.id"), primary_key=True, nullable=False, index=True)
    name = Column(String, index=True)
    language = Column(String)
    body = Column(Text, nullable=True)
    components = Column(JSON, nullable=True)
    tags = Column(Text, nullable=True)
    category = Column(String, default="MARKETING", nullable=True)
    is_archived = Column(Boolean, default=False, nullable=False)
    is_pinned = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class GlobalVariable(Base):
    __tablename__ = "global_variables"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    name = Column(String, index=True, nullable=False)
    value = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    client = relationship("Client")

class WebhookLead(Base):
    __tablename__ = "webhook_leads"
    __table_args__ = (
        Index("ix_webhook_leads_client_phone", "client_id", "phone"),
        Index("ix_webhook_leads_project_phone", "project_id", "phone"),
        Index("ix_webhook_leads_client_last_event_at", "client_id", "last_event_at"),
        Index("ix_webhook_leads_client_updated_id", "client_id", "updated_at", "id"),
        Index("ix_webhook_leads_project_updated_id", "project_id", "updated_at", "id"),
        Index("ix_webhook_leads_client_created", "client_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    
    name = Column(String, index=True)
    phone = Column(String, index=True)
    bsud = Column(String, nullable=True, index=True)
    email = Column(String, index=True)
    instagram = Column(String(100), nullable=True, index=True)
    
    last_event_type = Column(String)
    last_event_at = Column(DateTime(timezone=True), server_default=func.now())
    
    product_name = Column(String)
    platform = Column(String)
    payment_method = Column(String)
    price = Column(String)
    tags = Column(String, nullable=True)
    
    total_events = Column(Integer, default=1)
    
    chatwoot_conversation_id = Column(Integer, nullable=True)
    chatwoot_account_id = Column(Integer, nullable=True)
    chatwoot_inbox_id = Column(Integer, nullable=True)
    
    last_template_name = Column(String, nullable=True)
    last_template_dispatched_at = Column(DateTime(timezone=True), nullable=True)

    is_locked = Column(Boolean, default=False, nullable=False, server_default="false")
    variables = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True, default=dict)
    metadata_payload = Column("metadata", JSON().with_variant(JSONB, "postgresql"), nullable=True, default=dict)

    google_calendar_link = Column(String, nullable=True)
    event_datetime = Column(DateTime(timezone=True), nullable=True)
    google_calendar_reminder_sent = Column(Boolean, default=False, nullable=False, server_default="false")

    project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    imported_by_client_id = Column(Integer, ForeignKey("clients.id", ondelete="SET NULL"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    client = relationship("Client", foreign_keys=[client_id])
    imported_by_client = relationship("Client", foreign_keys=[imported_by_client_id])
    project = relationship("Project")

class ContactTemplateHistory(Base):
    __tablename__ = "contact_template_history"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    phone = Column(String, nullable=False, index=True)
    template_name = Column(String, nullable=False, index=True)
    trigger_id = Column(Integer, ForeignKey("scheduled_triggers.id", ondelete="SET NULL"), nullable=True)
    dispatched_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    client = relationship("Client")
    trigger = relationship("ScheduledTrigger")

class RecurringTrigger(Base):
    __tablename__ = "recurring_triggers"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    
    funnel_id = Column(Integer, ForeignKey("funnels.id"), nullable=True)
    template_name = Column(String, nullable=True)
    template_language = Column(String, default="pt_BR")
    template_components = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    
    contacts_list = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    tag = Column(String, nullable=True)
    exclusion_list = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    exclusion_tags = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    exclusion_tag_mode = Column(String, default="OR", nullable=True)

    
    delay_seconds = Column(Integer, default=5)
    concurrency_limit = Column(Integer, default=1)
    
    private_message = Column(String, nullable=True)
    private_message_delay = Column(Integer, default=5)
    private_message_concurrency = Column(Integer, default=1)

    direct_message = Column(String, nullable=True)
    direct_message_params = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)

    frequency = Column(String, nullable=False)
    days_of_week = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    day_of_month = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    scheduled_time = Column(String, nullable=True)
    
    is_active = Column(Boolean, default=True)
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    next_run_at = Column(DateTime(timezone=True), index=True, nullable=True)
    button_actions = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    interaction_filter_days = Column(Integer, nullable=True)
    contact_labels = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    created_filter_days = Column(Integer, nullable=True)
    ab_test_config = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    abort_on_utility_to_marketing = Column(Boolean, default=True, nullable=False, server_default="true")
    # Etapas de follow-up recriadas a cada execução da recorrência (mesmo formato do payload do Bulk Sender)
    followups = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)

    # Configurações de convite automático ({{link_cadastro}} e {{link_bussola}})
    invite_role = Column(String, default="aluno")
    invite_duration_hours = Column(Integer, default=0)
    invite_course_access = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    bussola_invite_role = Column(String, default="client")
    bussola_validity_type = Column(String, default="never")
    bussola_access_days = Column(Integer, nullable=True, default=None)
    bussola_request_limit_mode = Column(String, default="strict")
    bussola_max_total_requests = Column(Integer, nullable=True, default=None)
    bussola_daily_request_limit = Column(Integer, nullable=True, default=None)
    bussola_allow_multiple_profiles = Column(Boolean, default=False)
    bussola_max_extra_profiles = Column(Integer, nullable=True, default=None)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    client = relationship("Client", back_populates="recurring_triggers")
    funnel = relationship("Funnel")

class StatusInfo(Base):
    __tablename__ = "status_info"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, nullable=False, index=True)
    webhook_id = Column(Integer, nullable=True)
    phone = Column(String, nullable=False, index=True)
    name = Column(String, nullable=True)
    product_name = Column(String, nullable=True)
    status = Column(String, nullable=True)
    trigger_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class ProductStatus(Base):
    __tablename__ = "product_status"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, nullable=False, index=True)
    phone = Column(String, nullable=False, index=True)
    customer_name = Column(String, nullable=True)
    product_name = Column(String, nullable=False)
    status = Column(String, nullable=False)
    last_payload = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RouletteLog(Base):
    __tablename__ = "roulette_logs"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, nullable=False, index=True)
    phone = Column(String, nullable=False, index=True)
    funnel_id = Column(Integer, nullable=False)
    node_id = Column(String, nullable=False)
    win_date = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class RoundRobinState(Base):
    __tablename__ = "round_robin_states"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, nullable=False, index=True)
    funnel_id = Column(Integer, nullable=False, index=True)
    node_id = Column(String, nullable=False, index=True)
    last_path_id = Column(String, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class HotLead(Base):
    __tablename__ = "hot_leads"
    __table_args__ = (
        Index("ix_hot_leads_client_created", "client_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    
    contact_name = Column(String, index=True, nullable=True)
    contact_phone = Column(String, index=True, nullable=False)
    
    alert_name = Column(String, index=True, nullable=False) 
    priority = Column(String, default="Média", nullable=False) 
    context_message = Column(Text, nullable=True) 
    
    assigned_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    client = relationship("Client")
    assigned_user = relationship("User", backref="assigned_hot_leads")


@event.listens_for(ScheduledTrigger, 'before_insert')
def before_insert_trigger(mapper, connection, target):
    if target.funnel_id and not target.funnel_snapshot:
        try:
            from models.funnel import Funnel
            session = Session.object_session(target)
            if session:
                funnel = session.query(Funnel).filter(Funnel.id == target.funnel_id).first()
                if funnel:
                    target.funnel_snapshot = funnel.steps
            else:
                from sqlalchemy import text
                import json
                result = connection.execute(
                    text("SELECT steps FROM funnels WHERE id = :id"),
                    {"id": target.funnel_id}
                ).fetchone()
                if result and result[0]:
                    if isinstance(result[0], str):
                        target.funnel_snapshot = json.loads(result[0])
                    else:
                        target.funnel_snapshot = result[0]
        except Exception:
            pass


@event.listens_for(ScheduledTrigger, 'before_insert')
def set_waba_card_last4_snapshot(mapper, connection, target):
    """
    Automaticamente congela os últimos 4 dígitos do cartão WABA atual do cliente no momento da criação do disparo.
    """
    if not target.waba_card_last4 and target.client_id:
        try:
            from sqlalchemy import text
            result = connection.execute(
                text("SELECT value FROM app_config WHERE client_id = :cid AND key = 'WA_WABA_CARD_LAST4' LIMIT 1"),
                {"cid": target.client_id}
            ).fetchone()
            if result and result[0]:
                target.waba_card_last4 = str(result[0]).strip()
        except Exception:
            pass





