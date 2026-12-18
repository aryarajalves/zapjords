import os
import httpx
import asyncio
import random
import uuid
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, timezone, timedelta
from core.logger import setup_logger
from config_loader import get_setting, get_settings

# Importando os novos clientes modulares
from core.clients.whatsapp.client import WhatsAppClient as ModularWhatsAppClient

logger = setup_logger("AtendimentoClientFacade")

class ChatwootClient:
    """
    Fachada de envio pelo WhatsApp (Meta). O nome ficou por compatibilidade:
    o Chatwoot foi desativado e esta classe não faz mais nenhuma chamada a ele.
    Delega as chamadas ao ModularWhatsAppClient.
    Se SIMULATE_MESSAGING estiver ativo (via env var), simula as requisições
    sem dispará-las de verdade.
    """
    def __init__(self, account_id: str = None, client_id: int = None):
        self.client_id = client_id
        self._wa = ModularWhatsAppClient(client_id=client_id)
        self.settings = get_settings(client_id=client_id)

        # Configurações de Simulação
        sim_env = os.getenv("SIMULATE_MESSAGING", "false").strip().lower()
        self.simulate = sim_env in ("true", "1", "yes")

        sim_rl = os.getenv("SIMULATE_CHATWOOT_RATELIMIT", "false").strip().lower()
        self.simulate_ratelimit = sim_rl in ("true", "1", "yes")

    def _maybe_raise_ratelimit(self):
        """Lança um erro simulado de Rate Limit HTTP 429 se ativado."""
        if self.simulate and self.simulate_ratelimit:
            # 10% de probabilidade de simular 429
            if random.random() < 0.10:
                logger.warning("🚨 [SIMULATED RATELIMIT] Disparando erro simulado HTTP 429 (Rate Limit)!")
                request = httpx.Request("POST", "https://simulated.meta.local")
                response = httpx.Response(status_code=429, json={"error": "Too Many Requests (Simulated)"}, request=request)
                raise httpx.HTTPStatusError("Too Many Requests (Simulated)", request=request, response=response)

    async def send_reaction(self, phone_number: str, message_id: str, emoji: str):
        if self.simulate:
            self._maybe_raise_ratelimit()
            await asyncio.sleep(random.uniform(0.01, 0.05))
            logger.info(f"🤖 [MOCK send_reaction] Reagindo com {emoji} na mensagem {message_id} ({phone_number})")
            return {"success": True}
        return await self._wa.send_reaction_official(phone_number, message_id, emoji)


    # --- WhatsApp Methods (Delegated to _wa) ---
    
    async def send_template(self, contact_phone, template_name, template_language="pt_BR", template_components=None, *args, **kwargs):
        # Buscar BSUD correspondente se o contato for um número bruto
        bsud = None
        is_bsud = str(contact_phone).startswith("BR.")
        if self.client_id and contact_phone and not is_bsud:
            try:
                from database import SessionLocal
                import models
                from sqlalchemy import or_
                db = SessionLocal()
                clean_phone = ''.join(filter(str.isdigit, str(contact_phone)))
                suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
                lead = db.query(models.WebhookLead).filter(
                    models.WebhookLead.client_id == self.client_id,
                    or_(
                        models.WebhookLead.phone == clean_phone,
                        models.WebhookLead.phone.like(f"%{suffix}")
                    )
                ).first()
                if lead and lead.bsud:
                    bsud = lead.bsud
                db.close()
            except Exception as e_bsud:
                logger.error(f"❌ Erro ao buscar BSUD do lead: {e_bsud}")

        # Evita conflito se for passado 'components' via kwargs (ex: em disparos em massa)
        components = template_components
        if "components" in kwargs:
            components = kwargs.pop("components")

        if self.simulate:
            self._maybe_raise_ratelimit()
            await asyncio.sleep(random.uniform(0.01, 0.05))
            
            # Simular instabilidade do servidor da Meta com 3% de chance total
            if random.random() < 0.03:
                error_type = random.choice([
                    "(#2) Serviço temporariamente indisponível (Erro do Servidor da Meta)",
                    "(#131000) Algo deu errado (Erro do Servidor da Meta)"
                ])
                logger.warning(f"🤖 [MOCK send_template] Simulado erro do Servidor da Meta para {contact_phone}: {error_type}")
                return {
                    "error": True,
                    "detail": error_type
                }
                
            logger.info(f"🤖 [MOCK send_template] Enviando template {template_name} para {contact_phone}")
            return {
                "messages": [{"id": f"wamid.simulated_{uuid.uuid4().hex}"}]
            }

        # Tenta enviar para o número normal primeiro
        res = await self._wa.send_template(contact_phone, template_name, template_language, components, *args, **kwargs)
        
        # Se falhar imediatamente e tivermos um BSUD mapeado, tenta usar o BSUD
        if (res.get("error") or not res.get("success")) and bsud:
            logger.info(f"⚠️ [BSUD-FALLBACK] Falha imediata ao enviar para {contact_phone}. Tentando BSUD '{bsud}'...")
            res = await self._wa.send_template(bsud, template_name, template_language, components, *args, **kwargs)
            
        return res

    async def get_whatsapp_templates(self, *args, **kwargs):
        if self.simulate:
            return []
        return await self._wa.get_whatsapp_templates(*args, **kwargs)

    async def create_whatsapp_template(self, *args, **kwargs):
        if self.simulate:
            return {"id": random.randint(10000, 99999)}
        return await self._wa.create_whatsapp_template(*args, **kwargs)

    async def edit_whatsapp_template(self, *args, **kwargs):
        if self.simulate:
            return {"success": True}
        return await self._wa.edit_whatsapp_template(*args, **kwargs)

    async def update_template_status(self, *args, **kwargs):
        if self.simulate:
            return {"success": True}
        return await self._wa.update_template_status(*args, **kwargs)

    async def delete_whatsapp_template(self, *args, **kwargs):
        if self.simulate:
            return {"success": True}
        return await self._wa.delete_whatsapp_template(*args, **kwargs)

    async def send_interactive_poll(self, *args, **kwargs):
        if self.simulate:
            self._maybe_raise_ratelimit()
            return {"messages": [{"id": f"wamid.simulated_{uuid.uuid4().hex}"}]}
        return await self._wa.send_interactive_poll(*args, **kwargs)

    async def upload_media_to_meta(self, *args, **kwargs):
        if self.simulate:
            return {"id": f"simulated_media_id_{random.randint(1000, 9999)}"}
        return await self._wa.upload_media_to_meta(*args, **kwargs)

    async def send_official_audio(self, *args, **kwargs):
        if self.simulate:
            self._maybe_raise_ratelimit()
            return {"messages": [{"id": f"wamid.simulated_{uuid.uuid4().hex}"}]}
        return await self._wa.send_official_audio(*args, **kwargs)

    async def send_audio_official(self, *args, **kwargs):
        if self.simulate:
            self._maybe_raise_ratelimit()
            return {"messages": [{"id": f"wamid.simulated_{uuid.uuid4().hex}"}]}
        return await self._wa.send_audio_official(*args, **kwargs)

    async def send_text_official(self, *args, **kwargs):
        if self.simulate:
            self._maybe_raise_ratelimit()
            return {"messages": [{"id": f"wamid.simulated_{uuid.uuid4().hex}"}]}
        return await self._wa.send_text_official(*args, **kwargs)

    async def send_image_official(self, *args, **kwargs):
        if self.simulate:
            self._maybe_raise_ratelimit()
            return {"messages": [{"id": f"wamid.simulated_{uuid.uuid4().hex}"}]}
        return await self._wa.send_image_official(*args, **kwargs)

    async def send_video_official(self, *args, **kwargs):
        if self.simulate:
            self._maybe_raise_ratelimit()
            return {"messages": [{"id": f"wamid.simulated_{uuid.uuid4().hex}"}]}
        return await self._wa.send_video_official(*args, **kwargs)

    async def send_document_official(self, *args, **kwargs):
        if self.simulate:
            self._maybe_raise_ratelimit()
            return {"messages": [{"id": f"wamid.simulated_{uuid.uuid4().hex}"}]}
        return await self._wa.send_document_official(*args, **kwargs)

    async def send_text_direct(self, *args, **kwargs):
        if self.simulate:
            self._maybe_raise_ratelimit()
            return {"messages": [{"id": f"wamid.simulated_{uuid.uuid4().hex}"}]}
        return await self._wa.send_text_direct(*args, **kwargs)

    async def send_interactive_buttons(self, *args, **kwargs):
        if self.simulate:
            self._maybe_raise_ratelimit()
            return {"messages": [{"id": f"wamid.simulated_{uuid.uuid4().hex}"}]}
        return await self._wa.send_interactive_buttons(*args, **kwargs)

