from sqlalchemy import Column, DateTime, Float, ForeignKey, Index, Integer, JSON, String
from sqlalchemy.sql import func

from .base import Base


class SystemHealthAudit(Base):
    """Histórico de auditorias completas da plataforma (Banco, SQL, Integrações e UI)."""

    __tablename__ = "system_health_audits"
    __table_args__ = (
        Index("ix_system_health_audits_created_id", "created_at", "id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    trigger_type = Column(String(20), nullable=False, default="manual", index=True)
    status = Column(String(20), nullable=False, default="ok", index=True)
    triggered_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    duration_ms = Column(Integer, nullable=False, default=0)
    error_count = Column(Integer, nullable=False, default=0)
    warning_count = Column(Integer, nullable=False, default=0)
    avg_db_query_ms = Column(Float, nullable=False, default=0.0)
    max_db_query_ms = Column(Float, nullable=False, default=0.0)
    total_sql_queries = Column(Integer, nullable=False, default=0)
    issues_json = Column(JSON, nullable=False, default=list)
    perf_metrics_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
