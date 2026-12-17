"""
Migration: adiciona a coluna sales_deals.purchased_at (data real da compra vinda do webhook)
e preenche os cards antigos a partir do histórico de webhooks de compra aprovada.

O startup da API já cria a coluna sozinho (auto_migrate); este script existe para rastreio
e para rodar o preenchimento dos cards antigos. Idempotente.

Uso:
  docker exec zapvoice_app python /app/scripts/database/add_deal_purchased_at.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from sqlalchemy import text, inspect

from database import SessionLocal, engine
from core.logger import setup_logger
from services.crm_modules.crm_purchase_backfill import backfill_deals_purchased_at

logger = setup_logger("migration_add_deal_purchased_at")


def run_migration():
    logger.info("🚀 Iniciando migração: sales_deals.purchased_at")
    columns = [c["name"] for c in inspect(engine).get_columns("sales_deals")]
    if "purchased_at" not in columns:
        col_type = "TIMESTAMP WITH TIME ZONE" if engine.dialect.name == "postgresql" else "DATETIME"
        with engine.begin() as conn:
            conn.execute(text(f"ALTER TABLE sales_deals ADD COLUMN purchased_at {col_type} NULL"))
        logger.info("➕ Coluna purchased_at criada em sales_deals")

    db = SessionLocal()
    try:
        updated = backfill_deals_purchased_at(db)
        logger.info(f"✅ Migração concluída. Cards com data real da compra preenchida: {updated}")
    except Exception as err:
        db.rollback()
        logger.error(f"❌ Falha ao preencher purchased_at dos cards antigos: {err}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_migration()
