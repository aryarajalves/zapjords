"""
Script de migração idempotente para adicionar as colunas de template alternativo
de fallback MCP em `webhook_event_mappings` (PostgreSQL e SQLite).
"""

import os
import sys

from sqlalchemy import text

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from core.logger import setup_logger  # noqa: E402
from database import engine  # noqa: E402

logger = setup_logger("migrate_mcp_fallback_template")


def run_migration(target_engine=None) -> None:
    """Adiciona colunas de template alternativo MCP em webhook_event_mappings."""
    eng = target_engine or engine
    dialect = eng.dialect.name
    logger.info(f"🔄 Iniciando migração MCP Fallback Template (dialect={dialect})...")

    with eng.connect() as conn:
        if dialect == "sqlite":
            cols = [
                row[1]
                for row in conn.execute(text("PRAGMA table_info(webhook_event_mappings)")).fetchall()
            ]
            if "mcp_fallback_template_id" not in cols:
                conn.execute(text("ALTER TABLE webhook_event_mappings ADD COLUMN mcp_fallback_template_id BIGINT"))
            if "mcp_fallback_template_name" not in cols:
                conn.execute(text("ALTER TABLE webhook_event_mappings ADD COLUMN mcp_fallback_template_name VARCHAR"))
            if "mcp_fallback_variables_mapping" not in cols:
                conn.execute(text("ALTER TABLE webhook_event_mappings ADD COLUMN mcp_fallback_variables_mapping JSON"))
            if "mcp_fallback_button_actions" not in cols:
                conn.execute(text("ALTER TABLE webhook_event_mappings ADD COLUMN mcp_fallback_button_actions JSON"))
        else:
            conn.execute(text(
                "ALTER TABLE webhook_event_mappings ADD COLUMN IF NOT EXISTS mcp_fallback_template_id BIGINT"
            ))
            conn.execute(text(
                "ALTER TABLE webhook_event_mappings ADD COLUMN IF NOT EXISTS mcp_fallback_template_name VARCHAR"
            ))
            conn.execute(text(
                "ALTER TABLE webhook_event_mappings ADD COLUMN IF NOT EXISTS mcp_fallback_variables_mapping JSONB"
            ))
            conn.execute(text(
                "ALTER TABLE webhook_event_mappings ADD COLUMN IF NOT EXISTS mcp_fallback_button_actions JSONB"
            ))

        conn.commit()
    logger.info("✅ Migração MCP Fallback Template concluída com sucesso.")


if __name__ == "__main__":
    run_migration()
