from sqlalchemy import Column, Integer, String, Float, Boolean, Text, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .base import Base

class SalesPipeline(Base):
    __tablename__ = "sales_pipelines"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    product_name = Column(String(200), nullable=True, index=True)
    associated_tags = Column(Text, nullable=True)  # Tags separadas por vírgula
    default_value = Column(Float, default=0.0)  # Valor padrão da venda/produto (R$)
    order_index = Column(Integer, default=0)
    is_default = Column(Boolean, default=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    stages = relationship(
        "SalesPipelineStage",
        back_populates="pipeline",
        cascade="all, delete-orphan",
        order_by="SalesPipelineStage.order_index",
        foreign_keys="SalesPipelineStage.pipeline_id"
    )
    deals = relationship("SalesDeal", back_populates="pipeline", cascade="all, delete-orphan")


class SalesPipelineStage(Base):
    __tablename__ = "sales_pipeline_stages"

    id = Column(Integer, primary_key=True, index=True)
    pipeline_id = Column(Integer, ForeignKey("sales_pipelines.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    order_index = Column(Integer, default=0)
    color = Column(String(50), default="blue")  # blue, amber, emerald, rose, purple, slate, sky, indigo, cyan
    stage_type = Column(String(50), default="in_progress")  # initial, in_progress, won, lost
    webhook_event_trigger = Column(String(100), nullable=True)  # carrinho_abandonado, compra_aprovada, etc.
    contact_tag_trigger = Column(String(100), nullable=True)  # Etiqueta da aba de contatos que move/cria o lead direto nesta coluna
    forward_to_pipeline_id = Column(Integer, ForeignKey("sales_pipelines.id", ondelete="SET NULL"), nullable=True)
    forward_to_stage_id = Column(Integer, ForeignKey("sales_pipeline_stages.id", ondelete="SET NULL"), nullable=True)
    is_followup = Column(Boolean, default=False)
    followup_delay_value = Column(Integer, default=3)
    followup_delay_unit = Column(String(20), default="hours")  # minutes, hours, days
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    pipeline = relationship("SalesPipeline", back_populates="stages", foreign_keys=[pipeline_id])
    deals = relationship("SalesDeal", back_populates="stage", cascade="all, delete-orphan")


class CRMProduct(Base):
    __tablename__ = "crm_products"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Float, default=0.0)  # Preço de tabela / valor padrão do produto
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SalesDeal(Base):
    __tablename__ = "sales_deals"
    __table_args__ = (
        Index("ix_sales_deals_client_pipeline_stage_created", "client_id", "pipeline_id", "stage_id", "created_at"),
        Index("ix_sales_deals_client_status_created", "client_id", "status", "created_at"),
        Index("ix_sales_deals_client_phone", "client_id", "contact_phone"),
        Index("ix_sales_deals_client_stage_updated_id", "client_id", "stage_id", "updated_at", "id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    pipeline_id = Column(Integer, ForeignKey("sales_pipelines.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_id = Column(Integer, ForeignKey("sales_pipeline_stages.id", ondelete="CASCADE"), nullable=False, index=True)
    lead_id = Column(Integer, ForeignKey("webhook_leads.id", ondelete="SET NULL"), nullable=True, index=True)
    product_id = Column(Integer, ForeignKey("crm_products.id", ondelete="SET NULL"), nullable=True, index=True)
    
    contact_phone = Column(String(50), nullable=False, index=True)
    contact_name = Column(String(200), nullable=True)
    contact_email = Column(String(200), nullable=True)
    title = Column(String(200), nullable=True)
    product_name = Column(String(200), nullable=True)  # Nome desnormalizado do produto
    channel = Column(String(100), nullable=True, index=True)  # Canal/Origem do lead (ex: kiwify, hotmart, whatsapp, instagram, etc)
    original_value = Column(Float, default=0.0)  # Preço de tabela / original do produto
    value = Column(Float, default=0.0)  # Valor real / negociado da venda
    status = Column(String(50), default="open", index=True)  # open, won, lost
    lost_reason = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    custom_followup_delay_value = Column(Integer, nullable=True, default=None)  # Prazo de follow-up individual do contato
    custom_followup_delay_unit = Column(String(20), nullable=True, default="hours")  # minutes, hours, days
    last_interaction_at = Column(DateTime(timezone=True), nullable=True)
    stage_entered_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=True)
    won_at = Column(DateTime(timezone=True), nullable=True)  # Data e hora em que a venda foi concretizada
    purchased_at = Column(DateTime(timezone=True), nullable=True)  # Data real da compra enviada pela plataforma (webhook)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    pipeline = relationship("SalesPipeline", back_populates="deals")
    stage = relationship("SalesPipelineStage", back_populates="deals")
    product = relationship("CRMProduct")
    activities = relationship("SalesDealActivity", back_populates="deal", cascade="all, delete-orphan", order_by="SalesDealActivity.created_at.desc()")


class SalesDealActivity(Base):
    __tablename__ = "sales_deal_activities"
    __table_args__ = (
        Index("ix_sales_deal_activities_client_deal_created_id", "client_id", "deal_id", "created_at", "id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    deal_id = Column(Integer, ForeignKey("sales_deals.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_type = Column(String(50), nullable=False)  # created, stage_change, won, lost, note, webhook
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    metadata_info = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    deal = relationship("SalesDeal", back_populates="activities")

