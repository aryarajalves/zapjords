"""
Migration: cria as tabelas label_folders (pastas de etiquetas, um nível só) e
label_folder_items (etiqueta dentro da pasta, muitos-para-muitos).

O startup da API já cria as tabelas sozinho (auto_migrate / create_all); este
script existe para rastreio e para rodar manualmente se preciso. Idempotente.

Uso:
  python backend/scripts/database/add_label_folders_tables.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from sqlalchemy import text

from database import SessionLocal

POSTGRES_DDL = (
    """
    CREATE TABLE IF NOT EXISTS label_folders (
        id SERIAL PRIMARY KEY,
        client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
        name VARCHAR(60) NOT NULL,
        position INTEGER NOT NULL DEFAULT 0,
        created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_label_folders_id ON label_folders (id)",
    "CREATE INDEX IF NOT EXISTS ix_label_folders_client_id ON label_folders (client_id)",
    "CREATE INDEX IF NOT EXISTS ix_label_folders_client_position ON label_folders (client_id, position)",
    """
    CREATE TABLE IF NOT EXISTS label_folder_items (
        id SERIAL PRIMARY KEY,
        client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
        folder_id INTEGER NOT NULL REFERENCES label_folders(id) ON DELETE CASCADE,
        label_id INTEGER NOT NULL REFERENCES chat_labels(id) ON DELETE CASCADE,
        created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
        CONSTRAINT uq_label_folder_items_folder_label UNIQUE (folder_id, label_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_label_folder_items_id ON label_folder_items (id)",
    "CREATE INDEX IF NOT EXISTS ix_label_folder_items_client_id ON label_folder_items (client_id)",
    "CREATE INDEX IF NOT EXISTS ix_label_folder_items_folder_id ON label_folder_items (folder_id)",
    "CREATE INDEX IF NOT EXISTS ix_label_folder_items_client_label ON label_folder_items (client_id, label_id)",
)

SQLITE_DDL = (
    """
    CREATE TABLE IF NOT EXISTS label_folders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
        name VARCHAR(60) NOT NULL,
        position INTEGER NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_label_folders_client_position ON label_folders (client_id, position)",
    """
    CREATE TABLE IF NOT EXISTS label_folder_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
        folder_id INTEGER NOT NULL REFERENCES label_folders(id) ON DELETE CASCADE,
        label_id INTEGER NOT NULL REFERENCES chat_labels(id) ON DELETE CASCADE,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT uq_label_folder_items_folder_label UNIQUE (folder_id, label_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_label_folder_items_client_label ON label_folder_items (client_id, label_id)",
)


def run():
    db = SessionLocal()
    try:
        ddl = POSTGRES_DDL if db.bind.dialect.name == "postgresql" else SQLITE_DDL
        for stmt in ddl:
            db.execute(text(stmt))
        db.commit()
        print("[OK] Tabelas label_folders e label_folder_items prontas.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
