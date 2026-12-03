from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Header, Query
from typing import Optional
import shutil
import os
import uuid
from datetime import datetime
from database import SessionLocal
import models
import models
from core.deps import get_db, get_current_user, get_validated_client_id
from core.file_validator import validate_file_magic_bytes
import tempfile
import subprocess
import io
from core.logger import logger
from sqlalchemy.orm import Session


router = APIRouter()

UPLOAD_DIR = "static/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

logger.info("📁 [UPLOADS] Roteador de Uploads carregado com sucesso.")

@router.get("/upload-probe")
def probe():
    return {"status": "ok", "module": "uploads"}

@router.post("/upload", summary="Upload de arquivo (Imagem, Vídeo, PDF, Áudio)")
async def upload_file(
    file: UploadFile = File(...),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Realiza o upload de um arquivo para o servidor e retorna a URL pública.
    Suporta imagens, vídeos, PDFs e áudios.
    """
    logger.info(f"📥 [UPLOAD_START] Recebido arquivo: {file.filename} | Client ID: {x_client_id} | Type: {file.content_type}")
    x_client_id_int = x_client_id


    # Validar extensão
    allowed_extensions = {
        # Imagens
        '.jpg', '.jpeg', '.png', '.gif', '.webp',
        # Vídeos
        '.mp4', '.3gp', '.webm', '.mov', '.avi', '.mkv',
        # Documentos
        '.pdf', '.docx', '.xlsx', '.pptx', '.txt', '.zip', '.rar',
        # Áudios
        '.mp3', '.ogg', '.wav', '.aac', '.m4a', '.webm'
    }
    
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed_extensions:
        logger.warning(f"⚠️ [UPLOAD_REJECTED] Extensão '{ext}' não permitida para o arquivo {file.filename}")
        raise HTTPException(
            status_code=400, 
            detail=f"Extensão '{ext}' não permitida. Aceitamos formatos de imagem, vídeo, áudio e documentos."
        )

    # Validar Magic Bytes (MIME sniffing real contra executáveis e arquivos disfarçados)
    file.file.seek(0)
    header_bytes = file.file.read(512)
    file.file.seek(0)

    is_valid_magic, error_msg = validate_file_magic_bytes(header_bytes, file.filename)
    if not is_valid_magic:
        logger.warning(f"⚠️ [UPLOAD_MAGIC_REJECTED] {file.filename}: {error_msg}")
        raise HTTPException(
            status_code=400,
            detail=error_msg
        )


    # Validar Tamanho por Tipo de Arquivo — limites expandidos para E-mail Marketing e Sistema
    LIMITS_BY_TYPE = {
        "image":    50  * 1024 * 1024, # 50 MB
        "video":   250  * 1024 * 1024, # 250 MB
        "audio":    50  * 1024 * 1024, # 50 MB
        "document": 250 * 1024 * 1024, # 250 MB
    }
    LIMIT_LABELS = {
        "image": "50 MB", "video": "250 MB", "audio": "50 MB", "document": "250 MB",
    }

    # Detectar tipo pelo content-type
    ct = file.content_type or ""
    if ct.startswith("image/"):
        detected_type = "image"
    elif ct.startswith("video/"):
        detected_type = "video"
    elif ct.startswith("audio/"):
        detected_type = "audio"
    else:
        detected_type = "document"

    max_size = LIMITS_BY_TYPE[detected_type]
    file.file.seek(0, os.SEEK_END)
    file_size = file.file.tell()
    file.file.seek(0)

    logger.info(f"⚖️ [UPLOAD_SIZE] Arquivo: {file.filename} | Tamanho: {file_size / 1024 / 1024:.2f} MB | Tipo: {detected_type}")

    if file_size > max_size:
        limit_label = LIMIT_LABELS[detected_type]
        file_mb = f"{file_size / 1024 / 1024:.1f}"
        logger.warning(f"⚠️ [UPLOAD_REJECTED] Arquivo muito grande: {file_mb} MB (limite para {detected_type}: {limit_label})")
        raise HTTPException(
            status_code=400,
            detail=f"Arquivo muito grande ({file_mb} MB). O limite de tamanho permitido é de até {limit_label}."
        )


    # Gerar nome único
    unique_name = f"{uuid.uuid4()}{ext}"
    final_content_type = file.content_type or "application/octet-stream"

    try:
        from storage import storage
        
        # Se for vídeo, transcodificar e comprimir com FFmpeg para garantir compatibilidade com WhatsApp (H.264 + AAC + faststart e < 15.5MB)
        if detected_type == "video":
            logger.info(f"🎬 [UPLOAD_TRANSCODE] Transcodificando/comprimindo vídeo para WhatsApp: {file.filename}")
            input_tmp = None
            output_tmp = None
            MAX_WPP_BYTES = int(15.5 * 1024 * 1024)  # 15.5 MB (limite seguro da Meta: 16 MB)
            try:
                with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as f_in:
                    file.file.seek(0)
                    f_in.write(file.file.read())
                    input_tmp = f_in.name

                output_tmp = input_tmp.replace(ext, "_wpp.mp4")

                # Passo 1: H.264, CRF 26, Max 720p, Maxrate 2.0M, AAC 128k, Faststart
                cmd_pass1 = [
                    "ffmpeg", "-y",
                    "-i", input_tmp,
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    "-preset", "fast",
                    "-crf", "26",
                    "-maxrate", "2.0M",
                    "-bufsize", "4.0M",
                    "-vf", "scale='min(1280,iw)':-2",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    "-movflags", "+faststart",
                    output_tmp
                ]
                ffmpeg_result = subprocess.run(cmd_pass1, capture_output=True, text=True, timeout=300)

                # Passo 2: Se ainda passar de 15.5 MB, re-comprime com 480p e CRF 30
                if ffmpeg_result.returncode == 0 and os.path.exists(output_tmp):
                    curr_size = os.path.getsize(output_tmp)
                    if curr_size > MAX_WPP_BYTES:
                        logger.info(f"🎬 [UPLOAD_TRANSCODE] Vídeo com {curr_size / 1024 / 1024:.2f}MB excedeu 15.5MB. Aplicando compressão passo 2 (480p)...")
                        pass2_tmp = input_tmp.replace(ext, "_wpp_p2.mp4")
                        cmd_pass2 = [
                            "ffmpeg", "-y",
                            "-i", input_tmp,
                            "-c:v", "libx264",
                            "-pix_fmt", "yuv420p",
                            "-preset", "fast",
                            "-crf", "30",
                            "-maxrate", "1.2M",
                            "-bufsize", "2.4M",
                            "-vf", "scale='min(854,iw)':-2",
                            "-c:a", "aac",
                            "-b:a", "96k",
                            "-movflags", "+faststart",
                            pass2_tmp
                        ]
                        res2 = subprocess.run(cmd_pass2, capture_output=True, text=True, timeout=300)
                        if res2.returncode == 0 and os.path.exists(pass2_tmp):
                            if os.path.getsize(pass2_tmp) < curr_size:
                                shutil.move(pass2_tmp, output_tmp)
                                logger.info(f"✅ [UPLOAD_TRANSCODE] Vídeo reduzido com sucesso no passo 2 para {os.path.getsize(output_tmp) / 1024 / 1024:.2f}MB")
                            elif os.path.exists(pass2_tmp):
                                try: os.remove(pass2_tmp)
                                except: pass

                if ffmpeg_result.returncode == 0 and os.path.exists(output_tmp):
                    with open(output_tmp, "rb") as f_out:
                        transcoded_bytes = f_out.read()
                    
                    file.file = io.BytesIO(transcoded_bytes)
                    file_size = len(transcoded_bytes)
                    final_content_type = "video/mp4"
                    unique_name = f"{uuid.uuid4()}.mp4"
                    logger.info(f"✅ [UPLOAD_TRANSCODE] Vídeo transcodificado e otimizado com sucesso. Tamanho final: {file_size / 1024 / 1024:.2f} MB")
                else:
                    logger.warning(f"⚠️ [UPLOAD_TRANSCODE] FFmpeg retornou erro ({ffmpeg_result.returncode}), utilizando vídeo original: {ffmpeg_result.stderr[-200:]}")
                    file.file.seek(0)
            except Exception as e_ffmpeg:
                logger.warning(f"⚠️ [UPLOAD_TRANSCODE] Falha na transcodificação via FFmpeg ({e_ffmpeg}), utilizando arquivo original.")
                file.file.seek(0)
            finally:
                if input_tmp and os.path.exists(input_tmp):
                    try: os.remove(input_tmp)
                    except: pass
                if output_tmp and os.path.exists(output_tmp):
                    try: os.remove(output_tmp)
                    except: pass

        # Se for áudio, transcodificar com FFmpeg para OGG Opus para envio como Push-To-Talk (Voice Note gravado na hora) pelo WhatsApp
        if detected_type == "audio":
            logger.info(f"🎙️ [UPLOAD_AUDIO_TRANSCODE] Transcodificando áudio para WhatsApp PTT (OGG Opus): {file.filename}")
            input_tmp = None
            output_tmp = None
            try:
                with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as f_in:
                    file.file.seek(0)
                    f_in.write(file.file.read())
                    input_tmp = f_in.name

                output_tmp = input_tmp.replace(ext, "_ptt.ogg")
                cmd_audio = [
                    "ffmpeg", "-y",
                    "-i", input_tmp,
                    "-c:a", "libopus",
                    "-b:a", "32k",
                    "-vbr", "on",
                    "-compression_level", "10",
                    "-ar", "48000",
                    "-ac", "1",
                    output_tmp
                ]
                ffmpeg_result = subprocess.run(cmd_audio, capture_output=True, text=True, timeout=60)

                if ffmpeg_result.returncode == 0 and os.path.exists(output_tmp):
                    with open(output_tmp, "rb") as f_out:
                        transcoded_bytes = f_out.read()
                    
                    file.file = io.BytesIO(transcoded_bytes)
                    file_size = len(transcoded_bytes)
                    final_content_type = "audio/ogg"
                    unique_name = f"{uuid.uuid4()}.ogg"
                    logger.info(f"✅ [UPLOAD_AUDIO_TRANSCODE] Áudio transcodificado para OGG Opus com sucesso. Tamanho: {file_size / 1024:.2f} KB")
                else:
                    logger.warning(f"⚠️ [UPLOAD_AUDIO_TRANSCODE] FFmpeg retornou erro ({ffmpeg_result.returncode}), utilizando áudio original: {ffmpeg_result.stderr[-200:]}")
                    file.file.seek(0)
            except Exception as e_audio:
                logger.warning(f"⚠️ [UPLOAD_AUDIO_TRANSCODE] Falha na transcodificação de áudio via FFmpeg ({e_audio}), utilizando arquivo original.")
                file.file.seek(0)
            finally:
                if input_tmp and os.path.exists(input_tmp):
                    try: os.remove(input_tmp)
                    except: pass
                if output_tmp and os.path.exists(output_tmp):
                    try: os.remove(output_tmp)
                    except: pass

        # Realizar Upload (Local ou MinIO conforme ENV)
        logger.info(f"📤 [STORAGE_UPLOADING] Enviando para storage: {unique_name}")
        file_url = storage.upload_file(file.file, unique_name, final_content_type)
        
        logger.info(f"✅ [UPLOAD_SUCCESS] Arquivo disponível em: {file_url}")
        
        # Determinar tipo de mídia
        media_type = "DOCUMENT"
        if final_content_type.startswith("image/"):
            media_type = "IMAGE"
        elif final_content_type.startswith("video/"):
            media_type = "VIDEO"
        elif final_content_type.startswith("audio/") or detected_type == "audio":
            media_type = "AUDIO"

        # Registrar no banco de dados
        db_media = models.UploadedMedia(
            client_id=x_client_id_int,
            filename=file.filename,
            unique_name=unique_name,
            url=file_url,
            media_type=media_type,
            size=file_size
        )
        db.add(db_media)
        db.commit()
        logger.info(f"💾 [UPLOAD_DB_SAVED] Metadados salvos na tabela uploaded_medias para o cliente {x_client_id_int}")
        
        return {
            "filename": unique_name,
            "original_filename": file.filename,
            "url": file_url,
            "type": final_content_type,
            "size": file_size
        }
        
    except Exception as e:
        logger.error(f"❌ [UPLOAD_CRITICAL] Falha ao processar upload: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Falha ao salvar arquivo: {str(e)}")


@router.get("/uploads/list", summary="Listar mídias enviadas pelo cliente")
def list_uploaded_media(
    media_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Retorna as mídias salvas pertencentes ao cliente, com paginação obrigatória."""
    client_id_int = x_client_id
    if not isinstance(page, int):
        page = 1
    if not isinstance(limit, int):
        limit = 20
    page = max(1, page)
    limit = max(1, min(limit, 100))

    query = db.query(models.UploadedMedia).filter(models.UploadedMedia.client_id == client_id_int)

    if media_type:
        query = query.filter(models.UploadedMedia.media_type == media_type.upper())

    query = query.order_by(models.UploadedMedia.created_at.desc(), models.UploadedMedia.id.desc())

    total = query.count()
    offset = (page - 1) * limit
    medias = query.offset(offset).limit(limit).all()
    pages = (total + limit - 1) // limit if total > 0 else 1
        
    items = [
        {
            "id": m.id,
            "filename": m.filename,
            "unique_name": m.unique_name,
            "url": m.url,
            "media_type": m.media_type,
            "size": m.size,
            "created_at": m.created_at
        } for m in medias
    ]
    
    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "pages": pages
    }


@router.patch("/uploads/{media_id}/rename", summary="Renomear nome do arquivo de uma mídia salva")
def rename_uploaded_media(
    media_id: int,
    payload: dict,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Permite renomear o filename de uma mídia pertencente ao cliente."""
    client_id_int = x_client_id
        
    new_filename = payload.get("filename")
    if not new_filename or not isinstance(new_filename, str) or not new_filename.strip():
        raise HTTPException(status_code=400, detail="Novo nome de arquivo é inválido ou vazio")
        
    media = db.query(models.UploadedMedia).filter(
        models.UploadedMedia.id == media_id,
        models.UploadedMedia.client_id == client_id_int
    ).first()
    
    if not media:
        raise HTTPException(status_code=404, detail="Mídia não encontrada ou acesso negado")
        
    media.filename = new_filename.strip()
    db.commit()
    logger.info(f"✏️ [UPLOAD_RENAME] Mídia {media_id} renomeada para '{media.filename}' pelo cliente {client_id_int}")
    
    return {
        "id": media.id,
        "filename": media.filename,
        "url": media.url
    }


@router.delete("/uploads/{media_id}", summary="Excluir uma mídia física e logicamente")
def delete_uploaded_media(
    media_id: int,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Exclui fisicamente o arquivo do MinIO/S3 e remove os metadados do banco de dados."""
    client_id_int = x_client_id
        
    media = db.query(models.UploadedMedia).filter(
        models.UploadedMedia.id == media_id,
        models.UploadedMedia.client_id == client_id_int
    ).first()
    
    if not media:
        raise HTTPException(status_code=404, detail="Mídia não encontrada ou acesso negado")
        
    # Exclusão física
    try:
        from storage import storage
        storage.delete_file(media.unique_name)
    except Exception as e:
        logger.error(f"⚠️ [UPLOAD_DELETE_WARNING] Falha na exclusão física do arquivo {media.unique_name}: {e}")
        
    # Exclusão lógica no banco de dados
    db.delete(media)
    db.commit()
    logger.info(f"🗑️ [UPLOAD_DELETE] Mídia {media_id} removida do banco de dados pelo cliente {client_id_int}")
    
    return {"status": "success", "message": "Mídia removida com sucesso"}



@router.get("/media/proxy/{filename}", summary="Proxy de arquivo do storage/MinIO")
async def get_media_proxy(filename: str):
    """
    Retorna o arquivo do storage (MinIO) diretamente pelo backend de forma pública,
    garantindo acessibilidade mesmo em túneis sem porta do MinIO aberta.
    """
    try:
        from storage import storage
        file_obj = storage.get_file(filename)
        if not file_obj:
            raise HTTPException(status_code=404, detail="Arquivo não encontrado")
        
        from fastapi.responses import StreamingResponse
        ext = os.path.splitext(filename)[1].lower()
        content_type = "application/octet-stream"
        if ext in ['.jpg', '.jpeg']:
            content_type = "image/jpeg"
        elif ext == '.png':
            content_type = "image/png"
        elif ext == '.gif':
            content_type = "image/gif"
        elif ext == '.webp':
            content_type = "image/webp"
        elif ext == '.mp4':
            content_type = "video/mp4"
        elif ext == '.mp3':
            content_type = "audio/mpeg"
        elif ext in ['.ogg', '.oga']:
            content_type = "audio/ogg"
        elif ext == '.wav':
            content_type = "audio/wav"
        elif ext == '.pdf':
            content_type = "application/pdf"
            
        return StreamingResponse(
            file_obj,
            media_type=content_type,
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )
    except Exception as e:
        logger.error(f"❌ [MEDIA_PROXY_ERROR] Falha ao ler arquivo {filename}: {str(e)}")
        raise HTTPException(status_code=404, detail="Erro ao ler arquivo do storage")

