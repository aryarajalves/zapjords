from datetime import datetime, timezone
import json
import re

import httpx

from core.clients.whatsapp.meta_url import get_meta_graph_base_url
from core.logger import setup_logger

logger = setup_logger("WhatsAppClient")


class WhatsAppTemplatesMixin:
    """Métodos de envio, sincronização, cache e gestão de templates da Meta."""

    async def send_template(self, phone_number: str, template_name: str, language_code: str = "pt_BR", components: list = None):
        wa_phone_id = self._get_setting_raw("WA_PHONE_NUMBER_ID", "", client_id=self.client_id)
        wa_token = self._get_setting_raw("WA_ACCESS_TOKEN", "", client_id=self.client_id)
        
        if not wa_phone_id or not wa_token:
            return {"error": True, "detail": "Configuração do WhatsApp ausente"}
            
        clean_phone = phone_number.strip() if re.search(r'[a-zA-Z]', phone_number) else ''.join(filter(str.isdigit, phone_number))
        url = f"{get_meta_graph_base_url()}/v25.0/{wa_phone_id}/messages"
        headers = {"Authorization": f"Bearer {wa_token}", "Content-Type": "application/json"}
        
        # Self-healing logic for parameters
        components = await self._validate_template_params(template_name, components)
        
        # Resolve any local/S3/B2 media links in components to Meta media IDs
        if components:
            for comp in components:
                params = comp.get("parameters", [])
                for param in params:
                    p_type = param.get("type", "").lower()
                    if p_type in ["image", "video", "document"]:
                        media_data = param.get(p_type) or param.get(p_type.upper())
                        if isinstance(media_data, dict):
                            actual_key = p_type if p_type in param else p_type.upper()
                            await self._resolve_and_upload_media_param(p_type, param[actual_key])

        # Transform and check components (Media, etc)
        send_components = []
        if components:
            for comp in components:
                comp_copy = comp.copy()
                comp_type = comp.get('type', '').lower()
                if comp_type == 'buttons': comp_type = 'button'
                comp_copy['type'] = comp_type
                send_components.append(comp_copy)
        
        payload = {
            "messaging_product": "whatsapp",
            "to": clean_phone,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code},
                "components": send_components
            }
        }
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                logger.info(f"📤 [Meta API] Enviando Template '{template_name}' para {clean_phone}")
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code not in [200, 201]:
                    try:
                        err_data = response.json()
                    except Exception:
                        err_data = {}
                    err_obj = err_data.get("error", {}) if isinstance(err_data, dict) else {}
                    err_msg = err_obj.get("message", response.text)
                    err_details = (err_obj.get("error_data") or {}).get("details")
                    err_detail = f"{err_msg} | Detalhes: {err_details}" if err_details else err_msg
                    logger.error(
                        f"❌ [Meta API Error] Template '{template_name}' falhou! {err_detail} | Components: {send_components}"
                    )
                    return {"error": True, "detail": err_detail, "code": err_obj.get("code")}
                return {**response.json(), "success": True}
            except Exception as e:
                logger.error(f"Error in send_template: {e}")
                return {"error": True, "detail": str(e)}

    async def get_whatsapp_templates(self):
        wa_account_id = self._get_setting_raw("WA_BUSINESS_ACCOUNT_ID", "", client_id=self.client_id)
        wa_token = self._get_setting_raw("WA_ACCESS_TOKEN", "", client_id=self.client_id)
        if not wa_account_id or not wa_token: return []

        url = f"https://graph.facebook.com/v25.0/{wa_account_id}/message_templates?limit=250"
        headers = {"Authorization": f"Bearer {wa_token}", "Content-Type": "application/json"}
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                # Debug log for credentials
                masked_token = (wa_token[:10] + "...") if wa_token else "NONE"
                logger.info(f"🔍 [Meta API] Fetching templates for Client ID: {self.client_id} | WABA: {wa_account_id} | Token: {masked_token}")
                
                response = await client.get(url, headers=headers)
                response.raise_for_status()
                data = response.json()
                raw_list = data.get("data", [])
                
                logger.info(f"📊 [Meta API] Recebidos {len(raw_list)} templates da Meta.")
                
                templates = []
                for t in raw_list:
                    name = t.get("name")
                    status = t.get("status")
                    logger.info(f"🔍 [TEMPLATE_INSPECT] Name: {name} | Status: {status}")

                    body_text = next((c.get("text") for c in t.get("components", []) if c.get("type") == "BODY"), None)
                    templates.append({
                        "name": name,
                        "language": t.get("language"),
                        "category": t.get("category"),
                        "id": t.get("id"),
                        "status": status,
                        "body_text": body_text,
                        "components": t.get("components", [])
                    })
                
                self._update_template_cache(templates)
                return templates
            except Exception as e:
                logger.error(f"Error fetching WA templates: {e}")
                return []

    async def create_whatsapp_template(self, data: dict):
        wa_account_id = self._get_setting_raw("WA_BUSINESS_ACCOUNT_ID", "", client_id=self.client_id)
        wa_token = self._get_setting_raw("WA_ACCESS_TOKEN", "", client_id=self.client_id)
        if not wa_account_id or not wa_token: return {"error": "Credenciais ausentes"}

        url = f"https://graph.facebook.com/v25.0/{wa_account_id}/message_templates"
        headers = {"Authorization": f"Bearer {wa_token}", "Content-Type": "application/json"}

        payload = {
            "name": data.get("name").lower().replace(" ", "_"),
            "category": data.get("category", "MARKETING").upper(),
            "language": data.get("language", "pt_BR"),
            "components": self._build_template_components(data)
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code not in [200, 201]:
                    logger.error(f"❌ Erro ao criar template na Meta (Status {response.status_code}): {response.text}")
                    err_json = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
                    err = err_json.get("error", {}) if isinstance(err_json, dict) else {}
                    err_msg = err.get("error_user_msg") or (err.get("error_data") or {}).get("details") or err.get("message") or "Erro desconhecido na Meta API"
                    return {"error": err_msg, "status_code": response.status_code, "meta_raw": response.text}
                
                logger.info(f"✅ Template '{payload.get('name')}' criado com sucesso!")
                return response.json()
            except Exception as e:
                return {"error": str(e)}

    async def delete_whatsapp_template(self, name: str):
        wa_account_id = self._get_setting_raw("WA_BUSINESS_ACCOUNT_ID", "", client_id=self.client_id)
        wa_token = self._get_setting_raw("WA_ACCESS_TOKEN", "", client_id=self.client_id)
        if not wa_account_id or not wa_token: return {"error": "Credenciais ausentes"}
        url = f"https://graph.facebook.com/v25.0/{wa_account_id}/message_templates"
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.delete(url, params={"name": name, "access_token": wa_token})
                return {"success": True} if response.status_code in [200, 204] else {"error": response.text}
            except Exception as e:
                return {"error": str(e)}

    async def _validate_template_params(self, template_name, components):
        if not components:
            return components

        db = None
        tpl = None
        try:
            from database import SessionLocal
            from models import WhatsAppTemplateCache
            db = SessionLocal()
            tpl = db.query(WhatsAppTemplateCache).filter(
                WhatsAppTemplateCache.name == template_name,
                WhatsAppTemplateCache.client_id == self.client_id
            ).first()
        except Exception as e:
            logger.warning(f"⚠️ [TEMPLATE_VALIDATE] Erro ao consultar cache do template '{template_name}': {e}")
        finally:
            if db is not None:
                try:
                    db.close()
                except Exception:
                    pass

        header_accepts_param = None
        if tpl and isinstance(getattr(tpl, "components", None), list) and len(tpl.components) > 0:
            tpl_header = next(
                (c for c in tpl.components if str(c.get("type", "")).upper() == "HEADER"),
                None
            )
            if tpl_header:
                fmt = str(tpl_header.get("format", "")).upper()
                header_accepts_param = (
                    fmt in ("IMAGE", "VIDEO", "DOCUMENT")
                    or (fmt == "TEXT" and "{{" in str(tpl_header.get("text", "")))
                )
            else:
                header_accepts_param = False

        validated = []
        for comp in components:
            if not isinstance(comp, dict):
                continue
            comp_copy = dict(comp)
            comp_type = str(comp_copy.get("type", "")).lower()

            if comp_type == "header" and header_accepts_param is False:
                logger.warning(
                    f"⚠️ [TEMPLATE_VALIDATE] Removendo header incompatível do template '{template_name}' (template sem header dinâmico)."
                )
                continue

            params = list(comp_copy.get("parameters") or [])
            if comp_type == "body" and tpl and getattr(tpl, "body", None):
                placeholders = re.findall(r"\{\{(\d+)\}\}", tpl.body)
                required = len(set(placeholders))
                if required > 0 and len(params) > required:
                    params = params[:required]

            sanitized_params = []
            for p in params:
                if not isinstance(p, dict):
                    sanitized_params.append(p)
                    continue
                p_copy = dict(p)
                if str(p_copy.get("type", "")).lower() == "text":
                    raw_val = p_copy.get("text")
                    val_str = "" if raw_val is None else str(raw_val)
                    val_str = val_str.replace("\r\n", " ").replace("\n", " ").replace("\r", " ").replace("\t", " ")
                    val_str = re.sub(r" {5,}", "    ", val_str).strip()
                    p_copy["text"] = val_str if val_str else "-"
                sanitized_params.append(p_copy)

            comp_copy["parameters"] = sanitized_params
            validated.append(comp_copy)

        return validated

    def _update_template_cache(self, templates):
        try:
            from database import SessionLocal
            from models import WhatsAppTemplateCache
            db = SessionLocal()
            incoming_ids = {int(t["id"]) for t in templates if t.get("id")}
            for t in templates:
                if not t.get("id"):
                    continue
                template_id = int(t["id"])

                # Busca primeiro pelo ID exato e pelo client_id
                existing = db.query(WhatsAppTemplateCache).filter(
                    WhatsAppTemplateCache.id == template_id,
                    WhatsAppTemplateCache.client_id == self.client_id
                ).first()

                # Impedir que o mesmo template da Meta de teste (compartilhado em dev)
                # seja cadastrado no cliente ativo se ele já pertence a outro cliente ativo no banco local
                if not existing:
                    belongs_to_other = db.query(WhatsAppTemplateCache).filter(
                        WhatsAppTemplateCache.id == template_id,
                        WhatsAppTemplateCache.client_id != self.client_id
                    ).first()
                    if belongs_to_other:
                        logger.info(f"🚫 [TEMPLATE-SYNC] Ignorando template '{t['name']}' para o Client {self.client_id} pois ele pertence ao Client {belongs_to_other.client_id}")
                        incoming_ids.add(template_id)
                        continue

                # Se não encontrou pelo ID, busca pela constraint única (client_id, name, language)
                # Isso cobre o caso onde a Meta regenerou o ID do mesmo template
                if not existing:
                    existing = db.query(WhatsAppTemplateCache).filter(
                        WhatsAppTemplateCache.client_id == self.client_id,
                        WhatsAppTemplateCache.name == t["name"],
                        WhatsAppTemplateCache.language == t["language"]
                    ).first()

                if existing:
                    # Atualiza todos os campos, incluindo o ID caso tenha mudado na Meta e o client_id
                    existing.id = template_id
                    existing.client_id = self.client_id
                    existing.name = t["name"]
                    existing.language = t["language"]
                    existing.body = t["body_text"]
                    existing.components = t["components"]
                    existing.category = t.get("category", "MARKETING")
                else:
                    db.add(WhatsAppTemplateCache(
                        id=template_id,
                        client_id=self.client_id,
                        name=t["name"],
                        language=t["language"],
                        body=t["body_text"],
                        components=t["components"],
                        category=t.get("category", "MARKETING"),
                        is_archived=False,
                        is_pinned=False
                    ))

            # Arquivar localmente qualquer template deste cliente que não esteja mais ativo na Meta
            db.query(WhatsAppTemplateCache).filter(
                WhatsAppTemplateCache.client_id == self.client_id,
                WhatsAppTemplateCache.id.notin_(incoming_ids)
            ).update({
                WhatsAppTemplateCache.is_archived: True,
                WhatsAppTemplateCache.is_pinned: False
            }, synchronize_session=False)
            db.commit()
            db.close()
        except Exception as e:
            logger.error(f"Erro ao sincronizar cache de templates: {e}")
            try:
                db.rollback()
                db.close()
            except Exception:
                pass

    def _build_template_components(self, data):
        components = []
        h_type = data.get("header_type", "NONE").upper()
        if h_type != "NONE":
            h_comp = {"type": "HEADER", "format": h_type}
            if h_type == "TEXT": 
                h_comp["text"] = data.get("header_text", "")
            elif h_type in ["IMAGE", "VIDEO", "DOCUMENT"]:
                h_url = data.get("header_media_url")
                if h_url:
                    h_comp["example"] = {"header_handle": [h_url]}
                else:
                    logger.warning(f"⚠️ Cabeçalho do tipo {h_type} selecionado mas 'header_media_url' está vazio.")
            components.append(h_comp)
        
        body_text = data.get("body_text", "")
        body_comp = {"type": "BODY", "text": body_text}
        vars = sorted(set(int(v) for v in re.findall(r'\{\{(\d+)\}\}', body_text)))
        if vars: 
            body_comp["example"] = {"body_text": [["Exemplo" + str(i) for i in vars]]}
        components.append(body_comp)
        
        footer_text = data.get("footer_text")
        if footer_text and str(footer_text).strip():
            components.append({"type": "FOOTER", "text": str(footer_text).strip()})

        raw_buttons = data.get("buttons") or []
        if raw_buttons:
            cleaned_buttons = []
            for btn in raw_buttons:
                if not isinstance(btn, dict):
                    continue
                b_type = (btn.get("type") or "QUICK_REPLY").upper()
                b_text = (btn.get("text") or "").strip()
                if not b_text:
                    continue

                b_obj = {"type": b_type, "text": b_text}
                if b_type == "URL":
                    b_url = (btn.get("url") or "").strip()
                    if b_url:
                        b_obj["url"] = b_url
                        url_vars = re.findall(r'\{\{(\d+)\}\}', b_url)
                        if url_vars:
                            b_obj["example"] = ["https://example.com"]
                elif b_type == "PHONE_NUMBER":
                    b_phone = (btn.get("phone_number") or "").strip()
                    if b_phone:
                        b_obj["phone_number"] = b_phone

                cleaned_buttons.append(b_obj)

            if cleaned_buttons:
                components.append({"type": "BUTTONS", "buttons": cleaned_buttons})

        return components

    async def edit_whatsapp_template(self, template_id: str, data: dict):
        wa_token = self._get_setting_raw("WA_ACCESS_TOKEN", "", client_id=self.client_id)
        if not wa_token: return {"error": "Credenciais ausentes"}

        url = f"https://graph.facebook.com/v25.0/{template_id}"
        headers = {"Authorization": f"Bearer {wa_token}", "Content-Type": "application/json"}

        payload = {"components": self._build_template_components(data)}
        if data.get("category"): payload["category"] = data.get("category").upper()

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code not in [200, 201]:
                    logger.error(f"❌ Erro ao editar template na Meta (Status {response.status_code}): {response.text}")
                    err_json = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
                    err = err_json.get("error", {}) if isinstance(err_json, dict) else {}
                    err_msg = err.get("error_user_msg") or (err.get("error_data") or {}).get("details") or err.get("message") or "Erro ao editar template na Meta"
                    return {"error": err_msg, "status_code": response.status_code, "meta_raw": response.text}
                return response.json()
            except Exception as e:
                return {"error": str(e)}

    async def update_template_status(self, template_id: str, status: str):
        wa_token = self._get_setting_raw("WA_ACCESS_TOKEN", "", client_id=self.client_id)
        if not wa_token: return {"error": "Credenciais ausentes"}

        status_upper = status.upper()
        if status_upper == "UNPAUSED":
            url = f"https://graph.facebook.com/v25.0/{template_id}/unpause"
            payload = {}
        else:
            url = f"https://graph.facebook.com/v25.0/{template_id}"
            payload = {"status": status_upper}

        headers = {"Authorization": f"Bearer {wa_token}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code not in [200, 201]:
                    err_msg = response.json().get("error", {}).get("message", "Erro desconhecido")
                    if status_upper == "PAUSED" and "invalid" in err_msg.lower():
                        err_msg = "A Meta não permite pausar templates manualmente via API."
                    return {"error": err_msg}
                return {"success": True}
            except Exception as e:
                return {"error": str(e)}
