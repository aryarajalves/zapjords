"""Script de migração idempotente para adicionar colunas de retentativa automática em message_status."""
import os
import sys

from sqlalchemy import create_engine, inspect, text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import SQLALCHEMY_DATABASE_URL  # noqa: E402


def run_migration(database_url: str = None):
    url = database_url or SQLALCHEMY_DATABASE_URL
    if not url:
        raise RuntimeError("DATABASE_URL não configurada.")

    engine = create_engine(url)
    inspector = inspect(engine)
    if "message_status" not in inspector.get_table_names():
        print("Tabela message_status não existe ainda; será criada via Base.metadata.create_all.")
        return

    existing_cols = {c["name"] for c in inspector.get_columns("message_status")}
    dialect = engine.dialect.name
    ts_type = "TIMESTAMP WITH TIME ZONE" if dialect == "postgresql" else "DATETIME"

    columns_to_add = [
        ("retry_count", "INTEGER DEFAULT 0 NOT NULL"),
        ("max_retries", "INTEGER DEFAULT 3 NOT NULL"),
        ("next_retry_at", f"{ts_type} NULL"),
    ]

    with engine.begin() as conn:
        for col_name, col_def in columns_to_add:
            if col_name not in existing_cols:
                if dialect == "sqlite":
                    conn.execute(text(f'ALTER TABLE "message_status" ADD COLUMN "{col_name}" {col_def}'))
                else:
                    conn.execute(text(f'ALTER TABLE "message_status" ADD COLUMN IF NOT EXISTS "{col_name}" {col_def}'))

        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_message_status_next_retry_at ON message_status (next_retry_at)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_message_status_retry_queue ON message_status (status, next_retry_at)"))

    print("✅ Migração de colunas de retry em message_status concluída com sucesso.")


if __name__ == "__main__":
    run_migration()
