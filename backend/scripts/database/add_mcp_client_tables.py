"""
Script de migração idempotente para criar a tabela `mcp_servers` e a coluna
`webhook_event_mappings.mcp_actions` (PostgreSQL e SQLite).
"""

import os
import sys

from sqlalchemy import text

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from core.logger import setup_logger  # noqa: E402
from database import engine  # noqa: E402

logger = setup_logger("migrate_mcp_client")


def run_migration(target_engine=None) -> None:
    """Executa a migração idempotente de McpServer e mcp_actions."""
    eng = target_engine or engine
    dialect = eng.dialect.name
    logger.info(f"🔄 Iniciando migração MCP Client (dialect={dialect})...")

    with eng.connect() as conn:
        if dialect == "sqlite":
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS mcp_servers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id INTEGER NOT NULL REFERENCES clients(id),
                    name VARCHAR(100) NOT NULL,
                    url VARCHAR(500) NOT NULL,
                    auth_type VARCHAR(30) NOT NULL DEFAULT 'api_key',
                    auth_header VARCHAR(100) DEFAULT 'X-API-Key',
                    auth_token_encrypted TEXT,
                    timeout_seconds INTEGER NOT NULL DEFAULT 15,
                    is_active BOOLEAN NOT NULL DEFAULT 1,
                    cached_tools JSON,
                    last_synced_at DATETIME,
                    last_error TEXT,
                    created_at DATETIME,
                    updated_at DATETIME
                )
            """))
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_mcp_servers_client_id ON mcp_servers (client_id)"
            ))
            cols = [row[1] for row in conn.execute(text("PRAGMA table_info(webhook_event_mappings)")).fetchall()]
            if "mcp_actions" not in cols:
                conn.execute(text("ALTER TABLE webhook_event_mappings ADD COLUMN mcp_actions JSON"))
        else:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS mcp_servers (
                    id SERIAL PRIMARY KEY,
                    client_id INTEGER NOT NULL REFERENCES clients(id),
                    name VARCHAR(100) NOT NULL,
                    url VARCHAR(500) NOT NULL,
                    auth_type VARCHAR(30) NOT NULL DEFAULT 'api_key',
                    auth_header VARCHAR(100) DEFAULT 'X-API-Key',
                    auth_token_encrypted TEXT,
                    timeout_seconds INTEGER NOT NULL DEFAULT 15,
                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    cached_tools JSONB,
                    last_synced_at TIMESTAMPTZ,
                    last_error TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                )
            """))
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_mcp_servers_client_id ON mcp_servers (client_id)"
            ))
            conn.execute(text(
                "ALTER TABLE webhook_event_mappings ADD COLUMN IF NOT EXISTS mcp_actions JSONB"
            ))

        conn.commit()
    logger.info("✅ Migração MCP Client concluída com sucesso.")


if __name__ == "__main__":
    run_migration()
