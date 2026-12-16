import os
from sqlalchemy import create_engine, inspect, text

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql://postgres:postgres@zapvoice-postgres:5432/zapvoice"


def migrate(target_engine=None):
    """
    Adiciona colunas de Teste A/B e Proteção Utilidade -> Marketing em webhook_event_mappings:
      - webhook_event_mappings.ab_test_config (JSONB / JSON)
      - webhook_event_mappings.abort_on_utility_to_marketing (BOOLEAN DEFAULT TRUE NOT NULL)
    Idempotente para PostgreSQL e SQLite.
    """
    engine = target_engine or create_engine(DATABASE_URL)
    is_postgres = engine.dialect.name == "postgresql"
    inspector = inspect(engine)

    with engine.begin() as conn:
        if "webhook_event_mappings" in inspector.get_table_names():
            cols = [c["name"] for c in inspector.get_columns("webhook_event_mappings")]
            if "ab_test_config" not in cols:
                col_type = "JSONB" if is_postgres else "JSON"
                conn.execute(text(f"ALTER TABLE webhook_event_mappings ADD COLUMN ab_test_config {col_type}"))
                print("Coluna 'ab_test_config' adicionada em 'webhook_event_mappings'.")
            else:
                print("Coluna 'ab_test_config' já existe em 'webhook_event_mappings'.")

            if "abort_on_utility_to_marketing" not in cols:
                default_clause = "DEFAULT TRUE NOT NULL" if is_postgres else "DEFAULT 1 NOT NULL"
                conn.execute(
                    text(
                        f"ALTER TABLE webhook_event_mappings ADD COLUMN abort_on_utility_to_marketing BOOLEAN {default_clause}"
                    )
                )
                print("Coluna 'abort_on_utility_to_marketing' adicionada em 'webhook_event_mappings'.")
            else:
                print("Coluna 'abort_on_utility_to_marketing' já existe em 'webhook_event_mappings'.")


if __name__ == "__main__":
    migrate()
