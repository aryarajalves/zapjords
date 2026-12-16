from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.sql import func

from database import Base


class LabelUnificationBackup(Base):
    """
    Cópia do valor original das etiquetas antes da junção automática
    (etiquetas de contato + etiquetas de conversa num cadastro único).
    Serve só para auditoria/restauração manual: nada é apagado sem cópia aqui.
    """
    __tablename__ = "label_unification_backups"
    __table_args__ = (
        Index("ix_label_unif_backups_client_entity", "client_id", "entity_type", "entity_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    entity_type = Column(String(20), nullable=False)  # lead | conversation | chat_label
    entity_id = Column(Integer, nullable=False)
    original_value = Column(Text, nullable=True)  # JSON serializado do valor anterior
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
