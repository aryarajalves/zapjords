"""
Migration: create task_board_columns, task_board_cards, and task_board_comments tables
Run once: python backend/scripts/database/add_task_board_tables.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from database import Base, engine
import models  # noqa: F401 - garante registro de todos os models no Base.metadata


def run():
    try:
        tables = [
            models.TaskBoardColumn.__table__,
            models.TaskBoardCard.__table__,
            models.TaskBoardComment.__table__,
        ]
        Base.metadata.create_all(bind=engine, tables=tables, checkfirst=True)
        print("✅ Tabelas task_board_columns, task_board_cards e task_board_comments criadas/validadas com sucesso.")
    except Exception as e:
        print(f"⚠️ Erro na migração do Quadro de Tarefas: {e}")


if __name__ == "__main__":
    run()
