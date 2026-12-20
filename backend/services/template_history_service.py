from datetime import datetime, timezone, timedelta
from typing import Optional
import zoneinfo
from sqlalchemy import or_
import models

BRAZIL_TZ = zoneinfo.ZoneInfo("America/Sao_Paulo")


def format_skip_24h_reason(last_sent_at: Optional[datetime]) -> str:
    """Formata o motivo do skip de 24h incluindo data e hora de Brasília do último envio."""
    base = "Template já enviado nas últimas 24h"
    if not last_sent_at:
        return base
    dt = last_sent_at
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt_br = dt.astimezone(BRAZIL_TZ)
    return f"{base} (último envio em {dt_br.strftime('%d/%m/%Y às %H:%M:%S')})"


def get_last_template_sent_at(db, client_id: int, phone: str, template_name: str) -> Optional[datetime]:
    """
    Retorna o timestamp UTC do último envio sem erro do mesmo template para o telefone
    dentro da janela efetiva de 24h (MessageStatus ou ContactTemplateHistory), ou None.
    """
    clean_tpl = _clean_template_name(template_name)
    if not phone or not clean_tpl:
        return None

    clean_phone = ''.join(filter(str.isdigit, str(phone)))
    if not clean_phone:
        return None

    suffix = clean_phone[-10:] if len(clean_phone) >= 10 else clean_phone
    cutoff = _get_effective_cutoff(db, client_id, clean_tpl)

    msg_q = db.query(models.MessageStatus.timestamp).filter(
        or_(
            models.MessageStatus.template_name == clean_tpl,
            models.MessageStatus.template_name.like(f"{clean_tpl}|%"),
        ),
        models.MessageStatus.timestamp > cutoff,
        models.MessageStatus.status.in_(["sent", "delivered", "read"]),
        or_(
            models.MessageStatus.phone_number == clean_phone,
            models.MessageStatus.phone_number.like(f"%{suffix}"),
        ),
    )
    if client_id:
        msg_q = msg_q.outerjoin(
            models.ScheduledTrigger,
            models.MessageStatus.trigger_id == models.ScheduledTrigger.id,
        ).filter(
            or_(
                models.ScheduledTrigger.client_id == client_id,
                models.MessageStatus.trigger_id == None,
            )
        )
    latest_msg = msg_q.order_by(models.MessageStatus.timestamp.desc()).first()

    hist_q = db.query(models.ContactTemplateHistory.dispatched_at).filter(
        or_(
            models.ContactTemplateHistory.template_name == clean_tpl,
            models.ContactTemplateHistory.template_name.like(f"{clean_tpl}|%"),
        ),
        models.ContactTemplateHistory.dispatched_at > cutoff,
        or_(
            models.ContactTemplateHistory.phone == clean_phone,
            models.ContactTemplateHistory.phone.like(f"%{suffix}"),
        ),
    )
    if client_id:
        hist_q = hist_q.filter(models.ContactTemplateHistory.client_id == client_id)
    latest_hist = hist_q.order_by(models.ContactTemplateHistory.dispatched_at.desc()).first()

    candidates = []
    if latest_msg and latest_msg[0]:
        dt = latest_msg[0]
        candidates.append(dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc))
    if latest_hist and latest_hist[0]:
        dt = latest_hist[0]
        candidates.append(dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc))
    return max(candidates) if candidates else None


def _clean_template_name(template_name: str) -> str:
    return (template_name or "").split("|")[0].strip()


def _reset_config_key(template_name: str) -> str:
    return f"TEMPLATE_24H_RESET_AT_{_clean_template_name(template_name)}"


def record_template_24h_reset(db, client_id: int, template_name: str) -> datetime:
    """
    Grava o timestamp UTC do reset da janela de 24h para um template específico do cliente,
    permitindo reenvio imediato sem apagar registros do Histórico de Disparos (MessageStatus).
    """
    now_utc = datetime.now(timezone.utc)
    clean_tpl = _clean_template_name(template_name)
    if not client_id or not clean_tpl:
        return now_utc

    key = _reset_config_key(clean_tpl)
    existing = db.query(models.AppConfig).filter(
        models.AppConfig.client_id == client_id,
        models.AppConfig.key == key,
    ).first()

    if existing:
        existing.value = now_utc.isoformat()
    else:
        db.add(models.AppConfig(client_id=client_id, key=key, value=now_utc.isoformat()))

    return now_utc


def _get_effective_cutoff(db, client_id: Optional[int], template_name: str) -> datetime:
    default_cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    clean_tpl = _clean_template_name(template_name)
    if not client_id or not clean_tpl:
        return default_cutoff

    cfg = db.query(models.AppConfig).filter(
        models.AppConfig.client_id == client_id,
        models.AppConfig.key == _reset_config_key(clean_tpl),
    ).first()
    if not cfg or not cfg.value:
        return default_cutoff

    try:
        reset_dt = datetime.fromisoformat(str(cfg.value).strip())
        if reset_dt.tzinfo is None:
            reset_dt = reset_dt.replace(tzinfo=timezone.utc)
        return reset_dt if reset_dt > default_cutoff else default_cutoff
    except Exception:
        return default_cutoff


def is_template_sent_in_last_24h(db, client_id: int, phone: str, template_name: str) -> bool:
    """
    Verifica se o mesmo template foi enviado com sucesso para o número nas últimas 24 horas.

    Regra de negócio:
    - Se o template foi enviado para a Meta e não deu erro no envio (status: 'sent', 'delivered' ou 'read'),
      já é considerado como enviado nas últimas 24 horas, bloqueando reenvios duplicados.
    - Apenas falhas reais (status: 'failed') ou contatos pulados não bloqueiam o reenvio.
    """
    clean_tpl = _clean_template_name(template_name)
    if not phone or not clean_tpl:
        return False
        
    clean_phone = ''.join(filter(str.isdigit, str(phone)))
    if not clean_phone:
        return False

    # Usar DDD + número (10 dígitos no mínimo) para evitar colisões entre números de DDDs diferentes
    suffix = clean_phone[-10:] if len(clean_phone) >= 10 else clean_phone
    cutoff = _get_effective_cutoff(db, client_id, clean_tpl)

    # 1. Bloqueio se o template foi enviado sem erro após o cutoff efetivo (sent, delivered ou read no MessageStatus)
    msg_status_query = db.query(models.MessageStatus).filter(
        or_(
            models.MessageStatus.template_name == clean_tpl,
            models.MessageStatus.template_name.like(f"{clean_tpl}|%"),
        ),
        models.MessageStatus.timestamp > cutoff,
        models.MessageStatus.status.in_(["sent", "delivered", "read"]),
        or_(
            models.MessageStatus.phone_number == clean_phone,
            models.MessageStatus.phone_number.like(f"%{suffix}")
        )
    )
    if client_id:
        msg_status_query = msg_status_query.outerjoin(models.ScheduledTrigger, models.MessageStatus.trigger_id == models.ScheduledTrigger.id).filter(
            or_(
                models.ScheduledTrigger.client_id == client_id,
                models.MessageStatus.trigger_id == None
            )
        )

    if msg_status_query.first() is not None:
        return True

    # 2. Bloqueio se há registro recente de despacho no ContactTemplateHistory
    history_query = db.query(models.ContactTemplateHistory).filter(
        or_(
            models.ContactTemplateHistory.template_name == clean_tpl,
            models.ContactTemplateHistory.template_name.like(f"{clean_tpl}|%"),
        ),
        models.ContactTemplateHistory.dispatched_at > cutoff,
        or_(
            models.ContactTemplateHistory.phone == clean_phone,
            models.ContactTemplateHistory.phone.like(f"%{suffix}")
        )
    )
    if client_id:
        history_query = history_query.filter(models.ContactTemplateHistory.client_id == client_id)

    if history_query.first() is not None:
        # Se a última mensagem registrada no MessageStatus falhou na Meta (status == 'failed'),
        # liberamos o reenvio (a tentativa falhou na Meta e o contato não recebeu).
        last_failed = db.query(models.MessageStatus).filter(
            or_(
                models.MessageStatus.template_name == clean_tpl,
                models.MessageStatus.template_name.like(f"{clean_tpl}|%"),
            ),
            models.MessageStatus.timestamp > cutoff,
            models.MessageStatus.status == 'failed',
            or_(
                models.MessageStatus.phone_number == clean_phone,
                models.MessageStatus.phone_number.like(f"%{suffix}")
            )
        ).first()
        if last_failed:
            return False
        return True

    return False



def record_template_dispatch(db, client_id: int, phone: str, template_name: str, trigger_id: int = None):
    """
    Registra o disparo de template no histórico e atualiza os campos no WebhookLead.
    """
    if not phone or not template_name:
        return

    clean_phone = ''.join(filter(str.isdigit, str(phone)))
    if not clean_phone:
        return

    now_utc = datetime.now(timezone.utc)
    suffix = clean_phone[-10:] if len(clean_phone) >= 10 else clean_phone

    try:
        # Registrar histórico individual
        history = models.ContactTemplateHistory(
            client_id=client_id,
            phone=clean_phone,
            template_name=template_name,
            trigger_id=trigger_id,
            dispatched_at=now_utc
        )
        db.add(history)

        # Atualizar o lead
        lead = db.query(models.WebhookLead).filter(
            models.WebhookLead.client_id == client_id,
            or_(
                models.WebhookLead.phone == clean_phone,
                models.WebhookLead.phone.like(f"%{suffix}")
            )
        ).first()

        if lead:
            lead.last_template_name = template_name
            lead.last_template_dispatched_at = now_utc

        db.commit()
    except Exception as e:
        db.rollback()
        import logging
        logging.getLogger("TemplateHistory").error(f"Erro ao registrar histórico de template para {phone}: {e}")
