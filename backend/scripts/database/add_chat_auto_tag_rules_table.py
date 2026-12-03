"""
Migration: create chat_auto_tag_rules table
Run once: python backend/scripts/database/add_chat_auto_tag_rules_table.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from database import Base, engine
import models  # noqa: F401 - garante registro do model no Base.metadata


def run():
    try:
        Base.metadata.create_all(bind=engine, tables=[models.ChatAutoTagRule.__table__], checkfirst=True)
        print("✅ Tabela chat_auto_tag_rules criada/validada com sucesso.")
    except Exception as e:
        print(f"⚠️ Erro na migração de chat_auto_tag_rules: {e}")


if __name__ == "__main__":
    run()
