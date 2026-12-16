from fastapi import APIRouter, Depends, HTTPException, Header, Query
from typing import List, Optional
from datetime import datetime, timezone, timedelta
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
import math
from database import SessionLocal
from core.deps import get_current_user
from core.permissions import require_premium, require_user, require_feature
from models import User, RecurringTrigger, WebhookLead
from core.recurrent_logic import calculate_next_run, filter_contacts_by_audience, enrich_contacts_with_audience_data
from chatwoot_client import ChatwootClient
import schemas

router = APIRouter(prefix="/schedules", tags=["schedules"])

def normalize_phone(phone: str) -> str:
    """
    Normaliza um número de telefone removendo todos os caracteres não-numéricos.
    Usado para garantir que a comparação entre exclusion_list e phones retornados
    pelo Chatwoot funcione independentemente do formato (+55, 55, etc).
    """
    return "".join(filter(str.isdigit, phone or ""))

def phones_match(phone_a: str, phone_b: str) -> bool:
    """
    Compara dois phones normalizados. Aceita match tanto pelo número completo
    quanto por sufixo (ex: '5585456571' bate com '558585456571').
    """
    a = normalize_phone(phone_a)
    b = normalize_phone(phone_b)
    if not a or not b:
        return False
    # Match exato
    if a == b:
        return True
    # Match por sufixo (um pode ter DDI e outro não)
    return a.endswith(b) or b.endswith(a)

def is_in_exclusions(phone: str, exclusions: set) -> bool:
    """Verifica se um phone está na lista de exclusões usando comparação flexível."""
    phone_norm = normalize_phone(phone)
    if phone_norm in exclusions:
        return True
    # Tenta match por sufixo com cada exclusão
    for excl in exclusions:
        excl_norm = normalize_phone(excl)
        if phone_norm and excl_norm:
            if phone_norm.endswith(excl_norm) or excl_norm.endswith(phone_norm):
                return True
    return False

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class ScheduleEventSchema(BaseModel):
    id: int
    title: str
    start: datetime
    type: str
    status: str
    contact_count: int
    funnel_name: Optional[str] = None
    template_name: Optional[str] = None
    private_message: Optional[str] = None
    is_dynamic_label: Optional[bool] = False
    dynamic_label_name: Optional[str] = None

class ScheduleUpdateSchema(BaseModel):
    new_start_time: datetime
@router.get("/", response_model=List[ScheduleEventSchema])
async def get_schedules(
    start: datetime,
    end: datetime,
    x_client_id: Optional[str] = Header(None),

    db: Session = Depends(get_db),
    current_user: User = Depends(require_feature("schedules"))
):
    # Local imports to avoid circular deps
    from models import ScheduledTrigger, Funnel
    import traceback
    
    # Simple debug print
    def log(msg):
        print(f"[SCHEDULES] {msg}")

    log(f"REQ: start={start}, end={end}, client={x_client_id}")

    """
    Retorna os agendamentos do cliente ativo dentro de um intervalo de datas.
    """
    if not x_client_id:
        log("ERROR: Missing Client ID")
        raise HTTPException(status_code=400, detail="X-Client-ID header missing")

    try:
        try:
            from services.bulk import sync_queued_dynamic_triggers
            await sync_queued_dynamic_triggers(db, int(x_client_id))
        except Exception as e_sync:
            log(f"WARNING: erro ao sincronizar triggers dinamicos: {e_sync}")

        triggers = db.query(ScheduledTrigger).filter(
            ScheduledTrigger.client_id == int(x_client_id),
            ScheduledTrigger.scheduled_time >= start,
            ScheduledTrigger.scheduled_time <= end,
            ScheduledTrigger.status != 'completed'
        ).all()
        
        log(f"QUERY: Found {len(triggers)} triggers")

        events = []
        for t in triggers:
            # Regra UX: Ocultar execuções/nós de delay de contatos individuais dentro de funis
            # A aba/calendário de Agendamentos deve exibir apenas os disparos e agendamentos principais.
            is_individual_funnel_step = not t.is_bulk and (
                t.contact_phone is not None or 
                t.current_node_id is not None or 
                t.parent_id is not None or 
                t.product_name == 'HIDDEN_CHILD'
            )
            if is_individual_funnel_step:
                continue

            # Define Título e Tipo
            if t.is_bulk:
                title = f"📢 Massa: {t.contact_name or t.template_name or 'Sem nome'}"
                event_type = "bulk"
            else:
                funnel = t.funnel
                funnel_name = funnel.name if funnel else "Funil Desconhecido"
                title = f"⚡ Funil: {funnel_name}"
                event_type = "funnel"

            # Contagem de contatos
            count = 0
            if t.is_bulk:
                 # Se for bulk, usa contacts_list se existir, senão 1
                 count = len(t.contacts_list) if t.contacts_list else 1
            else:
                 count = 1

            events.append({
                "id": t.id,
                "title": title,
                "start": t.scheduled_time,
                "type": event_type,
                "status": t.status,
                "contact_count": count,
                "funnel_name": t.funnel.name if t.funnel else None,
                "template_name": t.template_name,
                "private_message": t.private_message,
                "is_dynamic_label": getattr(t, "is_dynamic_label", False),
                "dynamic_label_name": getattr(t, "dynamic_label_name", None)
            })
        
        log(f"RESP: Returning {len(events)} events")
        return events

    except Exception as e:
        log(f"EXCEPTION: {str(e)}")
        log(traceback.format_exc())
        raise e

@router.patch("/{trigger_id}")
def update_schedule_time(
    trigger_id: int,
    update_data: ScheduleUpdateSchema,
    x_client_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_premium)
):
    from models import ScheduledTrigger

    if not x_client_id:
        raise HTTPException(status_code=400, detail="X-Client-ID header missing")

    trigger = db.query(ScheduledTrigger).filter(
        ScheduledTrigger.id == trigger_id,
        ScheduledTrigger.client_id == int(x_client_id)
    ).first()

    if not trigger:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")

    if trigger.status not in ["pending", "queued", "Queued"]:
         raise HTTPException(status_code=400, detail="Apenas agendamentos pendentes ou na fila podem ser movidos.")

    trigger.scheduled_time = update_data.new_start_time
    db.commit()
    db.refresh(trigger)
    
    return {"message": "Agendamento atualizado com sucesso", "new_time": trigger.scheduled_time}

@router.delete("/{trigger_id}")
def delete_schedule(
    trigger_id: int,
    x_client_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_premium)
):
    from models import ScheduledTrigger

    if not x_client_id:
         raise HTTPException(status_code=400, detail="X-Client-ID header missing")

    trigger = db.query(ScheduledTrigger).filter(
        ScheduledTrigger.id == trigger_id,
        ScheduledTrigger.client_id == int(x_client_id)
    ).first()

    if not trigger:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")
    
    if trigger.status == "processing":
        raise HTTPException(status_code=400, detail="Não é possível cancelar um disparo em andamento.")

    db.delete(trigger)
    db.commit()

    return {"message": "Agendamento cancelado com sucesso"}

@router.post("/{trigger_id}/dispatch")
def dispatch_now(
    trigger_id: int,
    x_client_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_premium)
):
    """Disparar agendamento imediatamente, setando scheduled_time para agora."""
    from models import ScheduledTrigger

    if not x_client_id:
        raise HTTPException(status_code=400, detail="X-Client-ID header missing")

    trigger = db.query(ScheduledTrigger).filter(
        ScheduledTrigger.id == trigger_id,
        ScheduledTrigger.client_id == int(x_client_id)
    ).first()

    if not trigger:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")
    
    if trigger.status not in ["pending", "queued", "Queued"]:
        raise HTTPException(status_code=400, detail="Apenas agendamentos pendentes podem ser disparados.")

    trigger.scheduled_time = datetime.utcnow()
    db.commit()

    return {"message": "Disparo iniciado! O worker processará em instantes."}

# --- RECURRING DISPATCH ENDPOINTS ---

@router.post("/recurring", response_model=schemas.RecurringTrigger)
def create_recurring_schedule(
    rt_data: schemas.RecurringTriggerCreate,
    x_client_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_premium)
):
    if not x_client_id:
        raise HTTPException(status_code=400, detail="X-Client-ID header missing")
    
    client_id = int(x_client_id)
    
    # Check if time is valid HH:mm
    if rt_data.scheduled_time:
        try:
            h, m = map(int, rt_data.scheduled_time.split(':'))
            if h < 0 or h > 23 or m < 0 or m > 59:
                 raise Exception()
        except:
            raise HTTPException(status_code=400, detail="Horário inválido. Use formato HH:mm.")

    # Create new RT
    rt_dump = rt_data.model_dump()
    if rt_dump.get("ab_test_config") is not None:
        from services.bulk_ab_test import normalize_ab_test_config
        try:
            rt_dump["ab_test_config"] = normalize_ab_test_config(rt_dump["ab_test_config"])
        except ValueError as e_ab:
            raise HTTPException(status_code=400, detail=str(e_ab))
        if rt_dump["ab_test_config"] and not rt_dump.get("template_name"):
            rt_dump["template_name"] = rt_dump["ab_test_config"]["variants"][0]["template_name"]

    db_rt = RecurringTrigger(
        client_id=client_id,
        **rt_dump
    )
    
    # Calculate initial next_run_at
    db_rt.next_run_at = calculate_next_run(
        base_date=datetime.now(timezone.utc),
        frequency=db_rt.frequency,
        days_of_week=db_rt.days_of_week,
        day_of_month=db_rt.day_of_month,
        scheduled_time_str=db_rt.scheduled_time or "09:00"
    )
    
    db.add(db_rt)
    db.commit()
    db.refresh(db_rt)
    return db_rt

@router.get("/recurring", response_model=schemas.RecurringEventListResponse)
def get_recurring_schedules(
    x_client_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user)
):
    if not x_client_id:
        raise HTTPException(status_code=400, detail="X-Client-ID header missing")
    
    client_id = int(x_client_id)
    records = db.query(RecurringTrigger).filter(RecurringTrigger.client_id == client_id).all()
    return {"items": records, "total": len(records)}

@router.delete("/recurring/{rt_id}")
def delete_recurring_schedule(
    rt_id: int,
    x_client_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_premium)
):
    if not x_client_id:
        raise HTTPException(status_code=400, detail="X-Client-ID header missing")
    
    record = db.query(RecurringTrigger).filter(
        RecurringTrigger.id == rt_id,
        RecurringTrigger.client_id == int(x_client_id)
    ).first()
    
    if not record:
        raise HTTPException(status_code=404, detail="Recorrência não encontrada")
    
    db.delete(record)
    db.commit()
    return {"message": "Desparo recorrente removido com sucesso"}

@router.patch("/recurring/{rt_id}", response_model=schemas.RecurringTrigger)
def update_recurring_schedule(
    rt_id: int,
    rt_data: schemas.RecurringTriggerUpdate,
    x_client_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_premium)
):
    if not x_client_id:
        raise HTTPException(status_code=400, detail="X-Client-ID header missing")
    
    client_id = int(x_client_id)
    record = db.query(RecurringTrigger).filter(
        RecurringTrigger.id == rt_id,
        RecurringTrigger.client_id == client_id
    ).first()
    
    if not record:
        raise HTTPException(status_code=404, detail="Recorrência não encontrada")
    
    # Update fields
    update_data = rt_data.model_dump(exclude_unset=True)
    if "ab_test_config" in update_data:
        from services.bulk_ab_test import normalize_ab_test_config
        raw_ab = update_data["ab_test_config"]
        if raw_ab is None or (isinstance(raw_ab, dict) and not raw_ab.get("enabled")):
            update_data["ab_test_config"] = None
        else:
            try:
                update_data["ab_test_config"] = normalize_ab_test_config(raw_ab)
            except ValueError as e_ab:
                raise HTTPException(status_code=400, detail=str(e_ab))
            if update_data["ab_test_config"] and not update_data.get("template_name"):
                update_data["template_name"] = update_data["ab_test_config"]["variants"][0]["template_name"]
    
    schedule_changed = False
    for key, value in update_data.items():
        if key in ['frequency', 'days_of_week', 'day_of_month', 'scheduled_time']:
            if getattr(record, key) != value:
                schedule_changed = True
        setattr(record, key, value)
    
    # Recalculate next_run_at if schedule relevant fields changed
    if schedule_changed:
        record.next_run_at = calculate_next_run(
            base_date=datetime.now(timezone.utc),
            frequency=record.frequency,
            days_of_week=record.days_of_week,
            day_of_month=record.day_of_month,
            scheduled_time_str=record.scheduled_time or "09:00"
        )
    
    db.commit()
    db.refresh(record)
    return record

@router.post("/recurring/{rt_id}/trigger", summary="Disparar uma recorrência manualmente agora")
async def trigger_recurring_manual(
    rt_id: int,
    x_client_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_premium)
):
    from models import ScheduledTrigger, WebhookLead
    
    if not x_client_id:
        raise HTTPException(status_code=400, detail="X-Client-ID header missing")
    
    client_id = int(x_client_id)
    rt = db.query(RecurringTrigger).filter(
        RecurringTrigger.id == rt_id,
        RecurringTrigger.client_id == client_id
    ).first()
    
    if not rt:
        raise HTTPException(status_code=404, detail="Recorrência não encontrada")
    
    # Resolve Contacts
    exclusions = set(rt.exclusion_list or [])
    final_contacts = []
    if rt.contacts_list:
        final_contacts = [c for c in rt.contacts_list if c.get('phone') not in exclusions]
        
    if rt.tag:
        # Buscar em tempo real do Chatwoot para garantir que removidos da etiqueta não apareçam
        try:
            chatwoot = ChatwootClient(client_id=client_id)
            cw_contacts = await chatwoot.get_contacts_by_label(rt.tag)
            tag_contacts = []
            for c in cw_contacts:
                phone_raw = c.get("phone_number") or ""
                phone_digits = "".join(filter(str.isdigit, phone_raw))
                if len(phone_digits) >= 8:
                    tag_contacts.append({"phone": phone_digits, "name": c.get("name")})
        except Exception as e:
            # Fallback para banco local se Chatwoot não estiver acessível
            from core.logger import logger
            logger.warning(f"⚠️ [RECURRING TRIGGER] Fallback para banco local ao buscar etiqueta '{rt.tag}': {e}")
            leads = db.query(WebhookLead).filter(
                WebhookLead.client_id == client_id,
                func.concat(',', func.replace(func.coalesce(WebhookLead.tags, ''), ', ', ','), ',').ilike(f"%,{rt.tag.strip()},%")
            ).all()
            tag_contacts = [{"phone": l.phone, "name": l.name} for l in leads]
        
        phones_in_list = {c.get('phone') for c in final_contacts}
        for tc in tag_contacts:
            if tc['phone'] not in phones_in_list and tc['phone'] not in exclusions:
                final_contacts.append(tc)

    # Aplicar filtros de público alvo (interação e data de criação) se configurados
    if rt.interaction_filter_days or rt.created_filter_days:
        final_contacts = filter_contacts_by_audience(
            db=db,
            client_id=client_id,
            contacts=final_contacts,
            interaction_days=rt.interaction_filter_days,
            created_days=rt.created_filter_days
        )

    if not final_contacts:
        raise HTTPException(status_code=400, detail="Nenhum contato encontrado para esta recorrência (filtros de público/etiqueta retornaram vazio).")

    # Prepara Teste A/B limpo e Proteção Utilidade para esta execução manual
    from services.bulk_ab_test import normalize_ab_test_config
    from services.bulk_utility_guard import build_utility_guard_config
    fresh_ab = None
    if getattr(rt, "ab_test_config", None):
        try:
            raw_ab = dict(rt.ab_test_config)
            raw_ab["failover_events"] = []
            raw_ab["variants"] = [
                {**v, "status": "active", "blocked_reason": None, "blocked_at": None, "rescued_from": 0, "rescued_to": 0}
                for v in (raw_ab.get("variants") or [])
            ]
            fresh_ab = normalize_ab_test_config(raw_ab)
        except ValueError:
            fresh_ab = None
    u_guard = build_utility_guard_config(
        enabled=bool(getattr(rt, "abort_on_utility_to_marketing", True)),
        template_name=rt.template_name,
        ab_config=fresh_ab,
        db=db,
        client_id=client_id,
    )
    init_pdata = {"utility_guard": u_guard} if u_guard else {}

    # Create ScheduledTrigger
    new_st = ScheduledTrigger(
        client_id=client_id,
        funnel_id=rt.funnel_id,
        template_name=rt.template_name,
        template_language=rt.template_language,
        template_components=rt.template_components,
        contacts_list=final_contacts,
        delay_seconds=rt.delay_seconds,
        concurrency_limit=rt.concurrency_limit,
        private_message=rt.private_message,
        private_message_delay=rt.private_message_delay,
        private_message_concurrency=rt.private_message_concurrency,
        direct_message=rt.direct_message,
        direct_message_params=rt.direct_message_params,
        status='queued',
        is_bulk=True,
        is_recurring=True,
        recurring_trigger_id=rt.id,
        button_actions=rt.button_actions,
        ab_test_config=fresh_ab,
        processed_data=init_pdata,
        scheduled_time=datetime.now(timezone.utc)
    )
    db.add(new_st)
    db.commit()
    db.refresh(new_st)

    return {"message": "Disparo manual agendado com sucesso!", "trigger_id": new_st.id}

@router.get("/recurring/{rt_id}/contacts")
async def get_recurring_contacts(
    rt_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    search: Optional[str] = Query(None, max_length=200),
    filter_type: Optional[str] = Query("all"),
    interaction_filter_days: Optional[int] = Query(None),
    created_filter_days: Optional[int] = Query(None),
    x_client_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user)
):
    if not x_client_id:
        raise HTTPException(status_code=400, detail="X-Client-ID header missing")

    page = max(1, page) if isinstance(page, int) else 1
    limit = max(1, min(limit, 100)) if isinstance(limit, int) else 50
    search = search.strip() if isinstance(search, str) and search.strip() else None
    filter_type = filter_type.strip().lower() if isinstance(filter_type, str) and filter_type.strip() else "all"
    eff_interaction_days = interaction_filter_days if isinstance(interaction_filter_days, int) else None
    eff_created_days = created_filter_days if isinstance(created_filter_days, int) else None

    client_id = int(x_client_id)
    record = db.query(RecurringTrigger).filter(
        RecurringTrigger.id == rt_id,
        RecurringTrigger.client_id == client_id
    ).first()

    if not record:
        raise HTTPException(status_code=404, detail="Recorrência não encontrada")

    if eff_interaction_days is None:
        eff_interaction_days = record.interaction_filter_days
    if eff_created_days is None:
        eff_created_days = record.created_filter_days

    def _matches_audience_days(c: dict) -> bool:
        now = datetime.now(timezone.utc)
        if eff_interaction_days:
            li = c.get("last_interaction_at")
            if not li:
                return False
            try:
                li_dt = datetime.fromisoformat(str(li).replace("Z", "+00:00"))
                if li_dt.tzinfo is None:
                    li_dt = li_dt.replace(tzinfo=timezone.utc)
                if (now - li_dt).total_seconds() / 86400.0 > eff_interaction_days:
                    return False
            except Exception:
                return False
        if eff_created_days:
            ca = c.get("created_at")
            if not ca:
                return False
            try:
                ca_dt = datetime.fromisoformat(str(ca).replace("Z", "+00:00"))
                if ca_dt.tzinfo is None:
                    ca_dt = ca_dt.replace(tzinfo=timezone.utc)
                if (now - ca_dt).total_seconds() / 86400.0 > eff_created_days:
                    return False
            except Exception:
                return False
        return True

    def _paginate_and_build(contacts_list: list, mode_val: str, extra: dict = None):
        total_general = len(contacts_list)
        needs_audience_eval = bool(eff_interaction_days or eff_created_days or filter_type in ("active", "excluded"))

        if needs_audience_eval:
            enriched_all = enrich_contacts_with_audience_data(db, client_id, contacts_list)
            active_list = []
            excluded_list = []
            for c in enriched_all:
                matches = _matches_audience_days(c)
                c["matchesAudience"] = matches
                if not c.get("is_excluded") and matches:
                    active_list.append(c)
                else:
                    excluded_list.append(c)
            if filter_type == "active":
                filtered = active_list
            elif filter_type == "excluded":
                filtered = excluded_list
            else:
                filtered = enriched_all
            active_count = len(active_list)
            excluded_count = len(excluded_list)
            total_filtered = len(filtered)
            start_idx = (page - 1) * limit
            page_contacts = filtered[start_idx:start_idx + limit]
        else:
            active_count = sum(1 for c in contacts_list if not c.get("is_excluded"))
            excluded_count = total_general - active_count
            total_filtered = total_general
            start_idx = (page - 1) * limit
            page_slice = contacts_list[start_idx:start_idx + limit]
            page_contacts = enrich_contacts_with_audience_data(db, client_id, page_slice) if page_slice else []

        total_pages = max(1, math.ceil(total_filtered / limit)) if limit else 1
        payload = {
            "contacts": page_contacts,
            "items": page_contacts,
            "mode": mode_val,
            "count": total_general,
            "total": total_filtered,
            "active_count": active_count,
            "excluded_count": excluded_count,
            "page": page,
            "limit": limit,
            "total_pages": total_pages,
            "exclusion_list": list(exclusions),
            "interaction_filter_days": record.interaction_filter_days,
            "created_filter_days": record.created_filter_days,
        }
        if extra:
            payload.update(extra)
        return payload

    exclusions = set(record.exclusion_list or [])
    if record.tag:
        from core.logger import logger
        contacts = []
        source = "local_db"
        live_phones = set()

        try:
            lead_query = db.query(WebhookLead).filter(
                WebhookLead.client_id == client_id,
                func.concat(',', func.replace(func.coalesce(WebhookLead.tags, ''), ', ', ','), ',').ilike(f"%,{record.tag.strip()},%")
            )
            if search:
                term = f"%{search}%"
                lead_query = lead_query.filter(
                    or_(
                        WebhookLead.name.ilike(term),
                        WebhookLead.phone.ilike(term),
                        WebhookLead.email.ilike(term),
                    )
                )
            for lead in lead_query.order_by(WebhookLead.created_at.desc(), WebhookLead.id.desc()).yield_per(500):
                if lead.phone in live_phones:
                    continue
                live_phones.add(lead.phone)
                contacts.append({
                    "phone": lead.phone,
                    "name": lead.name or "Sem Nome",
                    "email": lead.email or "-",
                    "is_excluded": is_in_exclusions(lead.phone, exclusions)
                })
        except Exception as e:
            logger.error(f"❌ Erro ao buscar contatos da etiqueta no banco local: {e}")

        if record.contacts_list:
            for c in record.contacts_list:
                phone = c.get('phone')
                if phone:
                    phone_digits = "".join(filter(str.isdigit, str(phone)))
                    if not is_in_exclusions(phone_digits, live_phones):
                        exclusions.add(phone_digits)
                        if not search or search.lower() in str(c.get('name') or '').lower() or search in phone_digits:
                            contacts.append({
                                "phone": phone_digits,
                                "name": c.get('name') or "Sem Nome",
                                "email": c.get('email', '-'),
                                "is_excluded": True
                            })
        existing_phones = {c["phone"] for c in contacts}
        for excluded_phone in exclusions:
            if excluded_phone not in existing_phones:
                if not search or search in str(excluded_phone):
                    contacts.append({
                        "phone": excluded_phone,
                        "name": "Contato Removido",
                        "email": "-",
                        "is_excluded": True
                    })

        return _paginate_and_build(contacts, "tag", {"tag": record.tag, "source": source})

    if record.contacts_list:
        contacts = []
        for c in record.contacts_list:
            c_phone = str(c.get('phone') or '')
            c_name = str(c.get('name') or 'Sem Nome')
            c_email = str(c.get('email') or '-')
            if search and (search.lower() not in c_name.lower() and search not in c_phone and search.lower() not in c_email.lower()):
                continue
            contacts.append({
                "phone": c.get('phone'),
                "name": c_name,
                "email": c_email,
                "is_excluded": is_in_exclusions(c_phone, exclusions),
                "created_at": c.get('created_at')
            })

        existing_phones = {c["phone"] for c in contacts}
        for excluded_phone in exclusions:
            if excluded_phone not in existing_phones:
                if not search or search in str(excluded_phone):
                    contacts.append({
                        "phone": excluded_phone,
                        "name": "Contato Removido",
                        "email": "-",
                        "is_excluded": True,
                        "created_at": None
                    })

        return _paginate_and_build(contacts, "static")

    return {
        "contacts": [],
        "items": [],
        "mode": "none",
        "count": 0,
        "total": 0,
        "active_count": 0,
        "excluded_count": 0,
        "page": page,
        "limit": limit,
        "total_pages": 1,
        "exclusion_list": [],
        "interaction_filter_days": record.interaction_filter_days,
        "created_filter_days": record.created_filter_days
    }
