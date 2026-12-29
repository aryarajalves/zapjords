import os
from sqlalchemy import create_engine, inspect, text

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql://postgres:postgres@zapvoice-postgres:5432/zapvoice"


def migrate(target_engine=None):
    """
    Adiciona as colunas de Template de E-mail Alternativo no fallback MCP em webhook_event_mappings:
      - webhook_event_mappings.mcp_fallback_email_template_id (INTEGER NULL)
      - webhook_event_mappings.mcp_fallback_email_subject (VARCHAR NULL)
    Idempotente para PostgreSQL e SQLite.
    """
    engine = target_engine or create_engine(DATABASE_URL)
    is_postgres = engine.dialect.name == "postgresql"
    inspector = inspect(engine)

    with engine.begin() as conn:
        if "webhook_event_mappings" in inspector.get_table_names():
            cols = [c["name"] for c in inspector.get_columns("webhook_event_mappings")]
            if "mcp_fallback_email_template_id" not in cols:
                col_sql = (
                    "INTEGER REFERENCES email_templates(id) ON DELETE SET NULL"
                    if is_postgres
                    else "INTEGER"
                )
                conn.execute(
                    text(
                        f"ALTER TABLE webhook_event_mappings ADD COLUMN mcp_fallback_email_template_id {col_sql}"
                    )
                )
                print("Coluna 'mcp_fallback_email_template_id' adicionada em 'webhook_event_mappings'.")
            else:
                print("Coluna 'mcp_fallback_email_template_id' já existe em 'webhook_event_mappings'.")

            if "mcp_fallback_email_subject" not in cols:
                conn.execute(
                    text("ALTER TABLE webhook_event_mappings ADD COLUMN mcp_fallback_email_subject VARCHAR")
                )
                print("Coluna 'mcp_fallback_email_subject' adicionada em 'webhook_event_mappings'.")
            else:
                print("Coluna 'mcp_fallback_email_subject' já existe em 'webhook_event_mappings'.")


if __name__ == "__main__":
    migrate()
