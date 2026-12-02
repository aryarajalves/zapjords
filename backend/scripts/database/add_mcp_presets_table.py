"""
Script de migração idempotente para criar a tabela `mcp_presets`
no PostgreSQL e no SQLite.
"""

import os
import sys

from sqlalchemy import text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database import engine  # noqa: E402


def run_migration():
    dialect = engine.dialect.name
    with engine.begin() as conn:
        if dialect == "postgresql":
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS mcp_presets (
                        id SERIAL PRIMARY KEY,
                        client_id INTEGER NOT NULL REFERENCES clients(id),
                        name VARCHAR(120) NOT NULL,
                        description VARCHAR(300),
                        mcp_actions JSONB NOT NULL DEFAULT '[]'::jsonb,
                        default_delivery_mode VARCHAR(20) NOT NULL DEFAULT 'template',
                        template_name VARCHAR(150),
                        template_language VARCHAR(20) DEFAULT 'pt_BR',
                        template_variables JSONB,
                        free_message_template TEXT,
                        save_private_note BOOLEAN NOT NULL DEFAULT TRUE,
                        is_active BOOLEAN NOT NULL DEFAULT TRUE,
                        created_by_user_id INTEGER REFERENCES users(id),
                        created_at TIMESTAMPTZ DEFAULT NOW(),
                        updated_at TIMESTAMPTZ DEFAULT NOW()
                    );
                    """
                )
            )
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_mcp_presets_client_id ON mcp_presets (client_id);"))
        else:
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS mcp_presets (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        client_id INTEGER NOT NULL REFERENCES clients(id),
                        name VARCHAR(120) NOT NULL,
                        description VARCHAR(300),
                        mcp_actions JSON NOT NULL DEFAULT '[]',
                        default_delivery_mode VARCHAR(20) NOT NULL DEFAULT 'template',
                        template_name VARCHAR(150),
                        template_language VARCHAR(20) DEFAULT 'pt_BR',
                        template_variables JSON,
                        free_message_template TEXT,
                        save_private_note BOOLEAN NOT NULL DEFAULT 1,
                        is_active BOOLEAN NOT NULL DEFAULT 1,
                        created_by_user_id INTEGER REFERENCES users(id),
                        created_at DATETIME,
                        updated_at DATETIME
                    );
                    """
                )
            )
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_mcp_presets_client_id ON mcp_presets (client_id);"))
    print("✅ Migração da tabela mcp_presets concluída com sucesso!")


if __name__ == "__main__":
    run_migration()
