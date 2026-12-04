import httpx

from config_loader import get_setting
from core.clients.whatsapp.media_mixin import _META_MEDIA_CACHE, WhatsAppMediaMixin
from core.clients.whatsapp.messages_mixin import WhatsAppMessagesMixin
from core.clients.whatsapp.meta_url import get_meta_graph_base_url
from core.clients.whatsapp.templates_mixin import WhatsAppTemplatesMixin
from core.logger import setup_logger

logger = setup_logger("WhatsAppClient")


class WhatsAppClient(WhatsAppTemplatesMixin, WhatsAppMessagesMixin, WhatsAppMediaMixin):
    """Cliente oficial da Meta WhatsApp Cloud API."""

    def __init__(self, client_id: int = None):
        self.client_id = client_id

    def _get_setting_raw(self, key: str, default: str = "", client_id: int = None):
        return get_setting(key, default, client_id=client_id if client_id is not None else self.client_id)

    async def _meta_request(self, method: str, path: str, **kwargs):
        wa_phone_id = get_setting("WA_PHONE_NUMBER_ID", "", client_id=self.client_id)
        wa_token = get_setting("WA_ACCESS_TOKEN", "", client_id=self.client_id)
        if not wa_phone_id or not wa_token: return {"error": True, "detail": "Configuração do WhatsApp ausente"}
        url = f"{get_meta_graph_base_url()}/v25.0/{wa_phone_id}/{path}"
        headers = {"Authorization": f"Bearer {wa_token}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.request(method, url, headers=headers, **kwargs)
                if response.status_code not in [200, 201]:
                    err_data = response.json()
                    err_detail = err_data.get("error", {}).get("message", response.text)
                    return {"error": True, "detail": err_detail, "code": err_data.get("error", {}).get("code")}
                return response.json()
            except Exception as e:
                return {"error": True, "detail": str(e)}
