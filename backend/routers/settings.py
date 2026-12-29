from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from core.deps import get_db, get_current_user, get_validated_client_id
from models import AppConfig, User, Client
from config_loader import get_settings
from pydantic import BaseModel
from typing import Dict, Optional, Any
from core.permissions import require_admin, require_feature
from core.encryption import encrypt_token, decrypt_token, is_sensitive_key
from core.logger import logger

from websocket_manager import manager
import httpx

import datetime


router = APIRouter(prefix="/settings", tags=["Settings"])

class SettingsUpdate(BaseModel):
    settings: Dict[str, Any]

class RevealRequest(BaseModel):
    key: str

class TestWebhookRequest(BaseModel):
    url: str

@router.get("/branding")
def get_branding(db: Session = Depends(get_db)):
    """
    Retorna o nome e a logo do app para a tela de login (público).
    Pega do primeiro cliente configurado ou usa padrão.
    """
    branding = {"APP_NAME": "ZapVoice", "APP_LOGO": None}
    try:
        # Pega a primeira configuração de branding que encontrar no banco
        db_branding = db.query(AppConfig).filter(AppConfig.key.in_(["APP_NAME", "APP_LOGO"])).all()
        for cfg in db_branding:
            branding[cfg.key] = cfg.value
    except Exception as e:
        print(f"Erro ao buscar branding: {e}")
    
    return branding

@router.get("/", response_model=Dict[str, str])
def read_settings(
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_feature("settings")),
    db: Session = Depends(get_db)
):
    """
    Retorna as configurações atuais.
    Oculta partes sensíveis dos tokens para exibição no frontend.
    """
    try:
        print(f"[SETTINGS] GET /settings called by user: {current_user.email}, client_id: {x_client_id}")

        # Buscar configurações específicas do cliente
        configs = db.query(AppConfig).filter(AppConfig.client_id == x_client_id).all()
        current_settings = {c.key: c.value for c in configs}
        print(f"[SETTINGS] Retrieved {len(current_settings)} settings from DB for client {x_client_id}")
        
        # Se não tiver o slug do webhook gerado, gera um agora
        if not current_settings.get("WA_WEBHOOK_SLUG"):
            import secrets
            # Gera um slug aleatório curto (12 caracteres hex)
            random_slug = f"meta_{secrets.token_hex(6)}"
            try:
                new_slug_cfg = AppConfig(key="WA_WEBHOOK_SLUG", value=random_slug, client_id=x_client_id)
                db.add(new_slug_cfg)
                db.commit()
                current_settings["WA_WEBHOOK_SLUG"] = random_slug
                print(f"[SETTINGS] Generated dynamic webhook slug '{random_slug}' for client {x_client_id}")
            except Exception as e_slug:
                db.rollback()
                print(f"[SETTINGS ERROR] Failed to save generated slug: {e_slug}")

        # Se não tiver o slug do webhook do instagram gerado, gera um agora
        if not current_settings.get("INSTAGRAM_WEBHOOK_SLUG"):
            import secrets
            # Gera um slug aleatório curto (12 caracteres hex)
            random_insta_slug = f"insta_{secrets.token_hex(6)}"
            try:
                new_insta_slug_cfg = AppConfig(key="INSTAGRAM_WEBHOOK_SLUG", value=random_insta_slug, client_id=x_client_id)
                db.add(new_insta_slug_cfg)
                db.commit()
                current_settings["INSTAGRAM_WEBHOOK_SLUG"] = random_insta_slug
                print(f"[SETTINGS] Generated dynamic Instagram webhook slug '{random_insta_slug}' for client {x_client_id}")
            except Exception as e_insta_slug:
                db.rollback()
                print(f"[SETTINGS ERROR] Failed to save generated Instagram slug: {e_insta_slug}")

        # Mascarar dados sensíveis para exibição
        masked_settings = {}
        for key, raw_val in current_settings.items():
            # Filtrar chaves de infraestrutura para não exibir no frontend
            if key.startswith("RABBITMQ_") or key.startswith("S3_"):
                continue

            if not raw_val:
                masked_settings[key] = ""
                continue

            value = decrypt_token(raw_val) if is_sensitive_key(key) else raw_val
                
            if ("TOKEN" in key or "KEY" in key or "SECRET" in key) and key not in ("AUTO_BLOCK_KEYWORDS", "MANYCHAT_API_KEYS"):
                if len(value) > 8:
                    # Preserva o tamanho original usando asteriscos
                    mask_len = len(value) - 8
                    masked_settings[key] = value[:4] + ("*" * mask_len) + value[-4:]
                else:
                    masked_settings[key] = "****"
            else:
                masked_settings[key] = value
        
        # Incluir o Token de Verificação da Meta (vindo do ENV ou padrão)
        import os
        masked_settings["WHATSAPP_VERIFY_TOKEN"] = os.getenv("WHATSAPP_VERIFY_TOKEN", "zapvoice_oficial")
        
        # Incluir a URL base pública do webhook configurada no backend
        masked_settings["WEBHOOK_BASE_URL"] = os.getenv("WEBHOOK_BASE_URL", "")

        print(f"[SETTINGS] Returning masked settings: {list(masked_settings.keys())}")
        return masked_settings
    except Exception as e:
        print(f"[SETTINGS ERROR] Failed to get settings: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Erro ao buscar configurações: {str(e)}")

@router.post("/reveal")
def reveal_setting(
    reveal_req: RevealRequest,
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Retorna o valor real de uma configuração específica para o admin.
    """
    try:
        # Buscar diretamente no banco para o cliente específico
        config_item = db.query(AppConfig).filter(
            AppConfig.key == reveal_req.key,
            AppConfig.client_id == x_client_id
        ).first()
        
        raw_val = config_item.value if config_item else ""
        value = decrypt_token(raw_val) if is_sensitive_key(reveal_req.key) else raw_val
        return {"key": reveal_req.key, "value": value}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao revelar configuração: {str(e)}")


@router.post("/", status_code=status.HTTP_200_OK)
async def update_settings(
    update_data: SettingsUpdate,
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Atualiza as configurações no banco de dados via Upsert.
    """
    # Lista de chaves permitidas para segurança
    ALLOWED_KEYS = {
        "WA_BUSINESS_ACCOUNT_ID",
        "WA_PHONE_NUMBER_ID",
        "WA_ACCESS_TOKEN",
        "WA_PIN",
        "CHATWOOT_API_URL",
        "CHATWOOT_API_TOKEN",
        "CHATWOOT_ACCOUNT_ID",
        "CHATWOOT_SELECTED_INBOX_ID",
        "CLIENT_NAME",
        "APP_NAME",
        "APP_LOGO",
        "APP_LOGO_SIZE",
        "META_RETURN_CONFIG",
        "AUTO_BLOCK_KEYWORDS",
        "AUTO_BLOCK_FUNNEL_ID",
        "AUTO_BLOCK_LABEL",
        "AI_MEMORY_ENABLED",
        "AGENT_MEMORY_WEBHOOK_URL",
        "MANYCHAT_API_KEY",
        "MANYCHAT_API_KEYS",

        "WA_USE_UNIQUE_WEBHOOK",
        "WA_WEBHOOK_SLUG",
        "INSTAGRAM_ACCESS_TOKEN",
        "INSTAGRAM_ACCOUNT_ID",
        "INSTAGRAM_WEBHOOK_SLUG",
        "CHAT_MESSAGES_WEBHOOK_URL",
        "WA_WINDOW_CLOSED_REMOVE_LABELS",
        "WA_HAS_AI_AGENT",
        "WA_HUMAN_LABEL",
        "WA_ROBO_LABEL",
        "WA_AUTO_REPLY_ENABLED",
        "WA_AUTO_REPLY_MESSAGE",
        "WA_AUTO_REPLY_DELAY",
        "APPOINTMENTS_ENABLED",
        "APPOINTMENTS_REMINDER_MINUTES",
        "APPOINTMENTS_REMINDER_TEMPLATE",
        "APPOINTMENTS_REMINDER_PARAMS",
        "APPOINTMENTS_REMINDER_BUTTONS",
        "WA_WABA_CARD_LAST4",
        "PLATFORM_API_URL",
        "PLATFORM_API_TOKEN",
        "BUSSOLA_API_URL",
        "BUSSOLA_API_KEY",
        "LUCROADS_WEBHOOK_URL",
        "LUCROADS_WEBHOOK_SECRET"
    }
    
    saved_count = 0
    
    print(f"[SETTINGS] Received keys to update: {list(update_data.settings.keys())}")
    for key, value in update_data.settings.items():
        if key not in ALLOWED_KEYS:
            print(f"[SETTINGS] Key '{key}' NOT in allowed list")
            continue
        
        print(f"[SETTINGS] Updating key: {key}")

        # Validação especial para WA_WEBHOOK_SLUG: deve ser único entre todos os clientes
        if key == "WA_WEBHOOK_SLUG" and value:
            import re
            val_str_check = str(value).strip()
            # Valida formato: apenas letras minúsculas, números, _ e -
            if not re.match(r'^[a-z0-9_-]+$', val_str_check):
                raise HTTPException(
                    status_code=400,
                    detail="Slug inválido. Use apenas letras minúsculas, números, underscores (_) e hífens (-)."
                )
            # Verifica se outro cliente já usa esse slug
            slug_conflict = db.query(AppConfig).filter(
                AppConfig.key == "WA_WEBHOOK_SLUG",
                AppConfig.value == val_str_check,
                AppConfig.client_id != x_client_id
            ).first()
            if slug_conflict:
                raise HTTPException(
                    status_code=409,
                    detail=f"O slug '{val_str_check}' já está sendo utilizado por outro cliente. Escolha um slug diferente."
                )

        # Validação especial para INSTAGRAM_WEBHOOK_SLUG: deve ser único entre todos os clientes
        if key == "INSTAGRAM_WEBHOOK_SLUG" and value:
            import re
            val_str_check = str(value).strip()
            # Valida formato: apenas letras minúsculas, números, _ e -
            if not re.match(r'^[a-z0-9_-]+$', val_str_check):
                raise HTTPException(
                    status_code=400,
                    detail="Slug do Instagram inválido. Use apenas letras minúsculas, números, underscores (_) e hífens (-)."
                )
            # Verifica se outro cliente já usa esse slug
            slug_conflict = db.query(AppConfig).filter(
                AppConfig.key == "INSTAGRAM_WEBHOOK_SLUG",
                AppConfig.value == val_str_check,
                AppConfig.client_id != x_client_id
            ).first()
            if slug_conflict:
                raise HTTPException(
                    status_code=409,
                    detail=f"O slug do Instagram '{val_str_check}' já está sendo utilizado por outro cliente. Escolha um slug diferente."
                )
            
        # Buscar configuração específica do cliente
        config_item = db.query(AppConfig).filter(
            AppConfig.key == key,
            AppConfig.client_id == x_client_id
        ).first()
        
        # Se o valor for booleano, converte para string "true"/"false"
        val_str = str(value).lower() if isinstance(value, bool) else (str(value) if value is not None else "")

        # Se for chave sensível (token, api_key, etc.)
        if is_sensitive_key(key) and val_str:
            if "****" in val_str:
                # O frontend enviou o valor mascarado sem edição; mantém o valor criptografado atual
                continue
            val_str = encrypt_token(val_str)

        if config_item:
            config_item.value = val_str
        else:
            new_config = AppConfig(key=key, value=val_str, client_id=x_client_id)
            db.add(new_config)

        
        # Sincronizar nome do cliente na tabela Clients se a chave for CLIENT_NAME
        if key == "CLIENT_NAME" and value:
            try:
                client_obj = db.query(Client).filter(Client.id == x_client_id).first()
                if client_obj:
                    client_obj.name = value
                    print(f"[SETTINGS] Sincronizado nome do cliente ID {x_client_id} para '{value}'")
            except Exception as e:
                print(f"[SETTINGS] Erro ao sincronizar nome do cliente: {e}")
                # Não impedimos o save das configs, mas logamos o erro
            
        saved_count += 1
    
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Erro ao salvar configurações: {str(e)}")
        
    # Notificar via WebSocket
    await manager.broadcast({
        "event": "settings_updated",
        "client_id": x_client_id,
        "data": {"keys": list(update_data.settings.keys())}
    })
    
    return {"message": f"{saved_count} configurações atualizadas com sucesso."}

@router.get("/contacts")
def fetch_synced_contacts(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Busca os contatos salvos na tabela customizada do cliente com paginação.
    Retorna todos os campos disponíveis, incluindo google_meet_link e meeting_at.
    """
    skip, limit = (max(0, skip) if isinstance(skip, int) else 0), (max(1, min(limit, 100)) if isinstance(limit, int) else 20)
    # O nome da tabela pode ser customizado via SYNC_CONTACTS_TABLE
    from config_loader import get_setting
    sync_table_raw = get_setting("SYNC_CONTACTS_TABLE", "contatos_monitorados", client_id=x_client_id)
    safe_table = "".join(c for c in sync_table_raw if c.isalnum() or c == '_')

    try:
        from sqlalchemy import text
        
        # 1. Conta o total de registros para paginação no frontend
        count_sql = text(f"SELECT COUNT(*) FROM {safe_table}")
        total_result = db.execute(count_sql).scalar()
        total = total_result if total_result is not None else 0
        
        # 2. Busca os dados paginados com todos os campos disponíveis
        sql = text(f"""
            SELECT phone, name, inbox_id, last_interaction_at,
                   google_meet_link, meeting_at
            FROM {safe_table}
            ORDER BY last_interaction_at DESC NULLS LAST, phone ASC
            LIMIT :limit OFFSET :skip
        """)
        result = db.execute(sql, {"limit": limit, "skip": skip}).fetchall()
        
        contacts = []
        for row in result:
            def fmt_dt(dt):
                if not dt:
                    return None
                if isinstance(dt, str):
                    return dt  # SQLite retorna str, PostgreSQL retorna datetime
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=datetime.timezone.utc)
                return dt.isoformat()

            contacts.append({
                "phone": row[0],
                "name": row[1],
                "inbox_id": row[2],
                "last_interaction_at": fmt_dt(row[3]),
                "google_meet_link": row[4] if len(row) > 4 else None,
                "meeting_at": fmt_dt(row[5]) if len(row) > 5 else None,
            })
        
        return {"items": contacts, "total": total}
    except Exception as e:
        # Se o erro for de tabela inexistente (UndefinedTable), é normal (ainda não sincronizou nada)
        err_str = str(e).lower()
        if "does not exist" in err_str or "undefinedtable" in err_str:
            return {"items": [], "total": 0}
        # Se for erro de coluna inexistente, a tabela ainda não foi migrada — retorna sem esses campos
        if "column" in err_str and ("google_meet_link" in err_str or "meeting_at" in err_str):
            logger.warning(f"⚠️ [SETTINGS] Colunas de reunião ainda não existem em {safe_table}. Execute a migração.")
            return {"items": [], "total": 0}
            
        logger.error(f"❌ [SETTINGS] Erro ao buscar contatos da tabela {safe_table}: {e}")
        return {"items": [], "total": 0}


@router.get("/memory-logs")
def fetch_memory_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Busca os logs de memória (MessageStatus) com paginação.
    Exibe mensagens que foram enviadas (ou tentadas) para o webhook de memória.
    """
    skip, limit = (max(0, skip) if isinstance(skip, int) else 0), (max(1, min(limit, 100)) if isinstance(limit, int) else 20)
    from models import MessageStatus, ScheduledTrigger
    
    try:
        # Query base: MessageStatus que tenha algum status de memória e pertença ao cliente
        query = db.query(MessageStatus).join(ScheduledTrigger).filter(
            ScheduledTrigger.client_id == x_client_id,
            MessageStatus.memory_webhook_status.isnot(None)
        )
        
        total = query.count()
        items = query.order_by(MessageStatus.timestamp.desc(), MessageStatus.id.desc()).offset(skip).limit(limit).all()
        
        formatted_items = []
        for item in items:
            trigger = item.trigger
            is_funnel = bool(trigger and trigger.funnel_id)
            is_bulk = bool(trigger and getattr(trigger, 'is_bulk', False))
            msg_type = item.message_type or ""
            # Classificação do tipo de mensagem
            if msg_type == "TESTE":
                kind = "teste"
            elif msg_type == "TEMPLATE" or bool(item.template_name):
                kind = "template"
            elif is_funnel:
                kind = "funil"
            elif is_bulk:
                kind = "disparo_sessao"
            else:
                kind = "direto"

            formatted_items.append({
                "id": item.id,
                "phone": item.phone_number,
                "content": item.content,
                "status": item.memory_webhook_status,
                "error": item.memory_webhook_error,
                "timestamp": item.timestamp.isoformat() if item.timestamp else None,
                "template_name": item.template_name,
                "message_type": msg_type,
                "kind": kind,
            })
            
        return {"items": formatted_items, "total": total}
    except Exception as e:
        print(f"❌ [SETTINGS] Erro ao buscar logs de memória: {e}")
        return {"items": [], "total": 0}

@router.get("/chat-logs")
def fetch_chat_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Busca os logs do webhook de mensagens (ChatMessage) com paginação.
    Exibe mensagens que foram enviadas (ou tentadas) para o webhook do AgentFlow.
    """
    skip, limit = (max(0, skip) if isinstance(skip, int) else 0), (max(1, min(limit, 100)) if isinstance(limit, int) else 20)
    from models import ChatMessage, ChatConversation
    
    try:
        # Join com ChatConversation para filtrar pelo client_id (especificando onclause explicitamente)
        query = db.query(ChatMessage).join(
            ChatConversation,
            ChatMessage.conversation_id == ChatConversation.id
        ).filter(
            ChatConversation.client_id == x_client_id,
            ChatMessage.agentflow_webhook_status.isnot(None)
        )
        
        total = query.count()
        items = query.order_by(ChatMessage.timestamp.desc(), ChatMessage.id.desc()).offset(skip).limit(limit).all()
        
        formatted_items = []
        for item in items:
            formatted_items.append({
                "id": item.id,
                "phone": item.conversation.phone if item.conversation else "Desconhecido",
                "content": item.content,
                "status": item.agentflow_webhook_status,  # success, failed, not_configured
                "error": item.agentflow_webhook_error,
                "timestamp": item.timestamp.isoformat() if item.timestamp else None,
                "sender_type": item.sender_type
            })
            
        return {"items": formatted_items, "total": total}
    except Exception as e:
        print(f"❌ [SETTINGS] Erro ao buscar logs de chat (AgentFlow): {e}")
        return {"items": [], "total": 0}

def _log_test_memory_webhook(
    client_id: int,
    phone: str,
    url: str,
    success: bool,
    status_code: int,
    error_msg: Optional[str] = None
):
    from database import SessionLocal
    from models import MessageStatus, ScheduledTrigger
    import uuid

    try:
        with SessionLocal() as db_log:
            trig = (
                db_log.query(ScheduledTrigger)
                .filter(
                    ScheduledTrigger.client_id == client_id,
                    ScheduledTrigger.product_name == "WEBHOOK_TEST",
                )
                .first()
            )
            if not trig:
                trig = ScheduledTrigger(
                    client_id=client_id,
                    product_name="WEBHOOK_TEST",
                    status="completed",
                    is_bulk=False,
                    is_stress_test=True,
                    contact_phone="TESTE_WEBHOOK",
                    contact_name="Teste Webhook Memória",
                    total_contacts=0,
                    total_sent=0,
                    total_delivered=0,
                    total_failed=0,
                )
                db_log.add(trig)
                db_log.flush()

            entry = MessageStatus(
                trigger_id=trig.id,
                message_id=f"test_mem_{uuid.uuid4().hex[:12]}",
                phone_number=phone or "TESTE_WEBHOOK",
                status="sent",
                message_type="TESTE",
                template_name="template_teste",
                content=f"[TESTE] HTTP {status_code} — {url}",
                memory_webhook_status="success" if success else "failed",
                memory_webhook_error=None if success else (error_msg or f"HTTP {status_code}")[:500],
                timestamp=datetime.datetime.now(datetime.timezone.utc),
            )
            db_log.add(entry)
            db_log.commit()
    except Exception as e_log:
        logger.warning(f"⚠️ [SETTINGS] Falha ao registrar log de teste de memória (client_id={client_id}): {e_log}")


def _log_test_chat_webhook(
    client_id: int,
    url: str,
    success: bool,
    status_code: int,
    error_msg: Optional[str] = None
):
    from database import SessionLocal
    from models import ChatConversation, ChatMessage

    try:
        with SessionLocal() as db_log:
            convo = (
                db_log.query(ChatConversation)
                .filter(
                    ChatConversation.client_id == client_id,
                    ChatConversation.phone == "TESTE_WEBHOOK",
                )
                .first()
            )
            if not convo:
                convo = ChatConversation(
                    client_id=client_id,
                    phone="TESTE_WEBHOOK",
                    contact_name="Teste Webhook (AgentFlow)",
                    status="resolved",
                    unread_count=0,
                    labels=[],
                )
                db_log.add(convo)
                db_log.flush()

            entry = ChatMessage(
                conversation_id=convo.id,
                sender_type="teste",
                message_type="text",
                content=f"[TESTE] HTTP {status_code} — {url}",
                status="sent" if success else "failed",
                agentflow_webhook_status="success" if success else "failed",
                agentflow_webhook_error=None if success else (error_msg or f"HTTP {status_code}")[:500],
                timestamp=datetime.datetime.now(datetime.timezone.utc),
            )
            db_log.add(entry)
            db_log.commit()
    except Exception as e_log:
        logger.warning(f"⚠️ [SETTINGS] Falha ao registrar log de teste do chat (client_id={client_id}): {e_log}")


@router.post("/test-memory-webhook")
async def test_memory_webhook(
    req: TestWebhookRequest,
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin)
):
    """
    Dispara um evento de teste para a URL de webhook de memória fornecida.
    """
    if not req.url:
        raise HTTPException(status_code=400, detail="URL do webhook é obrigatória.")

    # 1. Buscar o ID da conta Chatwoot e um contato real de forma dinâmica
    from database import SessionLocal
    from config_loader import get_setting
    
    db_session = SessionLocal()
    chatwoot_account_id = None
    real_phone = "5511999999999"
    real_name = "João Silva"
    
    try:
        # Obter CHATWOOT_ACCOUNT_ID do cliente
        cw_acc_str = get_setting("CHATWOOT_ACCOUNT_ID", "", client_id=x_client_id)
        if cw_acc_str:
            try:
                chatwoot_account_id = int(cw_acc_str)
            except ValueError:
                chatwoot_account_id = cw_acc_str
                
        # Obter um contato real
        from models import WebhookLead
        lead = db_session.query(WebhookLead).filter(WebhookLead.client_id == x_client_id).order_by(WebhookLead.id.desc()).first()
        if lead:
            real_phone = lead.phone
            real_name = lead.name or f"Cliente_{real_phone}"
        else:
            from models import MessageStatus
            msg = db_session.query(MessageStatus).filter(MessageStatus.phone_number != None).order_by(MessageStatus.id.desc()).first()
            if msg:
                real_phone = msg.phone_number
                real_name = f"Cliente_{real_phone}"
    except Exception as db_err:
        print(f"Error fetching real values for test payload: {db_err}")
    finally:
        db_session.close()

    # Fallback/Default conta_id se não configurado
    resolved_conta_id = chatwoot_account_id if chatwoot_account_id is not None else x_client_id

    test_payload = {
        "contact_name": real_name,
        "contact_phone": real_phone,
        "name": real_name,
        "phone": real_phone,
        "contact_id": 9999,
        "template_name": "template_teste",
        "template_content": "Esta é uma mensagem de teste do ZapVoice para validar sua memória IA.",
        "Dono": "agente",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "client_id": x_client_id,
        "conta_id": resolved_conta_id,
        "account_id": resolved_conta_id,
        "chatwoot_account_id": chatwoot_account_id,
        "account": {
            "id": resolved_conta_id,
            "conta_id": resolved_conta_id
        },
        "conta": {
            "id": resolved_conta_id
        },
        "trigger_id": 9999,
        "node_id": "test_node_uuid"
    }


    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            print(f"[SETTINGS] Testing memory webhook for client {x_client_id} -> {req.url}")
            response = await client.post(req.url, json=test_payload)
            
            # Tentar pegar o corpo da resposta para feedback, mas limitar tamanho
            resp_body = response.text[:500]
            is_ok = 200 <= response.status_code < 300
            _log_test_memory_webhook(
                client_id=x_client_id,
                phone=real_phone,
                url=req.url,
                success=is_ok,
                status_code=response.status_code,
                error_msg=None if is_ok else resp_body,
            )

            return {
                "status": response.status_code,
                "success": is_ok,
                "response_body": resp_body
            }
    except Exception as e:
        print(f"[SETTINGS ERROR] Webhook test failed: {e}")
        _log_test_memory_webhook(
            client_id=x_client_id,
            phone=real_phone,
            url=req.url,
            success=False,
            status_code=500,
            error_msg=str(e),
        )
        return {
            "status": 500,
            "success": False,
            "error": str(e)
        }

@router.post("/test-chat-messages-webhook")
async def test_chat_messages_webhook(
    req: TestWebhookRequest,
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin)
):
    """
    Dispara uma mensagem de teste fictícia para a URL de webhook de mensagens.
    """
    test_payload = {
        "event": "message.created",
        "client_id": x_client_id,
        "message": {
            "id": 99999,
            "conversation_id": 88888,
            "sender_type": "user",
            "message_type": "text",
            "content": "Esta é uma mensagem de teste enviada pelo ZapVoice para validar seu webhook de mensagens.",
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
        },
        "contact": {
            "phone": "5511900090001",
            "name": "Contato de Teste ZapVoice",
            "bsud": "BR.TEST.WEBHOOK.12345"
        }
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            print(f"[SETTINGS] Testing chat messages webhook for client {x_client_id} -> {req.url}")
            response = await client.post(req.url, json=test_payload)
            resp_body = response.text[:500]
            is_ok = 200 <= response.status_code < 300
            _log_test_chat_webhook(
                client_id=x_client_id,
                url=req.url,
                success=is_ok,
                status_code=response.status_code,
                error_msg=None if is_ok else resp_body,
            )
            return {
                "status": response.status_code,
                "success": is_ok,
                "response_body": resp_body
            }
    except Exception as e:
        print(f"[SETTINGS ERROR] Chat messages webhook test failed: {e}")
        _log_test_chat_webhook(
            client_id=x_client_id,
            url=req.url,
            success=False,
            status_code=500,
            error_msg=str(e),
        )
        return {
            "status": 500,
            "success": False,
            "error": str(e)
        }

class PlatformTestConnectionRequest(BaseModel):
    __test__ = False
    api_url: str
    api_token: str

@router.post("/test-platform-connection")
async def check_platform_connection(
    req: PlatformTestConnectionRequest,
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Testa a conectividade com a API da plataforma externa (consulta /api/v1/courses).
    Suporta resolução de token mascarado caso já esteja salvo no banco de dados.
    """
    base_url = (req.api_url or "").strip().rstrip("/")
    token = (req.api_token or "").strip()

    # Se o token estiver mascarado com asteriscos ou vazio, busca o token real decriptado salvo no banco
    if (not token or "*" in token) and db:
        token_cfg = db.query(AppConfig).filter(
            AppConfig.client_id == x_client_id,
            AppConfig.key == "PLATFORM_API_TOKEN"
        ).first()
        if token_cfg and token_cfg.value:
            token = decrypt_token(token_cfg.value).strip()

    if not base_url and db:
        url_cfg = db.query(AppConfig).filter(
            AppConfig.client_id == x_client_id,
            AppConfig.key == "PLATFORM_API_URL"
        ).first()
        if url_cfg and url_cfg.value:
            base_url = url_cfg.value.strip().rstrip("/")

    if not base_url or not token:
        raise HTTPException(status_code=400, detail="URL e Token da plataforma são obrigatórios para o teste.")

    # Se estiver rodando dentro do container Docker e o usuário informar localhost/127.0.0.1,
    # mapeia para host.docker.internal para conseguir alcançar o servidor no host da máquina
    call_url = base_url
    if "://127.0.0.1" in call_url:
        call_url = call_url.replace("://127.0.0.1", "://host.docker.internal")
    elif "://localhost" in call_url:
        call_url = call_url.replace("://localhost", "://host.docker.internal")

    endpoint = f"{call_url}/api/v1/courses"
    headers = {
        "Authorization": f"Bearer {token}",
        "X-API-Key": token
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(endpoint, headers=headers)
            is_success = 200 <= resp.status_code < 300
            courses = []
            if is_success:
                try:
                    courses_data = resp.json()
                    if isinstance(courses_data, list):
                        courses = courses_data
                    elif isinstance(courses_data, dict) and "courses" in courses_data:
                        courses = courses_data["courses"]
                except Exception:
                    pass

            error_msg = None
            if not is_success:
                if resp.status_code == 401:
                    error_msg = "Token de API não autorizado ou inválido (Status 401). Verifique o token gerado na plataforma."
                elif resp.status_code == 404:
                    error_msg = "Endpoint não encontrado na plataforma (Status 404). Verifique a URL informada."
                else:
                    error_msg = f"A plataforma retornou erro (Status {resp.status_code})"

            return {
                "status": resp.status_code,
                "success": is_success,
                "message": "Conexão estabelecida com sucesso!" if is_success else error_msg,
                "error": error_msg,
                "courses": courses,
                "response_body": resp.text[:400]
            }
    except Exception as e:
        return {
            "status": 500,
            "success": False,
            "error": f"Não foi possível conectar à plataforma: {str(e)}"
        }


@router.get("/platform-courses")
async def get_platform_courses(
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Retorna a lista de cursos cadastrados na plataforma externa (GET /api/v1/courses)
    utilizando as credenciais salvas do cliente.
    """
    url_cfg = db.query(AppConfig).filter(
        AppConfig.client_id == x_client_id,
        AppConfig.key == "PLATFORM_API_URL"
    ).first()
    token_cfg = db.query(AppConfig).filter(
        AppConfig.client_id == x_client_id,
        AppConfig.key == "PLATFORM_API_TOKEN"
    ).first()

    base_url = (url_cfg.value if url_cfg and url_cfg.value else "").strip().rstrip("/")
    raw_token = token_cfg.value if token_cfg and token_cfg.value else ""
    token = decrypt_token(raw_token).strip() if raw_token else ""

    if not base_url or not token:
        return {
            "success": False,
            "courses": [],
            "message": "Configure a URL e Token da plataforma em Configurações > Avançado."
        }

    call_url = base_url
    if "://127.0.0.1" in call_url:
        call_url = call_url.replace("://127.0.0.1", "://host.docker.internal")
    elif "://localhost" in call_url:
        call_url = call_url.replace("://localhost", "://host.docker.internal")

    endpoint = f"{call_url}/api/v1/courses"
    headers = {
        "Authorization": f"Bearer {token}",
        "X-API-Key": token
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(endpoint, headers=headers)
            if 200 <= resp.status_code < 300:
                courses_data = resp.json()
                raw_courses = courses_data if isinstance(courses_data, list) else courses_data.get("courses", [])
                formatted = []
                for c in raw_courses:
                    if isinstance(c, dict) and "id" in c:
                        formatted.append({
                            "id": c["id"],
                            "title": c.get("title") or c.get("name") or f"Curso #{c['id']}"
                        })
                return {
                    "success": True,
                    "courses": formatted
                }
            else:
                return {
                    "success": False,
                    "courses": [],
                    "message": f"A plataforma retornou HTTP {resp.status_code}"
                }
    except Exception as e:
        return {
            "success": False,
            "courses": [],
            "message": f"Não foi possível buscar cursos da plataforma: {str(e)}"
        }


class TestLucroAdsRequest(BaseModel):
    url: Optional[str] = None
    secret: Optional[str] = None


@router.post("/test-lucroads-connection")
async def test_lucroads_connection_route(
    req: TestLucroAdsRequest,
    x_client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    from services.lucroads_service import test_lucroads_connection
    return await test_lucroads_connection(
        client_id=x_client_id,
        raw_url=req.url,
        raw_secret=req.secret,
        db=db,
    )


