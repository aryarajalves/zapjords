import os
from sqlalchemy import create_engine, inspect, text

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql://postgres:postgres@zapvoice-postgres:5432/zapvoice"


def migrate():
    engine = create_engine(DATABASE_URL)
    table_name = "webhook_event_mappings"
    dialect_name = engine.dialect.name

    print(f"Conectando ao banco ({dialect_name}) para verificar colunas em '{table_name}'...")
    inspector = inspect(engine)
    if table_name not in inspector.get_table_names():
        print(f"Tabela '{table_name}' não encontrada. Nada a fazer.")
        return

    existing_cols = {c["name"] for c in inspector.get_columns(table_name)}

    with engine.begin() as conn:
        if "is_pinned" not in existing_cols:
            print("Adicionando coluna 'is_pinned'...")
            conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN is_pinned BOOLEAN NOT NULL DEFAULT FALSE"))
        else:
            print("Coluna 'is_pinned' já existe.")

        if "pinned_at" not in existing_cols:
            print("Adicionando coluna 'pinned_at'...")
            col_type = "TIMESTAMP WITH TIME ZONE" if dialect_name == "postgresql" else "DATETIME"
            conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN pinned_at {col_type} NULL"))
        else:
            print("Coluna 'pinned_at' já existe.")

        conn.execute(
            text(
                f"CREATE INDEX IF NOT EXISTS ix_webhook_event_mappings_integ_pinned "
                f"ON {table_name} (integration_id, is_pinned, pinned_at)"
            )
        )
        print("Índice 'ix_webhook_event_mappings_integ_pinned' garantido.")


if __name__ == "__main__":
    migrate()
