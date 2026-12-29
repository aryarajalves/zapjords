import os
from sqlalchemy import create_engine, inspect, text

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql://postgres:postgres@zapvoice-postgres:5432/zapvoice"


def migrate(target_engine=None):
    """
    Adiciona a coluna de encaminhamento para o LucroAds em webhook_event_mappings:
      - webhook_event_mappings.lucroads_active (BOOLEAN DEFAULT FALSE NOT NULL)
    Idempotente para PostgreSQL e SQLite.
    """
    engine = target_engine or create_engine(DATABASE_URL)
    is_postgres = engine.dialect.name == "postgresql"
    inspector = inspect(engine)

    with engine.begin() as conn:
        if "webhook_event_mappings" in inspector.get_table_names():
            cols = [c["name"] for c in inspector.get_columns("webhook_event_mappings")]
            if "lucroads_active" not in cols:
                default_clause = "DEFAULT FALSE NOT NULL" if is_postgres else "DEFAULT 0 NOT NULL"
                conn.execute(
                    text(
                        f"ALTER TABLE webhook_event_mappings ADD COLUMN lucroads_active BOOLEAN {default_clause}"
                    )
                )
                print("Coluna 'lucroads_active' adicionada em 'webhook_event_mappings'.")
            else:
                print("Coluna 'lucroads_active' já existe em 'webhook_event_mappings'.")


if __name__ == "__main__":
    migrate()
