from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
import models
from typing import Optional
from core.logger import setup_logger

logger = setup_logger("WindowManager")

WINDOW_HOURS = 23
WINDOW_MINUTES = 59

async def is_window_open_strict(
    client_id: int,
    phone: str,
    current_conversation_id: int,
    db: Session,
    chatwoot=None  # Ignorado: mantido só para compatibilidade (Chatwoot desativado)
) -> bool:
    """
    Verifica se a janela de 24h está aberta usando só o cache local (ContactWindow).
    """
    now = datetime.now(timezone.utc)
    safety_limit = now - timedelta(hours=WINDOW_HOURS, minutes=WINDOW_MINUTES)
    clean_phone = "".join(filter(str.isdigit, str(phone)))

    # 1. Cache Check
    # Priority A: Check by exact conversation ID
    current_window = None
    if current_conversation_id:
        current_window = db.query(models.ContactWindow).filter(
            models.ContactWindow.chatwoot_conversation_id == current_conversation_id,
            models.ContactWindow.client_id == client_id
        ).first()

    if current_window:
        last_int = current_window.last_interaction_at
        if last_int.tzinfo is None:
            last_int = last_int.replace(tzinfo=timezone.utc)
        if last_int >= safety_limit:
            return True

    # Priority B: Check by Phone (Client-wide window)
    # This covers cases where the interaction was just received and cached but ID didn't sync yet
    phone_window = db.query(models.ContactWindow).filter(
        models.ContactWindow.phone == clean_phone,
        models.ContactWindow.client_id == client_id
    ).order_by(models.ContactWindow.last_interaction_at.desc()).first()

    if phone_window:
        last_int = phone_window.last_interaction_at
        if last_int.tzinfo is None:
            last_int = last_int.replace(tzinfo=timezone.utc)
        if last_int >= safety_limit:
            # We found a fresh interaction for this phone! We can trust the window is open.
            # We don't update conversation_id here to avoid side-effects in a 'check' function
            return True

    return False

async def get_best_conversation(
    client_id: int,
    phone: str,
    current_conversation_id: int,
    db: Session,
    chatwoot=None  # Ignorado: mantido só para compatibilidade (Chatwoot desativado)
) -> int:
    """
    Verifica se a conversa atual tem uma janela de 24h aberta, só pelo cache local.

    Fluxo de decisão:
    1. Verifica o cache local (ContactWindow) da conversa atual.
    2. Se estiver fechada, procura outra conversa do mesmo número com janela aberta no cache.
    3. Fallback final: retorna a conversa original.
    """
    is_open = await is_window_open_strict(client_id, phone, current_conversation_id, db)
    if is_open:
        logger.debug(f"[WINDOW] ✅ Current conversation {current_conversation_id} is OPEN.")
        return current_conversation_id

    # -----------------------------------------------------------------------
    # ETAPA 2: Procurar OUTRA conversa com janela aberta no cache local
    # -----------------------------------------------------------------------
    now = datetime.now(timezone.utc)
    safety_limit = now - timedelta(hours=WINDOW_HOURS, minutes=WINDOW_MINUTES)
    clean_phone = "".join(filter(str.isdigit, str(phone)))

    better_window = db.query(models.ContactWindow).filter(
        models.ContactWindow.phone == clean_phone,
        models.ContactWindow.client_id == client_id,
        models.ContactWindow.last_interaction_at >= safety_limit
    ).order_by(models.ContactWindow.last_interaction_at.desc()).first()

    if better_window and better_window.chatwoot_conversation_id:
        new_id = better_window.chatwoot_conversation_id
        if new_id != current_conversation_id:
            logger.info(
                f"[WINDOW] 🔄 Found better conversation in cache: {current_conversation_id} → {new_id} "
                f"(last: {better_window.last_interaction_at})"
            )
        return new_id

    # -----------------------------------------------------------------------
    # ETAPA 3: Fallback final
    # -----------------------------------------------------------------------
    logger.warning(
        f"[WINDOW] ⚠️ No open window found in local cache for {phone}. "
        f"Falling back to original conversation {current_conversation_id}."
    )
    return current_conversation_id


def sync_contact_to_custom_table(
    db: Session,
    client_id: int,
    phone: str,
    name: str,
    inbox_id: Optional[int],
    last_interaction_at: datetime
):
    """
    Sincroniza um contato que interagiu com o sistema na tabela customizada do cliente (ex: contatos_monitorados).
    Cria a tabela se ela não existir e executa um UPSERT robusto tanto para PostgreSQL quanto para SQLite.
    """
    from config_loader import get_setting
    from sqlalchemy import text
    
    sync_table_raw = get_setting("SYNC_CONTACTS_TABLE", "contatos_monitorados", client_id=client_id)
    if not sync_table_raw:
        return
        
    # Saneamento básico do nome da tabela para evitar SQL Injection
    safe_table = "".join(c for c in sync_table_raw if c.isalnum() or c == '_')
    clean_phone = "".join(filter(str.isdigit, str(phone)))
    
    if not clean_phone:
        return

    try:
        # Usar savepoint aninhado para que falhas de banco (ex: no SQLite de testes) não anulem a transação externa
        nested = db.begin_nested()
        
        # 1. Garantir que a tabela existe com as colunas base
        create_sql = text(f"""
            CREATE TABLE IF NOT EXISTS {safe_table} (
                phone VARCHAR(50) PRIMARY KEY,
                name VARCHAR(255),
                inbox_id INTEGER,
                last_interaction_at TIMESTAMP WITH TIME ZONE,
                google_meet_link TEXT,
                meeting_at TIMESTAMP WITH TIME ZONE
            )
        """)
        db.execute(create_sql)

        # 1b. Garantir que colunas novas existam em tabelas já criadas anteriormente (migração online)
        for col_name, col_type in [
            ("google_meet_link", "TEXT"),
            ("meeting_at", "TIMESTAMP WITH TIME ZONE"),
        ]:
            try:
                db.execute(text(f"SELECT {col_name} FROM {safe_table} LIMIT 1"))
            except Exception:
                try:
                    db.execute(text(f"ALTER TABLE {safe_table} ADD COLUMN {col_name} {col_type}"))
                except Exception:
                    pass

        # 2. Executar o UPSERT (compatível com SQLite e PostgreSQL)
        upsert_sql = text(f"""
            INSERT INTO {safe_table} (phone, name, inbox_id, last_interaction_at)
            VALUES (:phone, :name, :inbox_id, :last_interaction_at)
            ON CONFLICT (phone) DO UPDATE SET
                name = EXCLUDED.name,
                inbox_id = EXCLUDED.inbox_id,
                last_interaction_at = EXCLUDED.last_interaction_at
        """)
        db.execute(upsert_sql, {
            "phone": clean_phone,
            "name": name or f"Contato_{clean_phone[-4:]}",
            "inbox_id": inbox_id,
            "last_interaction_at": last_interaction_at
        })
        nested.commit()
        logger.info(f"✨ [SYNC-TABLE] Contato {clean_phone} sincronizado com sucesso na tabela {safe_table}!")
    except Exception as e:
        try:
            nested.rollback()
        except Exception:
            pass
        logger.error(f"❌ [SYNC-TABLE] Erro ao sincronizar contato na tabela {safe_table}: {e}")

