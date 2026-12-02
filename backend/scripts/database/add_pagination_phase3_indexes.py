import os
import sys

sys.path.append("/app")
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sqlalchemy import text
from database import SessionLocal
from core.logger import setup_logger

logger = setup_logger("Migration.PaginationPhase3Indexes")

INDEX_DEFINITIONS = [
    # ScheduledTrigger
    ("ix_scheduled_triggers_client_parent_created", "scheduled_triggers (client_id, parent_id, created_at, id)"),
    ("ix_scheduled_triggers_client_integ_created", "scheduled_triggers (client_id, integration_id, parent_id, created_at)"),
    ("ix_scheduled_triggers_client_pinned_created", "scheduled_triggers (client_id, is_pinned, created_at)"),
    ("ix_scheduled_triggers_client_folder_created", "scheduled_triggers (client_id, folder_id, created_at)"),
    # WebhookLead
    ("ix_webhook_leads_client_updated_id", "webhook_leads (client_id, updated_at, id)"),
    ("ix_webhook_leads_project_updated_id", "webhook_leads (project_id, updated_at, id)"),
    ("ix_webhook_leads_client_created", "webhook_leads (client_id, created_at)"),
    # WebhookEvent
    ("ix_webhook_events_webhook_created_id", "webhook_events (webhook_id, created_at, id)"),
    # SalesDeal & SalesDealActivity
    ("ix_sales_deals_client_stage_updated_id", "sales_deals (client_id, stage_id, updated_at, id)"),
    ("ix_sales_deal_activities_client_deal_created_id", "sales_deal_activities (client_id, deal_id, created_at, id)"),
    # ContactImportHistory
    ("ix_contact_import_history_client_created_id", "contact_import_history (client_id, created_at, id)"),
    ("ix_contact_import_history_project_created_id", "contact_import_history (project_id, created_at, id)"),
    # UploadedMedia
    ("ix_uploaded_medias_client_created_id", "uploaded_medias (client_id, created_at, id)"),
    ("ix_uploaded_medias_client_type_created_id", "uploaded_medias (client_id, media_type, created_at, id)"),
    # AIUsageLog
    ("ix_ai_usage_logs_client_created_id", "ai_usage_logs (client_id, created_at, id)"),
]


def upgrade():
    db = SessionLocal()
    logger.info("Iniciando criação de índices compostos secundários para paginação (Fase 3)...")
    created_count = 0
    error_count = 0

    try:
        for index_name, table_expr in INDEX_DEFINITIONS:
            try:
                db.execute(text(f"CREATE INDEX IF NOT EXISTS {index_name} ON {table_expr}"))
                db.commit()
                created_count += 1
                logger.info(f"Índice '{index_name}' criado/validado em {table_expr}.")
            except Exception as exc:
                db.rollback()
                error_count += 1
                logger.error(f"Erro ao criar índice '{index_name}' em {table_expr}: {exc}")
    finally:
        db.close()

    logger.info(f"Migração Fase 3 concluída: {created_count} validados, {error_count} erros.")
    if error_count > 0:
        raise RuntimeError(f"Falha ao criar {error_count} índice(s).")


if __name__ == "__main__":
    upgrade()
