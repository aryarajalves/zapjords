"""Helper para resolver a URL base da Meta Graph API (oficial ou Mock local)."""
import os

from config_loader import get_setting

OFFICIAL_META_GRAPH_URL = "https://graph.facebook.com"


def get_meta_graph_base_url() -> str:
    """
    Retorna a URL base da Meta Graph API.
    Usa META_MOCK_URL apenas quando a variável está configurada no ambiente
    e o toggle global `USE_META_MOCK` está ativado ('true').
    """
    mock_url = os.getenv("META_MOCK_URL", "").strip().rstrip("/")
    if not mock_url:
        return OFFICIAL_META_GRAPH_URL

    use_mock = str(get_setting("USE_META_MOCK", "false") or "false").strip().lower()
    if use_mock in ("true", "1", "yes"):
        return mock_url

    return OFFICIAL_META_GRAPH_URL
