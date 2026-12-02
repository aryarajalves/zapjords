"""
Migration: add bussola invite limits and multiple profiles columns to email_templates, scheduled_triggers and recurring_triggers
Run once: python backend/scripts/database/add_bussola_invite_limits_all_tables.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from database import SessionLocal
from sqlalchemy import text

TARGET_TABLES = (
    "email_templates",
    "scheduled_triggers",
    "recurring_triggers",
)


def run():
    db = SessionLocal()
    try:
        dialect = db.bind.dialect.name
        if dialect == 'postgresql':
            for table in TARGET_TABLES:
                db.execute(text(f"""
                    ALTER TABLE {table}
                    ADD COLUMN IF NOT EXISTS bussola_access_days INTEGER DEFAULT NULL,
                    ADD COLUMN IF NOT EXISTS bussola_request_limit_mode VARCHAR DEFAULT 'strict',
                    ADD COLUMN IF NOT EXISTS bussola_max_total_requests INTEGER DEFAULT NULL,
                    ADD COLUMN IF NOT EXISTS bussola_daily_request_limit INTEGER DEFAULT NULL,
                    ADD COLUMN IF NOT EXISTS bussola_allow_multiple_profiles BOOLEAN DEFAULT FALSE,
                    ADD COLUMN IF NOT EXISTS bussola_max_extra_profiles INTEGER DEFAULT NULL;
                """))
        else:
            cols = [
                ("bussola_access_days", "INTEGER DEFAULT NULL"),
                ("bussola_request_limit_mode", "VARCHAR DEFAULT 'strict'"),
                ("bussola_max_total_requests", "INTEGER DEFAULT NULL"),
                ("bussola_daily_request_limit", "INTEGER DEFAULT NULL"),
                ("bussola_allow_multiple_profiles", "BOOLEAN DEFAULT 0"),
                ("bussola_max_extra_profiles", "INTEGER DEFAULT NULL"),
            ]
            for table in TARGET_TABLES:
                for col_name, col_type in cols:
                    try:
                        db.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type};"))
                    except Exception as col_err:
                        print(f"Nota para SQLite em {table}.{col_name}: {col_err}")

        db.commit()
        print("✅ Colunas de limites de IA e múltiplos perfis da Bússola adicionadas com sucesso em email_templates, scheduled_triggers e recurring_triggers.")
    except Exception as e:
        print(f"⚠️  Erro na migração: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run()
