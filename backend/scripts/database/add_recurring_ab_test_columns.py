import os
from sqlalchemy import create_engine, inspect, text

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql://postgres:postgres@zapvoice-postgres:5432/zapvoice"


def migrate(target_engine=None):
    """
    Adiciona colunas de Teste A/B e Proteção Utilidade -> Marketing em recurring_triggers:
      - recurring_triggers.ab_test_config (JSONB / JSON)
      - recurring_triggers.abort_on_utility_to_marketing (BOOLEAN DEFAULT TRUE NOT NULL)
    Idempotente para PostgreSQL e SQLite.
    """
    engine = target_engine or create_engine(DATABASE_URL)
    is_postgres = engine.dialect.name == "postgresql"
    inspector = inspect(engine)

    with engine.begin() as conn:
        if "recurring_triggers" in inspector.get_table_names():
            rt_cols = [c["name"] for c in inspector.get_columns("recurring_triggers")]
            if "ab_test_config" not in rt_cols:
                col_type = "JSONB" if is_postgres else "JSON"
                conn.execute(text(f"ALTER TABLE recurring_triggers ADD COLUMN ab_test_config {col_type}"))
                print("Coluna 'ab_test_config' adicionada em 'recurring_triggers'.")
            else:
                print("Coluna 'ab_test_config' já existe em 'recurring_triggers'.")

            if "abort_on_utility_to_marketing" not in rt_cols:
                default_clause = "DEFAULT TRUE NOT NULL" if is_postgres else "DEFAULT 1 NOT NULL"
                conn.execute(
                    text(
                        f"ALTER TABLE recurring_triggers ADD COLUMN abort_on_utility_to_marketing BOOLEAN {default_clause}"
                    )
                )
                print("Coluna 'abort_on_utility_to_marketing' adicionada em 'recurring_triggers'.")
            else:
                print("Coluna 'abort_on_utility_to_marketing' já existe em 'recurring_triggers'.")


if __name__ == "__main__":
    migrate()
