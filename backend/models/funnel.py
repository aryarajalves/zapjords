from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, JSON, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base

class Funnel(Base):
    __tablename__ = "funnels"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    name = Column(String, index=True)
    description = Column(String, nullable=True)
    steps = Column(JSON) 
    trigger_phrase = Column(String, nullable=True)
    trigger_match_type = Column(String, nullable=True, default="contains")
    trigger_limit_type = Column(String, nullable=True, default="none")
    is_trigger_active = Column(Boolean, default=True, nullable=False)
    trigger_on_new_conversation = Column(Boolean, default=False, nullable=False)
    trigger_new_conversation_mode = Column(String, default="all", nullable=True)
    allowed_phone = Column(String, nullable=True)
    allowed_phones = Column(JSON, nullable=True)
    blocked_phones = Column(JSON, nullable=True)
    is_active = Column(Boolean, default=True)
    is_archived = Column(Boolean, default=False, nullable=False)
    tag = Column(String, nullable=True, index=True)
    is_pinned = Column(Boolean, default=False, nullable=False)

    business_hours_start = Column(String, nullable=True, default="08:00")
    business_hours_end = Column(String, nullable=True, default="18:00")
    business_hours_days = Column(JSON, nullable=True, default=lambda: [0,1,2,3,4])

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    client = relationship("Client", back_populates="funnels")
    triggers = relationship("ScheduledTrigger", back_populates="funnel", foreign_keys="[ScheduledTrigger.funnel_id]")

class WebhookConfig(Base):
    __tablename__ = "webhook_configs"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    funnel_id = Column(Integer, ForeignKey("funnels.id"), nullable=False)
    
    name = Column(String, nullable=False)
    slug = Column(String, unique=True, index=True, nullable=False)
    
    field_mapping = Column(JSON, default={}) 
    forward_url = Column(String, nullable=True)
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    total_received = Column(Integer, default=0)
    total_processed = Column(Integer, default=0)
    total_errors = Column(Integer, default=0)
    last_payload = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    last_triggered_at = Column(DateTime(timezone=True), nullable=True)
    
    delay_amount = Column(Integer, default=0)
    delay_unit = Column(String, default="seconds")

    client = relationship("Client", back_populates="webhooks")
    funnel = relationship("Funnel")
    events = relationship("WebhookEvent", back_populates="webhook", cascade="all, delete-orphan")

class WebhookEvent(Base):
    __tablename__ = "webhook_events"
    __table_args__ = (
        Index("ix_webhook_events_webhook_status", "webhook_id", "status"),
        Index("ix_webhook_events_webhook_external", "webhook_id", "external_id"),
        Index("ix_webhook_events_webhook_created_id", "webhook_id", "created_at", "id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    webhook_id = Column(Integer, ForeignKey("webhook_configs.id"), nullable=False, index=True)
    payload = Column(JSON().with_variant(JSONB, "postgresql"), nullable=False)
    headers = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    external_id = Column(String, unique=True, index=True, nullable=True)
    status = Column(String, default="pending")
    error_message = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    processed_at = Column(DateTime(timezone=True), nullable=True)
    retry_count = Column(Integer, default=0)
    processed_data = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)

    webhook = relationship("WebhookConfig", back_populates="events")
