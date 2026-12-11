"""
Migration: create task_board_tools table and add tool_id, tool_name, tool_color to task_board_cards
Run once: python backend/scripts/database/add_task_board_tools.py
"""
import os
import sys

from sqlalchemy import inspect, text

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from database import Base, engine
import models  # noqa: F401 - garante registro de todos os models no Base.metadata


def run():
    try:
        Base.metadata.create_all(
            bind=engine,
            tables=[models.TaskBoardTool.__table__],
            checkfirst=True,
        )
        inspector = inspect(engine)
        existing_cols = {c["name"] for c in inspector.get_columns("task_board_cards")}
        alter_statements = {
            "tool_id": "ALTER TABLE task_board_cards ADD COLUMN tool_id INTEGER REFERENCES task_board_tools(id) ON DELETE SET NULL",
            "tool_name": "ALTER TABLE task_board_cards ADD COLUMN tool_name VARCHAR(80)",
            "tool_color": "ALTER TABLE task_board_cards ADD COLUMN tool_color VARCHAR(30)",
        }
        with engine.connect() as conn:
            for col_name, ddl in alter_statements.items():
                if col_name not in existing_cols:
                    conn.execute(text(ddl))
                    conn.commit()
        print("✅ Tabela task_board_tools e colunas de ferramenta em task_board_cards validadas com sucesso.")
    except Exception as e:
        print(f"⚠️ Erro na migração de ferramentas do Quadro de Tarefas: {e}")


if __name__ == "__main__":
    run()
