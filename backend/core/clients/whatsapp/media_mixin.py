from datetime import datetime, timezone
import os

import httpx

from core.clients.whatsapp.meta_url import get_meta_graph_base_url
from core.logger import setup_logger

logger = setup_logger("WhatsAppClient")

# Cache global de Media IDs da Meta (válidos por 30 dias na Meta)
# Estrutura: {(client_id, url): {"id": media_id, "timestamp": datetime}}
_META_MEDIA_CACHE = {}


class WhatsAppMediaMixin:
    """Métodos de upload, cache, download e envio de mídias na Meta."""

    async def upload_media_to_meta(self, file_path: str, mime_type: str = 'audio/ogg') -> str:
        wa_phone_id = self._get_setting_raw("WA_PHONE_NUMBER_ID", "", client_id=self.client_id)
        wa_token = self._get_setting_raw("WA_ACCESS_TOKEN", "", client_id=self.client_id)
        if not wa_phone_id or not wa_token: return None
        url = f"{get_meta_graph_base_url()}/v25.0/{wa_phone_id}/media"
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                with open(file_path, "rb") as f:
                    response = await client.post(url, headers={"Authorization": f"Bearer {wa_token}"}, files={'file': (os.path.basename(file_path), f, mime_type)}, data={'messaging_product': 'whatsapp'})
                    return response.json().get('id') if response.status_code == 200 else None
            except: return None

    async def send_official_audio(self, phone_number: str, media_id: str):
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": ''.join(filter(str.isdigit, phone_number)),
            "type": "audio",
            "audio": {"id": media_id}
        }
        return await self._meta_request("POST", "messages", json=payload)

    async def send_audio_official(self, phone_number: str, url: str):
        # Legacy method that downloads and then sends as WhatsApp Push-To-Talk voice note
        import tempfile
        import subprocess
        from urllib.parse import unquote
        
        file_path = None
        temp_download_path = None
        transcoded_audio_path = None
        
        # Resolve Local Path (Simplified logic from original)
        if "static/uploads" in url:
            try:
                file_name_part = unquote(url.split("/static/")[1])
                base_path = os.path.dirname(os.path.abspath(__file__))
                project_root = os.path.dirname(os.path.dirname(os.path.dirname(base_path)))
                file_path = os.path.join(project_root, "static", *file_name_part.split('/'))
            except: pass

        if not file_path or not os.path.exists(file_path):
            file_path, temp_download_path = await self._download_file(url)

        if not file_path or not os.path.exists(file_path):
            return {"error": "Arquivo não encontrado"}

        # Garantir conversão para OGG Opus (compatível 100% com WhatsApp Voice Note / PTT)
        upload_path = file_path
        mime_type = "audio/ogg"

        if not file_path.lower().endswith(".ogg"):
            try:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".ogg") as f_ogg:
                    transcoded_audio_path = f_ogg.name

                cmd = [
                    "ffmpeg", "-y",
                    "-i", file_path,
                    "-c:a", "libopus",
                    "-b:a", "32k",
                    "-vbr", "on",
                    "-compression_level", "10",
                    "-ar", "48000",
                    "-ac", "1",
                    transcoded_audio_path
                ]
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                if res.returncode == 0 and os.path.exists(transcoded_audio_path):
                    upload_path = transcoded_audio_path
            except Exception as e_conv:
                logger.warning(f"⚠️ [WA_AUDIO] Falha ao transcodificar áudio com FFmpeg: {e_conv}")

        try:
            media_id = await self.upload_media_to_meta(upload_path, mime_type)
            if not media_id: return {"error": "Falha no upload para Meta"}
            return await self.send_official_audio(phone_number, media_id)
        finally:
            if temp_download_path and os.path.exists(temp_download_path):
                try: os.remove(temp_download_path)
                except: pass
            if transcoded_audio_path and os.path.exists(transcoded_audio_path):
                try: os.remove(transcoded_audio_path)
                except: pass

    async def send_image_official(self, phone_number: str, image_url: str, caption: str = ""):
        """Envia imagem pelo WhatsApp Oficial. Suporta Media ID direto ou URL com cache."""
        if str(image_url).isdigit() or (isinstance(image_url, str) and not image_url.startswith("http") and "/" not in image_url):
            image_data = {"id": str(image_url), "caption": caption}
        else:
            image_data = {"link": image_url, "caption": caption}
            await self._resolve_and_upload_media_param("image", image_data)
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": ''.join(filter(str.isdigit, phone_number)),
            "type": "image",
            "image": image_data
        }
        logger.info(f"📤 Enviando imagem via API Oficial para {phone_number} | URL/ID: {image_data}")
        return await self._meta_request("POST", "messages", json=payload)

    async def send_video_official(self, phone_number: str, video_url: str, caption: str = ""):
        """Envia vídeo pelo WhatsApp Oficial. Suporta Media ID direto ou URL com cache."""
        if str(video_url).isdigit() or (isinstance(video_url, str) and not video_url.startswith("http") and "/" not in video_url):
            video_data = {"id": str(video_url), "caption": caption}
        else:
            video_data = {"link": video_url, "caption": caption}
            await self._resolve_and_upload_media_param("video", video_data)
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": ''.join(filter(str.isdigit, phone_number)),
            "type": "video",
            "video": video_data
        }
        logger.info(f"📤 Enviando vídeo via API Oficial para {phone_number} | URL/ID: {video_data}")
        return await self._meta_request("POST", "messages", json=payload)

    async def send_document_official(self, phone_number: str, document_url: str, caption: str = "", filename: str = ""):
        """Envia documento pelo WhatsApp Oficial. Suporta Media ID direto ou URL com cache."""
        if str(document_url).isdigit() or (isinstance(document_url, str) and not document_url.startswith("http") and "/" not in document_url):
            document_data = {"id": str(document_url), "caption": caption, "filename": filename or "documento"}
        else:
            document_data = {"link": document_url, "caption": caption, "filename": filename or "documento"}
            await self._resolve_and_upload_media_param("document", document_data)
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": ''.join(filter(str.isdigit, phone_number)),
            "type": "document",
            "document": document_data
        }
        logger.info(f"📤 Enviando documento via API Oficial para {phone_number} | URL/ID: {document_data}")
        return await self._meta_request("POST", "messages", json=payload)

    async def _resolve_and_upload_media_param(self, media_type: str, media_data: dict):
        url = media_data.get("link")
        if not url:
            return

        if media_data.get("id"):
            return

        # ⚡ Cache de Media ID da Meta: se a URL já foi convertida para este cliente, reutiliza o Media ID
        cache_key = (self.client_id, url)
        cached = _META_MEDIA_CACHE.get(cache_key)
        if cached:
            cached_id = cached.get("id") if isinstance(cached, dict) else cached
            logger.info(f"⚡ [MEDIA_CACHE] Reutilizando Media ID da Meta em cache ({media_type}): {cached_id} para URL: {url}")
            media_data["id"] = cached_id
            if "link" in media_data:
                del media_data["link"]
            return

        # Para garantir que vídeos, imagens e mídias de templates rodem perfeitamente no WhatsApp mobile (Android/iPhone),
        # convertemos a URL da mídia em um Media ID nativo da Meta via Media API.
        import mimetypes
        from urllib.parse import unquote
        file_path = None
        temp_download_path = None
        
        # Resolve Local Path
        if "static/uploads" in url:
            try:
                file_name_part = unquote(url.split("/static/")[1])
                base_path = os.path.dirname(os.path.abspath(__file__))
                project_root = os.path.dirname(os.path.dirname(os.path.dirname(base_path)))
                file_path = os.path.join(project_root, "static", *file_name_part.split('/'))
            except Exception as e:
                logger.error(f"Error resolving local path for media: {e}")

        if not file_path or not os.path.exists(file_path):
            file_path, temp_download_path = await self._download_file_with_ext(url)

        if file_path and os.path.exists(file_path):
            try:
                mime_type, _ = mimetypes.guess_type(file_path)
                if not mime_type:
                    if media_type == "video": mime_type = "video/mp4"
                    elif media_type == "image": mime_type = "image/png"
                    elif media_type == "document": mime_type = "application/pdf"
                    else: mime_type = "application/octet-stream"
                
                media_id = await self.upload_media_to_meta(file_path, mime_type)
                if media_id:
                    logger.info(f"✅ Mídia de template/mensagem ({media_type}) convertida em Media ID nativo da Meta: {media_id}")
                    _META_MEDIA_CACHE[cache_key] = {"id": media_id, "timestamp": datetime.now(timezone.utc)}
                    media_data["id"] = media_id
                    if "link" in media_data:
                        del media_data["link"]
            except Exception as e:
                logger.error(f"Erro ao carregar mídia ({media_type}) para a Meta: {e}")
            finally:
                if temp_download_path and os.path.exists(temp_download_path):
                    try: os.remove(temp_download_path)
                    except: pass

    async def _download_file_with_ext(self, url):
        import tempfile
        from urllib.parse import urlparse
        try:
            async with httpx.AsyncClient(timeout=45.0) as dl:
                r = await dl.get(url)
                if r.status_code == 200:
                    t_dir = tempfile.gettempdir()
                    fname = f"wa_temp_media_{int(datetime.now(timezone.utc).timestamp())}"
                    
                    # Tenta obter a extensão a partir do path ou content-type
                    ext = ""
                    path_parsed = urlparse(url)
                    ext = os.path.splitext(path_parsed.path)[1]
                    if not ext:
                        ct = r.headers.get("content-type", "")
                        import mimetypes
                        guessed_ext = mimetypes.guess_extension(ct)
                        if guessed_ext:
                            ext = guessed_ext
                    fname += ext
                    path = os.path.join(t_dir, fname)
                    with open(path, "wb") as f: f.write(r.content)
                    return path, path
        except Exception as e:
            logger.error(f"Erro ao baixar arquivo externo {url}: {e}")
        return None, None

    async def _download_file(self, url):
        import tempfile
        import os
        
        # Resolver URL interna do MinIO se necessário
        internal_url = url
        s3_public_url = os.getenv("S3_PUBLIC_URL", "")
        s3_endpoint_url = os.getenv("S3_ENDPOINT_URL", "")
        
        if s3_public_url and s3_endpoint_url and s3_public_url in url:
            internal_url = url.replace(s3_public_url, s3_endpoint_url)
            logger.info(f"🔄 [_download_file] Resolvendo URL interna do MinIO para download de áudio: {s3_public_url} -> {s3_endpoint_url}")

        try:
            async with httpx.AsyncClient(timeout=30.0) as dl:
                r = await dl.get(internal_url)
                if r.status_code == 200:
                    t_dir = tempfile.gettempdir()
                    # Detectar extensão correta do arquivo
                    ext = ".webm" if ".webm" in url.lower() else ".ogg"
                    fname = f"wa_audio_{int(datetime.now(timezone.utc).timestamp())}{ext}"
                    path = os.path.join(t_dir, fname)
                    with open(path, "wb") as f: f.write(r.content)
                    return path, path
                else:
                    logger.error(f"❌ [_download_file] Erro ao baixar áudio ({r.status_code}): {internal_url}")
        except Exception as e:
            logger.error(f"❌ [_download_file] Erro ao baixar áudio {internal_url}: {e}")
        return None, None
