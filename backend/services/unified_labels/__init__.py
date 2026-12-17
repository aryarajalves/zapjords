"""Cadastro único de etiquetas: etiqueta do contato e etiqueta da conversa são a mesma coisa."""
from .helpers import DEFAULT_LABEL_COLOR, UNIFIED_MARKER_KEY, label_key
from .merge import is_client_unified, unify_all_pending_clients, unify_client_labels
from .sync import SKIP_SYNC_FLAG, register_label_names, sync_bulk_lead_tag_changes

__all__ = [
    "DEFAULT_LABEL_COLOR",
    "UNIFIED_MARKER_KEY",
    "SKIP_SYNC_FLAG",
    "label_key",
    "is_client_unified",
    "register_label_names",
    "sync_bulk_lead_tag_changes",
    "unify_all_pending_clients",
    "unify_client_labels",
]
from . import crm_trigger  # noqa: E402,F401  (registra o gatilho de etiqueta do CRM)
from .operations import replace_label_everywhere  # noqa: E402
from .usage import (  # noqa: E402
    apply_label_in_configs,
    collect_label_usages,
    count_contacts_by_label,
    rename_label_in_configs,
    usages_for,
)
