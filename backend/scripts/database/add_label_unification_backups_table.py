"""
Migration: cria a tabela label_unification_backups (cópia do valor anterior das
etiquetas antes da junção contato + conversa) e, opcionalmente, roda a junção.

O startup da API já cria a tabela (auto_migrate) e roda a junção sozinho; este
script existe para rastreio e para rodar manualmente se preciso.

Uso:
  python backend/scripts/database/add_label_unification_backups_table.py
  python backend/scripts/database/add_label_unification_backups_table.py --unificar
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from sqlalchemy import text

from database import SessionLocal

POSTGRES_DDL = (
    """
    CREATE TABLE IF NOT EXISTS label_unification_backups (
        id SERIAL PRIMARY KEY,
        client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
        entity_type VARCHAR(20) NOT NULL,
        entity_id INTEGER NOT NULL,
        original_value TEXT,
        created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_label_unification_backups_id ON label_unification_backups (id)",
    "CREATE INDEX IF NOT EXISTS ix_label_unification_backups_client_id ON label_unification_backups (client_id)",
    "CREATE INDEX IF NOT EXISTS ix_label_unif_backups_client_entity ON label_unification_backups (client_id, entity_type, entity_id)",
)

SQLITE_DDL = (
    """
    CREATE TABLE IF NOT EXISTS label_unification_backups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
        entity_type VARCHAR(20) NOT NULL,
        entity_id INTEGER NOT NULL,
        original_value TEXT,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_label_unif_backups_client_entity ON label_unification_backups (client_id, entity_type, entity_id)",
)


def run(unificar: bool = False):
    db = SessionLocal()
    try:
        ddl = POSTGRES_DDL if db.bind.dialect.name == "postgresql" else SQLITE_DDL
        for stmt in ddl:
            db.execute(text(stmt))
        db.commit()
        print("[OK] Tabela label_unification_backups pronta.")
    finally:
        db.close()

    if unificar:
        from services.unified_labels import unify_all_pending_clients
        total = unify_all_pending_clients()
        print(f"[OK] Junção de etiquetas aplicada em {total} cliente(s).")


if __name__ == "__main__":
    run(unificar="--unificar" in sys.argv)
