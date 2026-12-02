from fastapi import APIRouter
from services.email_service import send_single_email
from rabbitmq_client import rabbitmq

from .schemas import (
    EmailConfigSchema,
    TestEmailPayload,
    EmailTemplateSchema,
    EmailBulkSendPayload,
    ReplyEmailPayload,
    UnsubscribeConfirmPayload,
)
from .config_templates import (
    router as config_templates_router,
    get_email_config,
    save_email_config,
    send_test_email,
    list_email_templates,
    create_email_template,
    update_email_template,
    delete_email_template,
)
from .dispatches import (
    router as dispatches_router,
    _resolve_recipients,
    create_bulk_email_dispatch,
    list_email_history,
    delete_email_dispatch,
    preview_email_recipients,
)
from .webhooks_inbounds import (
    router as webhooks_inbounds_router,
    receive_email_status_event,
    receive_inbound_email,
    list_email_inbounds,
    mark_inbound_read,
    reply_inbound_email,
)
from .unsubscribe import (
    router as unsubscribe_router,
    render_unsubscribe_page,
    process_unsubscribe,
)

router = APIRouter()
router.include_router(config_templates_router)
router.include_router(dispatches_router)
router.include_router(webhooks_inbounds_router)
router.include_router(unsubscribe_router)

__all__ = [
    "router",
    "send_single_email",
    "rabbitmq",
    "EmailConfigSchema",
    "TestEmailPayload",
    "EmailTemplateSchema",
    "EmailBulkSendPayload",
    "ReplyEmailPayload",
    "UnsubscribeConfirmPayload",
    "get_email_config",
    "save_email_config",
    "send_test_email",
    "list_email_templates",
    "create_email_template",
    "update_email_template",
    "delete_email_template",
    "_resolve_recipients",
    "create_bulk_email_dispatch",
    "list_email_history",
    "delete_email_dispatch",
    "preview_email_recipients",
    "receive_email_status_event",
    "receive_inbound_email",
    "list_email_inbounds",
    "mark_inbound_read",
    "reply_inbound_email",
    "render_unsubscribe_page",
    "process_unsubscribe",
]
