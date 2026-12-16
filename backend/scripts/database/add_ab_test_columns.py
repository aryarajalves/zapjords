import os
from sqlalchemy import create_engine, inspect, text

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql://postgres:postgres@zapvoice-postgres:5432/zapvoice"


def migrate(target_engine=None):
    """
    Adiciona colunas de Teste A/B com failover automático:
      - scheduled_triggers.ab_test_config (JSONB / JSON)
      - message_status.ab_variant (VARCHAR(16)) + índice ix_message_status_trigger_variant
    Idempotente para PostgreSQL e SQLite.
    """
    engine = target_engine or create_engine(DATABASE_URL)
    is_postgres = engine.dialect.name == "postgresql"
    inspector = inspect(engine)

    with engine.begin() as conn:
        # 1. scheduled_triggers.ab_test_config
        if "scheduled_triggers" in inspector.get_table_names():
            st_cols = [c["name"] for c in inspector.get_columns("scheduled_triggers")]
            if "ab_test_config" not in st_cols:
                col_type = "JSONB" if is_postgres else "JSON"
                conn.execute(text(f"ALTER TABLE scheduled_triggers ADD COLUMN ab_test_config {col_type}"))
                print("Coluna 'ab_test_config' adicionada em 'scheduled_triggers'.")
            else:
                print("Coluna 'ab_test_config' já existe em 'scheduled_triggers'.")

        # 2. message_status.ab_variant + índice
        if "message_status" in inspector.get_table_names():
            ms_cols = [c["name"] for c in inspector.get_columns("message_status")]
            if "ab_variant" not in ms_cols:
                conn.execute(text("ALTER TABLE message_status ADD COLUMN ab_variant VARCHAR(16)"))
                print("Coluna 'ab_variant' adicionada em 'message_status'.")
            else:
                print("Coluna 'ab_variant' já existe em 'message_status'.")

            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_message_status_trigger_variant "
                    "ON message_status (trigger_id, ab_variant)"
                )
            )
            print("Índice 'ix_message_status_trigger_variant' garantido em 'message_status'.")


if __name__ == "__main__":
    migrate()
