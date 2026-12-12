"""
Migration: create system_health_audits table for Platform Health Audit
Run once: python backend/scripts/database/add_system_health_audits_table.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from database import Base, engine
import models  # noqa: F401 - garante registro dos models no Base.metadata


def run():
    try:
        tables = [models.SystemHealthAudit.__table__]
        Base.metadata.create_all(bind=engine, tables=tables, checkfirst=True)
        print("✅ Tabela system_health_audits criada/validada com sucesso.")
    except Exception as e:
        print(f"⚠️ Erro na migração da Auditoria de Plataforma: {e}")


if __name__ == "__main__":
    run()
