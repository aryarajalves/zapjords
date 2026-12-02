import os
import sys

sys.path.append("/app")
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sqlalchemy import text
from database import SessionLocal
from core.logger import setup_logger

logger = setup_logger("Migration.PaginationIndexes")

INDEX_DEFINITIONS = [
    # ChatConversations
    ("ix_chat_conversations_last_message_at", "chat_conversations (last_message_at)"),
    ("ix_chat_conversations_created_at", "chat_conversations (created_at)"),
    ("idx_chat_convo_client_status_time", "chat_conversations (client_id, status, last_message_at)"),
    ("ix_chat_convo_client_pinned_time", "chat_conversations (client_id, pinned, last_message_at)"),
    ("ix_chat_convo_client_phone", "chat_conversations (client_id, phone)"),
    # MessageStatus
    ("ix_message_status_trigger_time_id", "message_status (trigger_id, timestamp, id)"),
    # HotLeads
    ("ix_hot_leads_created_at", "hot_leads (created_at)"),
    ("ix_hot_leads_client_created", "hot_leads (client_id, created_at)"),
    # SalesDeals
    ("ix_sales_deals_status", "sales_deals (status)"),
    ("ix_sales_deals_created_at", "sales_deals (created_at)"),
    ("ix_sales_deals_client_pipeline_stage_created", "sales_deals (client_id, pipeline_id, stage_id, created_at)"),
    ("ix_sales_deals_client_status_created", "sales_deals (client_id, status, created_at)"),
    ("ix_sales_deals_client_phone", "sales_deals (client_id, contact_phone)"),
    # EmailMarketing
    ("ix_email_dispatches_client_created", "email_dispatches (client_id, created_at)"),
    ("ix_email_inbounds_client_created", "email_inbounds (client_id, created_at)"),
    ("ix_email_funnel_executions_status", "email_funnel_executions (status)"),
    ("ix_email_funnel_executions_created_at", "email_funnel_executions (created_at)"),
    ("ix_email_funnel_exec_status_sched", "email_funnel_executions (status, scheduled_for)"),
    ("ix_email_funnel_exec_client_funnel_status", "email_funnel_executions (client_id, funnel_id, status)"),
    ("ix_email_funnel_exec_client_created", "email_funnel_executions (client_id, created_at)"),
    # Instagram
    ("ix_instagram_logs_client_created", "instagram_logs (client_id, created_at)"),
    # Client auxiliary tables
    ("ix_app_config_client_key", "app_config (client_id, key)"),
    ("ix_blocked_contacts_client_created", "blocked_contacts (client_id, created_at)"),
    ("ix_blocked_contacts_client_phone", "blocked_contacts (client_id, phone)"),
    ("ix_contact_windows_client_phone", "contact_windows (client_id, phone)"),
    ("ix_contact_windows_client_last_interaction", "contact_windows (client_id, last_interaction_at)"),
    ("ix_resting_contacts_client_phone_expires", "resting_contacts (client_id, phone, expires_at)"),
    ("ix_resting_contacts_client_created", "resting_contacts (client_id, created_at)"),
]


def upgrade():
    db = SessionLocal()
    logger.info("Iniciando criação de índices de performance para paginação (Fase 1)...")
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

    logger.info(f"Migração de índices concluída: {created_count} validados, {error_count} erros.")
    if error_count > 0:
        raise RuntimeError(f"Falha ao criar {error_count} índice(s).")


if __name__ == "__main__":
    upgrade()
