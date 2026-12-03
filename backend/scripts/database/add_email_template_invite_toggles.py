"""
Migration: add auto_create_invite & bussola_auto_create_invite toggle columns to email_templates
Run once: python backend/scripts/database/add_email_template_invite_toggles.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from sqlalchemy import text

from database import SessionLocal


def run():
    db = SessionLocal()
    try:
        dialect = db.bind.dialect.name
        if dialect == "postgresql":
            db.execute(text("""
                ALTER TABLE email_templates
                ADD COLUMN IF NOT EXISTS auto_create_invite BOOLEAN DEFAULT TRUE,
                ADD COLUMN IF NOT EXISTS bussola_auto_create_invite BOOLEAN DEFAULT TRUE;
            """))
        else:
            cols = [
                ("auto_create_invite", "BOOLEAN DEFAULT TRUE"),
                ("bussola_auto_create_invite", "BOOLEAN DEFAULT TRUE"),
            ]
            for col_name, col_type in cols:
                try:
                    db.execute(text(f"ALTER TABLE email_templates ADD COLUMN {col_name} {col_type};"))
                except Exception as col_err:
                    print(f"Nota para SQLite ao adicionar {col_name}: {col_err}")

        db.commit()
        print("✅ Colunas auto_create_invite e bussola_auto_create_invite adicionadas com sucesso em email_templates.")
    except Exception as e:
        print(f"⚠️ Erro na migração: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    run()
