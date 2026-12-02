from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base

class Client(Base):
    """Multi-tenancy: Each client has isolated funnels, settings, etc."""
    __tablename__ = "clients"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    is_active = Column(Boolean, default=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    project = relationship("Project", back_populates="clients")

    @property
    def project_name(self):
        return self.project.name if self.project else None

    # Relationships
    funnels = relationship("Funnel", back_populates="client", cascade="all, delete-orphan")
    triggers = relationship("ScheduledTrigger", back_populates="client", cascade="all, delete-orphan")
    configs = relationship("AppConfig", back_populates="client", cascade="all, delete-orphan")
    blocked_contacts = relationship("BlockedContact", back_populates="client", cascade="all, delete-orphan")
    webhooks = relationship("WebhookConfig", back_populates="client", cascade="all, delete-orphan")
    contact_windows = relationship("ContactWindow", back_populates="client", cascade="all, delete-orphan")
    recurring_triggers = relationship("RecurringTrigger", back_populates="client", cascade="all, delete-orphan")
    resting_contacts = relationship("RestingContact", back_populates="client", cascade="all, delete-orphan")


class AppConfig(Base):
    __tablename__ = "app_config"
    __table_args__ = (
        Index("ix_app_config_client_key", "client_id", "key"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    key = Column(String, index=True, nullable=False)
    value = Column(String, nullable=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    client = relationship("Client", back_populates="configs")

class BlockedContact(Base):
    __tablename__ = "blocked_contacts"
    __table_args__ = (
        Index("ix_blocked_contacts_client_created", "client_id", "created_at"),
        Index("ix_blocked_contacts_client_phone", "client_id", "phone"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    phone = Column(String, index=True, nullable=True)
    email = Column(String(255), index=True, nullable=True)
    name = Column(String, nullable=True)
    reason = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    client = relationship("Client", back_populates="blocked_contacts")

    @property
    def blocked_by_client_name(self):
        return self.client.name if self.client else "Sistema"

class ContactWindow(Base):
    __tablename__ = "contact_windows"
    __table_args__ = (
        Index("ix_contact_windows_client_phone", "client_id", "phone"),
        Index("ix_contact_windows_client_last_interaction", "client_id", "last_interaction_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    
    phone = Column(String, index=True, nullable=False)
    chatwoot_contact_name = Column(String, nullable=True)
    chatwoot_conversation_id = Column(Integer, nullable=True)
    chatwoot_inbox_id = Column(Integer, nullable=True)
    
    last_interaction_at = Column(DateTime(timezone=True), nullable=False)
    
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    client = relationship("Client", back_populates="contact_windows")


class RestingContact(Base):
    __tablename__ = "resting_contacts"
    __table_args__ = (
        Index("ix_resting_contacts_client_phone_expires", "client_id", "phone", "expires_at"),
        Index("ix_resting_contacts_client_created", "client_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    phone = Column(String, index=True, nullable=False)
    name = Column(String, nullable=True)
    reason = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)

    client = relationship("Client", back_populates="resting_contacts")

    @property
    def resting_by_client_name(self):
        return self.client.name if self.client else "Sistema"
