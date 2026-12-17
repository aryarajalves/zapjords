from .base import user_clients, Base
from .auth import User
from .project import Project
from .client import Client, AppConfig, BlockedContact, ContactWindow, RestingContact
from .funnel import Funnel, WebhookConfig, WebhookEvent
from .invitation import UserInvitation, invitation_clients
from .backup import BackupConfig, BackupMetadata
from .instagram_automation import InstagramAutomation, InstagramLog
from .import_history import ContactImportHistory
from .import_row_result import ImportRowResult
from .chat import ChatConversation, ChatMessage
from .trigger import (
    ScheduledTrigger,
    TriggerFolder,
    MessageStatus,
    WebhookIntegration,
    WebhookEventMapping,
    WebhookHistory,
    WhatsAppTemplateCache,
    GlobalVariable,
    WebhookLead,
    ContactTemplateHistory,
    RecurringTrigger,
    StatusInfo,
    ProductStatus,
    RouletteLog,
    RoundRobinState,
    HotLead
)
from .uploaded_media import UploadedMedia
from .api_key import ApiKey, ApiKeyUsageLog, McpDispatchDraft
from .chat_label import ChatLabel
from .label_unification_backup import LabelUnificationBackup
from .label_folder import LabelFolder, LabelFolderItem
from .checkout_presell import CheckoutConfig, CheckoutLead
from .capture_page import CapturePageConfig, CapturePageLead
from .email import EmailConfig, EmailTemplate, EmailDispatch, EmailInbound, EmailFunnel, EmailFunnelExecution
from .payment_monitor import WabaPaymentCheck
from .quick_message import QuickMessage
from .dispatch_log import DispatchLog
from .verification_code import EmailVerificationCode
from .password_reset_token import PasswordResetToken
from .crm import SalesPipeline, SalesPipelineStage, SalesDeal, CRMProduct
from .infrastructure import InfrastructureAlertConfig, InfrastructurePeakLog
from .ai_usage import AIUsageLog
from .ai_prompt_preset import AIPromptPreset
from .mcp_server import McpServer
from .mcp_preset import McpPreset
from .task_board import TaskBoardColumn, TaskBoardCard, TaskBoardComment, TaskBoardTool
from .chat_auto_tag_rule import ChatAutoTagRule
from .system_audit import SystemHealthAudit

# This allows importing all models from the models package
__all__ = [
    "AIPromptPreset",
    "AIUsageLog",
    "McpServer",
    "McpPreset",
    "TaskBoardColumn",
    "TaskBoardCard",
    "TaskBoardComment",
    "TaskBoardTool",
    "ChatAutoTagRule",
    "SystemHealthAudit",
    "Base",
    "user_clients",
    "User",
    "SalesPipeline",
    "SalesPipelineStage",
    "SalesDeal",
    "CRMProduct",
    "InfrastructureAlertConfig",
    "InfrastructurePeakLog",
    "EmailVerificationCode",
    "PasswordResetToken",
    "Project",
    "Client",
    "DispatchLog",
    "AppConfig",
    "BlockedContact",
    "ContactWindow",
    "RestingContact",
    "Funnel",
    "WebhookConfig",
    "WebhookEvent",
    "UserInvitation",
    "invitation_clients",
    "InstagramAutomation",
    "InstagramLog",
    "ScheduledTrigger",
    "TriggerFolder",
    "MessageStatus",
    "WebhookIntegration",
    "WebhookEventMapping",
    "WebhookHistory",
    "WhatsAppTemplateCache",
    "GlobalVariable",
    "WebhookLead",
    "ContactTemplateHistory",
    "RecurringTrigger",
    "StatusInfo",
    "ProductStatus",
    "RouletteLog",
    "RoundRobinState",
    "HotLead",
    "UploadedMedia",
    "ApiKey",
    "ApiKeyUsageLog", "McpDispatchDraft",
    "ChatLabel",
    "LabelUnificationBackup",
    "LabelFolder",
    "LabelFolderItem",
    "CheckoutConfig",
    "CheckoutLead",
    "CapturePageConfig",
    "CapturePageLead",
    "EmailConfig",
    "EmailTemplate",
    "EmailDispatch",
    "EmailInbound",
    "WabaPaymentCheck",
    "BackupConfig",
    "BackupMetadata",
    "ContactImportHistory",
    "ImportRowResult",
    "ChatConversation",
    "ChatMessage",
    "QuickMessage",
]

# Sincronia automática etiqueta do contato <-> etiqueta da conversa (cadastro único)
from services.unified_labels import sync as _unified_labels_sync  # noqa: E402,F401
