import re

import httpx

from core.clients.whatsapp.meta_url import get_meta_graph_base_url
from core.logger import setup_logger

logger = setup_logger("WhatsAppClient")


class WhatsAppMessagesMixin:
    """Métodos de envio de mensagens de texto, reações, botões, enquetes e contatos."""

    async def delete_message(self, wa_message_id: str) -> dict:
        """Deleta uma mensagem do WhatsApp para todos os participantes."""
        wa_phone_id = self._get_setting_raw("WA_PHONE_NUMBER_ID", "", client_id=self.client_id)
        wa_token = self._get_setting_raw("WA_ACCESS_TOKEN", "", client_id=self.client_id)

        if not wa_phone_id or not wa_token:
            return {"error": True, "detail": "Configuração do WhatsApp ausente"}

        url = f"{get_meta_graph_base_url()}/v25.0/{wa_phone_id}/messages/{wa_message_id}"
        headers = {"Authorization": f"Bearer {wa_token}"}

        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                resp = await client.delete(url, headers=headers)
                if resp.status_code in (200, 204):
                    return {"success": True}
                return {"error": True, "detail": resp.text}
            except Exception as e:
                return {"error": True, "detail": str(e)}

    async def send_interactive_poll(self, phone_number: str, question: str, options: list):
        # Implementation using button/list fallback as in original
        valid_options = options[:10]
        if not valid_options: return None
        clean_phone = phone_number.strip() if re.search(r'[a-zA-Z]', phone_number) else ''.join(filter(str.isdigit, phone_number))
        
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_phone,
            "type": "interactive",
            "interactive": {}
        }

        if len(valid_options) <= 3:
            buttons = [{"type": "reply", "reply": {"id": f"btn_{i}", "title": opt[:20]}} for i, opt in enumerate(valid_options)]
            payload["interactive"] = {"type": "button", "body": {"text": question[:1024]}, "action": {"buttons": buttons}}
        else:
            rows = [{"id": f"row_{i}", "title": opt[:24]} for i, opt in enumerate(valid_options)]
            payload["interactive"] = {"type": "list", "body": {"text": question[:1024]}, "action": {"button": "Ver Opções", "sections": [{"title": "Opções", "rows": rows}]}}

        return await self._meta_request("POST", "messages", json=payload)

    async def send_text_official(self, phone_number: str, text: str, quoted_message_id: str = None):
        clean_phone = phone_number.strip() if re.search(r'[a-zA-Z]', phone_number) else ''.join(filter(str.isdigit, phone_number))
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_phone,
            "type": "text",
            "text": {"body": text}
        }
        # Se houver mensagem citada, adiciona o contexto para quote reply
        if quoted_message_id:
            payload["context"] = {"message_id": quoted_message_id}
        return await self._meta_request("POST", "messages", json=payload)

    async def send_reaction_official(self, phone_number: str, message_id: str, emoji: str):
        """
        Envia uma reação de emoji a uma mensagem específica do WhatsApp.
        :param phone_number: Número do destinatário
        :param message_id: ID wamid da mensagem no WhatsApp (ex: wamid.HBgM...)
        :param emoji: Emoji da reação (ex: "👍", "❤️", "😂") ou "" para remover
        """
        clean_phone = phone_number.strip() if re.search(r'[a-zA-Z]', phone_number) else ''.join(filter(str.isdigit, phone_number))
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_phone,
            "type": "reaction",
            "reaction": {
                "message_id": message_id,
                "emoji": emoji
            }
        }
        return await self._meta_request("POST", "messages", json=payload)

    async def send_interactive_buttons(self, contact_phone: str, body_text: str, buttons: list):
        to_phone = ''.join(filter(str.isdigit, contact_phone))
        action_buttons = []
        for idx, btn_text in enumerate(buttons[:3]):
            action_buttons.append({"type": "reply", "reply": {"id": f"btn_{idx}", "title": btn_text[:20]}})

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_phone,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body_text},
                "action": {"buttons": action_buttons}
            }
        }
        return await self._meta_request("POST", "messages", json=payload)

    async def send_contact_official(self, to_phone: str, contact_name: str, contact_phone: str):
        """Envia um cartão de contato (vCard nativo) pelo WhatsApp Cloud API."""
        clean_to_phone = ''.join(filter(str.isdigit, to_phone))
        clean_contact_phone = ''.join(filter(str.isdigit, contact_phone))
        
        name_parts = (contact_name or clean_contact_phone).strip().split(' ', 1)
        first_name = name_parts[0]
        last_name = name_parts[1] if len(name_parts) > 1 else ""
        
        formatted_phone = f"+{clean_contact_phone}" if not str(contact_phone).startswith("+") else str(contact_phone)
        
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_to_phone,
            "type": "contacts",
            "contacts": [
                {
                    "name": {
                        "formatted_name": contact_name or clean_contact_phone,
                        "first_name": first_name,
                        "last_name": last_name
                    },
                    "phones": [
                        {
                            "phone": formatted_phone,
                            "type": "CELL",
                            "wa_id": clean_contact_phone
                        }
                    ]
                }
            ]
        }
        return await self._meta_request("POST", "messages", json=payload)

    async def send_text_direct(self, phone_number: str, content: str):
        return await self.send_text_official(phone_number, content)
