"""
Migração: adiciona a coluna followups (JSON/JSONB) em recurring_triggers.
Guarda as etapas de follow-up de um disparo recorrente, recriadas a cada execução.
Idempotente. Rodar: python backend/scripts/database/add_recurring_followups_column.py
(também é criada sozinha no startup pelo auto_migrate do database.py)
"""
import os
import sys

from sqlalchemy import text, inspect

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from database import engine  # noqa: E402


def run():
    inspector = inspect(engine)
    columns = [c["name"] for c in inspector.get_columns("recurring_triggers")]
    if "followups" in columns:
        print("[OK] Coluna recurring_triggers.followups já existe.")
        return
    col_type = "JSONB" if engine.dialect.name == "postgresql" else "JSON"
    with engine.begin() as conn:
        conn.execute(text(f"ALTER TABLE recurring_triggers ADD COLUMN followups {col_type}"))
    print("[OK] Coluna recurring_triggers.followups criada.")


if __name__ == "__main__":
    run()
