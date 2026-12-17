from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.sql import func

from database import Base


class LabelFolder(Base):
    """
    Pasta para organizar etiquetas do cadastro único (um nível só, sem subpastas).
    Uma etiqueta pode estar em várias pastas (ver LabelFolderItem).
    """
    __tablename__ = "label_folders"
    __table_args__ = (
        Index("ix_label_folders_client_position", "client_id", "position"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(60), nullable=False)
    position = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class LabelFolderItem(Base):
    """Etiqueta (chat_labels) dentro de uma pasta. Muitos-para-muitos."""
    __tablename__ = "label_folder_items"
    __table_args__ = (
        UniqueConstraint("folder_id", "label_id", name="uq_label_folder_items_folder_label"),
        Index("ix_label_folder_items_client_label", "client_id", "label_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    folder_id = Column(Integer, ForeignKey("label_folders.id", ondelete="CASCADE"), nullable=False, index=True)
    label_id = Column(Integer, ForeignKey("chat_labels.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
