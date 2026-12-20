from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, func, case
from typing import List, Optional
import models, schemas
import csv, io, math, re
from core.deps import get_current_user, get_db, get_validated_client_id
from config_loader import get_setting
from services.trigger_contact_tags import TagFilter, count_tags, load_client_tags_by_suffix, tags_for_phone
from services.unified_labels.helpers import phone_suffix

router = APIRouter()

_RETRY_SUFFIX_RE = re.compile(r"\s*\(Tentativa \d+/\d+ agendada em \d+ min\)\s*$")


def strip_retry_suffix(reason: str) -> str:
    """Remove o sufixo de agendamento da retentativa, mantendo só o erro que a originou."""
    return _RETRY_SUFFIX_RE.sub("", reason or "").strip()

@router.get("/{trigger_id}/messages", summary="Listar Mensagens de um Disparo")
async def get_trigger_messages(
    trigger_id: int,
    status_filter: Optional[str] = None,
    message_type: Optional[str] = None,
    failure_reason: Optional[str] = None,
    search_phone: Optional[str] = None,
    filter_ddi: Optional[str] = None,
    filter_ddd: Optional[str] = None,
    tags: Optional[List[str]] = Query(None),
    exclude_tags: Optional[List[str]] = Query(None),
    tag_mode: Optional[str] = "OR",
    limit: int = Query(20, ge=1, le=500),
    skip: int = Query(0, ge=0),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    skip = max(0, skip) if isinstance(skip, int) else 0
    limit = max(1, min(limit, 500)) if isinstance(limit, int) else 20
    trigger = db.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.id == trigger_id, models.ScheduledTrigger.client_id == client_id).first()

    
    if not trigger: raise HTTPException(status_code=404, detail="Disparo não encontrado")
    
    all_trigger_ids = [trigger_id]
    child_ids = [c[0] for c in db.query(models.ScheduledTrigger.id).filter(models.ScheduledTrigger.parent_id == trigger_id).all()]
    all_trigger_ids += child_ids

    # Etiquetas do cadastro único (contato + conversa) para exibir e filtrar
    tag_filter = TagFilter(tags, exclude_tags, tag_mode)
    client_tags_map = load_client_tags_by_suffix(db, client_id)

    # Tratamento dedicado para listar a lista original do disparo: restantes (não processados) ou total
    if status_filter in ('remaining', 'total'):
        is_total_list = status_filter == 'total'
        from services.utils.phone_utils import normalize_phone
        raw_contacts = trigger.contacts_list or []

        existing_statuses = db.query(models.MessageStatus.phone_number, models.MessageStatus.status, models.MessageStatus.failure_reason).filter(
            models.MessageStatus.trigger_id.in_(all_trigger_ids)
        ).all()

        processed_phone_counts = {}
        for row in existing_statuses:
            p_val = getattr(row, 'phone_number', None) if hasattr(row, 'phone_number') else (row[0] if row else None)
            p_norm = normalize_phone(p_val)
            if p_norm:
                processed_phone_counts[p_norm] = processed_phone_counts.get(p_norm, 0) + 1
                if len(p_norm) >= 8:
                    p_suf = p_norm[-8:]
                    processed_phone_counts[p_suf] = processed_phone_counts.get(p_suf, 0) + 1

        remaining_items = []
        seen_raw_phones = {}
        unique_reasons_remaining = set()
        tab_tags = []

        for idx, c in enumerate(raw_contacts):
            phone_raw = c if isinstance(c, str) else (c.get('phone') or c.get('telefone') or c.get('whatsapp') or c.get('contact_phone') or c.get('phone_number') or c.get('number') or ((c.get('meta') or {}).get('sender') or {}).get('phone_number') or '')
            p_norm = normalize_phone(phone_raw)
            name = '' if isinstance(c, str) else (c.get('nome') or c.get('name') or c.get('full_name') or c.get('contact_name') or c.get('{{1}}') or c.get('1') or '')
            tags_raw = '' if isinstance(c, str) else (c.get('tags') or c.get('rowTags') or '')
            if isinstance(tags_raw, list):
                tags_raw = ', '.join(t for t in tags_raw if isinstance(t, str))
            contact_tags = tags_for_phone(client_tags_map, phone_raw, tags_raw if isinstance(tags_raw, str) else None)

            is_dup = False
            if p_norm:
                seen_raw_phones[p_norm] = seen_raw_phones.get(p_norm, 0) + 1
                if seen_raw_phones[p_norm] > 1:
                    is_dup = True

            suffix = p_norm[-8:] if len(p_norm) >= 8 else p_norm
            is_processed = False
            if p_norm and processed_phone_counts.get(p_norm, 0) > 0:
                processed_phone_counts[p_norm] -= 1
                if suffix and processed_phone_counts.get(suffix, 0) > 0:
                    processed_phone_counts[suffix] -= 1
                is_processed = True
            elif suffix and processed_phone_counts.get(suffix, 0) > 0:
                processed_phone_counts[suffix] -= 1
                is_processed = True

            if is_total_list or not is_processed:
                if is_total_list:
                    reason = None
                elif not p_norm:
                    reason = "Telefone ausente ou inválido"
                elif is_dup:
                    reason = "Número duplicado na lista (ignorado para evitar repetição)"
                elif trigger.status in ('completed', 'failed', 'aborted', 'cancelled'):
                    reason = "Não disparado (interrupção do lote)"
                else:
                    reason = "Pendente de envio"

                if reason:
                    unique_reasons_remaining.add(reason)
                tab_tags.append(contact_tags)

                clean_p = "".join(filter(str.isdigit, str(phone_raw)))
                if search_phone and "".join(filter(str.isdigit, search_phone)) not in clean_p:
                    continue
                if filter_ddi and not clean_p.startswith("".join(filter(str.isdigit, filter_ddi))):
                    continue
                if filter_ddd:
                    c_ddd = "".join(filter(str.isdigit, filter_ddd))
                    if not (clean_p.startswith(f"55{c_ddd}") or clean_p.startswith(c_ddd)):
                        continue
                if not is_total_list and failure_reason and failure_reason != 'all' and reason != failure_reason:
                    continue
                if tag_filter.active and not tag_filter.matches(contact_tags):
                    continue

                remaining_items.append({
                    "id": f"rem_{trigger_id}_{idx+1}",
                    "trigger_id": trigger_id,
                    "message_id": f"virtual_rem_{idx+1}",
                    "phone_number": str(phone_raw) if phone_raw else "Sem número",
                    "status": "pending",
                    "failure_reason": reason,
                    "is_interaction": False,
                    "message_type": "TEMPLATE" if trigger.template_name else "FREE_MESSAGE",
                    "meta_price_category": None,
                    "meta_price_brl": 0.0,
                    "content": trigger.template_name or "Disparo em Massa",
                    "private_note_posted": False,
                    "memory_webhook_status": None,
                    "memory_webhook_error": None,
                    "chatwoot_conversation_id": None,
                    "chatwoot_account_id": None,
                    "chatwoot_inbox_id": None,
                    "timestamp": trigger.created_at.isoformat() if trigger.created_at else None,
                    "updated_at": trigger.updated_at.isoformat() if trigger.updated_at else None,
                    "contact_name": name or str(phone_raw),
                    "chatwoot_url": None,
                    "lead_tags": ", ".join(contact_tags) or None,
                    "failure_resolution": None,
                    "failure_resolved_at": None,
                    "is_remaining": not is_total_list,
                    "is_bulk_raw": is_total_list
                })

        total_rem = len(remaining_items)
        paginated_rem = remaining_items[skip : skip + limit]

        total_c = trigger.total_contacts or len(raw_contacts)
        proc_num = (trigger.total_sent or 0) + (trigger.total_failed or 0) + (trigger.total_skipped or 0) + (trigger.total_blocked or 0)
        counts = {
            "all": total_c,
            "sent": trigger.total_sent or 0,
            "delivered": trigger.total_delivered or 0,
            "read": trigger.total_read or 0,
            "failed": trigger.total_failed or 0,
            "blocked": trigger.total_blocked or 0,
            "skipped": trigger.total_skipped or 0,
            "interaction": trigger.total_interactions or 0,
            "queue": max(0, (trigger.total_sent or 0) - (trigger.total_delivered or 0)),
            "free": 0,
            "template": 0,
            "private_note": trigger.total_private_notes or 0,
            "remaining": max(0, total_c - proc_num),
            "total": len(raw_contacts)
        }
        return {
            "items": paginated_rem,
            "counts": counts,
            "total": total_rem,
            "failure_reasons": sorted(list(unique_reasons_remaining)),
            "available_tags": count_tags(tab_tags)
        }

    base_query = db.query(models.MessageStatus).filter(models.MessageStatus.trigger_id == trigger_id)
    
    # Guardar cópia da query base antes de aplicar filtros específicos para calcular a contagem total correta de cada tab
    counts_query = base_query
    
    # Extract unique failure reasons from the database for these triggers
    reasons_filter_cond = models.MessageStatus.status == 'failed'
    if status_filter == 'blocked':
        reasons_filter_cond = models.MessageStatus.failure_reason == 'BLOCKED_VIA_BUTTON'
    elif status_filter == 'failed':
        from sqlalchemy import and_
        reasons_filter_cond = and_(
            models.MessageStatus.status == 'failed',
            or_(
                models.MessageStatus.failure_reason == None,
                models.MessageStatus.failure_reason != 'BLOCKED_VIA_BUTTON'
            )
        )
    elif status_filter == 'retrying':
        # Painel "Em Retentativa": motivos vêm do erro que levou o contato à fila de retentativa
        reasons_filter_cond = models.MessageStatus.status == 'retrying'

    reasons_rows = db.query(models.MessageStatus.failure_reason, func.count(models.MessageStatus.id)).\
        filter(models.MessageStatus.trigger_id.in_(all_trigger_ids), reasons_filter_cond, models.MessageStatus.failure_reason != None, models.MessageStatus.failure_reason != '').\
        group_by(models.MessageStatus.failure_reason).all()
    failure_reason_counts = {}
    for reason_text, reason_count in reasons_rows:
        if not reason_text:
            continue
        # Em retentativa, agrupa pelo erro base (ignora o sufixo "Tentativa N/M agendada em X min")
        key = strip_retry_suffix(reason_text) if status_filter == 'retrying' else reason_text
        failure_reason_counts[key] = failure_reason_counts.get(key, 0) + reason_count
    unique_reasons = sorted(failure_reason_counts.keys())
 
    if status_filter:
        if status_filter == 'delivered':
            base_query = base_query.filter(or_(models.MessageStatus.status.in_(['delivered', 'read', 'interaction']), models.MessageStatus.delivered_counted == True, models.MessageStatus.is_interaction == True))
        elif status_filter == 'read':
            base_query = base_query.filter(or_(models.MessageStatus.status.in_(['read', 'interaction']), models.MessageStatus.is_interaction == True, models.MessageStatus.read_counted == True))
        elif status_filter == 'failed':
            base_query = db.query(models.MessageStatus).filter(
                models.MessageStatus.trigger_id.in_(all_trigger_ids),
                models.MessageStatus.status == 'failed',
                or_(
                    models.MessageStatus.failure_reason == None,
                    models.MessageStatus.failure_reason != 'BLOCKED_VIA_BUTTON'
                )
            )
        elif status_filter == 'sent':
            base_query = base_query.filter(
                or_(
                    models.MessageStatus.status.in_(['sent', 'delivered', 'read', 'interaction']),
                    models.MessageStatus.delivered_counted == True,
                    models.MessageStatus.read_counted == True
                )
            )
        elif status_filter == 'queue':
            base_query = base_query.filter(
                models.MessageStatus.status == 'sent',
                models.MessageStatus.delivered_counted == False,
                models.MessageStatus.read_counted == False
            )
        elif status_filter == 'blocked':
            base_query = base_query.filter(models.MessageStatus.failure_reason == 'BLOCKED_VIA_BUTTON')
        elif status_filter in ('interaction', 'interactions'):
            if trigger.is_bulk:
                interaction_phones = db.query(models.MessageStatus.phone_number).filter(
                    models.MessageStatus.trigger_id.in_(all_trigger_ids),
                    or_(models.MessageStatus.is_interaction == True, models.MessageStatus.interaction_counted == True),
                    or_(models.MessageStatus.failure_reason == None, models.MessageStatus.failure_reason != 'BLOCKED_VIA_BUTTON')
                ).distinct().all()
                interaction_phones = [p[0] for p in interaction_phones if p[0]]
                base_query = base_query.filter(models.MessageStatus.phone_number.in_(interaction_phones))
            else:
                base_query = base_query.filter(or_(models.MessageStatus.is_interaction == True, models.MessageStatus.interaction_counted == True), or_(models.MessageStatus.failure_reason == None, models.MessageStatus.failure_reason != 'BLOCKED_VIA_BUTTON'))
        elif status_filter == 'skipped':
            base_query = base_query.filter(models.MessageStatus.status == 'skipped')
        elif status_filter == 'retrying':
            base_query = base_query.filter(models.MessageStatus.status == 'retrying')
        elif status_filter == 'private_note':
            base_query = base_query.filter(models.MessageStatus.private_note_posted == True)

    # Etiquetas presentes na aba atual (antes de busca/DDI/DDD/etiqueta) para montar o filtro
    tab_tags_by_suffix = {}
    for (tab_phone,) in base_query.with_entities(models.MessageStatus.phone_number).distinct().all():
        tab_suf = phone_suffix(tab_phone) or str(tab_phone or "")
        if tab_suf and tab_suf not in tab_tags_by_suffix:
            tab_tags_by_suffix[tab_suf] = tags_for_phone(client_tags_map, tab_phone)
    available_tags = count_tags(tab_tags_by_suffix.values())

    if failure_reason and failure_reason != 'all':
        if status_filter == 'retrying':
            base_query = base_query.filter(or_(
                models.MessageStatus.failure_reason == failure_reason,
                models.MessageStatus.failure_reason.startswith(f"{failure_reason} (Tentativa ", autoescape=True)
            ))
        else:
            base_query = base_query.filter(models.MessageStatus.failure_reason == failure_reason)

    if message_type:
        if message_type == 'template': 
            base_query = base_query.filter(models.MessageStatus.message_type == 'TEMPLATE')
        elif message_type == 'free': 
            base_query = base_query.filter(models.MessageStatus.message_type.in_(['FREE_MESSAGE', 'DIRECT_MESSAGE']))

    # Filtros de Busca por Telefone, DDI e DDD
    if search_phone:
        # Remove caracteres não numéricos para garantir comparação correta
        clean_search = "".join(filter(str.isdigit, search_phone))
        if clean_search:
            base_query = base_query.filter(models.MessageStatus.phone_number.like(f"%{clean_search}%"))
            
    if filter_ddi:
        clean_ddi = "".join(filter(str.isdigit, filter_ddi))
        if clean_ddi:
            if clean_ddi == '55':
                base_query = base_query.filter(or_(
                    models.MessageStatus.phone_number.like("55%"),
                    func.length(models.MessageStatus.phone_number) == 10,
                    func.length(models.MessageStatus.phone_number) == 11
                ))
            else:
                base_query = base_query.filter(models.MessageStatus.phone_number.like(f"{clean_ddi}%"))
            
    if filter_ddd:
        clean_ddd = "".join(filter(str.isdigit, filter_ddd))
        if clean_ddd:
            if filter_ddi:
                clean_ddi = "".join(filter(str.isdigit, filter_ddi))
                base_query = base_query.filter(models.MessageStatus.phone_number.like(f"{clean_ddi}{clean_ddd}%"))
            else:
                base_query = base_query.filter(or_(
                    models.MessageStatus.phone_number.like(f"55{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"1{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"351{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"34{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"54{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"52{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"44{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"39{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"33{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"49{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"56{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"57{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"598{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"595{clean_ddd}%"),
                    models.MessageStatus.phone_number.like(f"{clean_ddd}%")
                ))

    if tag_filter.active:
        candidate_phones = [row[0] for row in base_query.with_entities(models.MessageStatus.phone_number).distinct().all()]
        matched_phones = [p for p in candidate_phones if tag_filter.matches(tags_for_phone(client_tags_map, p))]
        base_query = base_query.filter(models.MessageStatus.phone_number.in_(matched_phones))

    if trigger.is_bulk:
        subquery = base_query.with_entities(func.max(models.MessageStatus.id)).group_by(models.MessageStatus.phone_number)
        base_query = db.query(models.MessageStatus).filter(models.MessageStatus.id.in_(subquery))

    total = base_query.count()
    items = base_query.order_by(models.MessageStatus.updated_at.desc(), models.MessageStatus.id.desc()).offset(skip).limit(limit).all()
    
    # Fallback virtual para quando não há registros no MessageStatus (por ex: disparos de funil antigos ou em lote em andamento)
    virtual_items = []
    if total == 0 and trigger.is_bulk and not tag_filter.active:
        children = db.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.parent_id == trigger_id).all()
        if children:
            for child in children:
                # Collect failure reason from virtual items if failed
                if child.status == 'failed' and child.failure_reason:
                    if child.failure_reason not in unique_reasons:
                        unique_reasons.append(child.failure_reason)

                # Filtrar pelo status solicitado se aplicável
                if status_filter == 'failed' and child.status not in ('failed', 'aborted', 'cancelled'):
                    continue
                if status_filter in ('delivered', 'read', 'sent') and child.status not in ('completed', 'processing'):
                    continue
                if status_filter in ('interaction', 'interactions') and not child.is_interaction:
                    continue
                if status_filter == 'blocked' and not child.skip_block_check:
                    continue
                if status_filter == 'skipped' and child.status != 'skipped':
                    continue
                if status_filter in ('queue', 'private_note'):
                    continue
                
                # Filter virtual items by failure reason if requested
                if failure_reason and failure_reason != 'all' and child.failure_reason != failure_reason:
                    continue

                virtual_items.append({
                    "id": child.id,
                    "trigger_id": trigger_id,
                    "message_id": f"virtual_{child.id}",
                    "phone_number": child.contact_phone,
                    "status": "skipped" if child.status == 'skipped' else ("sent" if child.status in ('completed', 'processing') else ("failed" if child.status == 'failed' else "cancelled")),
                    "failure_reason": child.failure_reason,
                    "is_interaction": False,
                    "message_type": "FREE_MESSAGE",
                    "meta_price_category": None,
                    "meta_price_brl": 0.0,
                    "content": f"[Funil] {trigger.funnel.name if trigger.funnel else 'Funil'}",
                    "private_note_posted": False,
                    "memory_webhook_status": None,
                    "memory_webhook_error": None,
                    "chatwoot_conversation_id": child.conversation_id,
                    "chatwoot_account_id": child.chatwoot_account_id,
                    "chatwoot_inbox_id": child.chatwoot_inbox_id,
                    "timestamp": child.created_at.isoformat() if child.created_at else None,
                    "updated_at": child.updated_at.isoformat() if child.updated_at else None,
                    "contact_name": child.contact_name or child.contact_phone,
                    "chatwoot_url": None,
                    "lead_tags": None,
                    "failure_resolution": None,
                    "failure_resolved_at": None
                })
        elif trigger.contacts_list:
            is_lost_status = counts_query.count() == 0 and ((trigger.total_sent or 0) > 0 or (trigger.total_failed or 0) > 0)
            is_pending_bulk = (trigger.total_sent or 0) == 0 and status_filter in (None, 'all', 'total')
            
            if is_pending_bulk or is_lost_status:
                raw = trigger.contacts_list or []
                for idx, c in enumerate(raw):
                    phone = c if isinstance(c, str) else (c.get('phone') or c.get('whatsapp') or c.get('telefone') or c.get('number') or '')
                    name = '' if isinstance(c, str) else (c.get('nome') or c.get('name') or c.get('full_name') or c.get('{{1}}') or c.get('1') or '')
                    if not phone: continue

                    clean_p = "".join(filter(str.isdigit, str(phone)))
                    if search_phone and clean_p and "".join(filter(str.isdigit, search_phone)) not in clean_p:
                        continue
                    if filter_ddi and clean_p and not clean_p.startswith("".join(filter(str.isdigit, filter_ddi))):
                        continue
                    if filter_ddd:
                        c_ddd = "".join(filter(str.isdigit, filter_ddd))
                        if clean_p and not (clean_p.startswith(f"55{c_ddd}") or clean_p.startswith(c_ddd)):
                            continue

                    v_status = "pending"
                    v_reason = None
                    if is_lost_status:
                        if status_filter == 'failed':
                            if (trigger.total_failed or 0) == 0:
                                continue
                            v_status = "failed"
                            v_reason = trigger.failure_reason or "Falha no envio (registro redefinido)"
                        elif status_filter in ('sent', 'delivered'):
                            v_status = "sent"
                        elif status_filter not in (None, 'all', 'total'):
                            continue

                    if v_reason and v_reason not in unique_reasons:
                        unique_reasons.append(v_reason)

                    virtual_items.append({
                        "id": idx + 1,
                        "trigger_id": trigger_id,
                        "message_id": f"virtual_raw_{idx+1}",
                        "phone_number": str(phone),
                        "status": v_status,
                        "failure_reason": v_reason,
                        "is_interaction": False,
                        "message_type": "TEMPLATE" if trigger.template_name else "FREE_MESSAGE",
                        "meta_price_category": None,
                        "meta_price_brl": 0.0,
                        "content": trigger.template_name or "Disparo em Massa",
                        "private_note_posted": False,
                        "memory_webhook_status": None,
                        "memory_webhook_error": None,
                        "chatwoot_conversation_id": None,
                        "chatwoot_account_id": trigger.chatwoot_account_id,
                        "chatwoot_inbox_id": trigger.chatwoot_inbox_id,
                        "timestamp": trigger.created_at.isoformat() if trigger.created_at else None,
                        "updated_at": trigger.created_at.isoformat() if trigger.created_at else None,
                        "contact_name": name or str(phone),
                        "chatwoot_url": None,
                        "lead_tags": None,
                        "failure_resolution": None,
                        "failure_resolved_at": None
                    })
        
        total = len(virtual_items)
        virtual_items = virtual_items[skip:skip+limit]

    base_url = get_setting("CHATWOOT_URL", "https://app.chatwoot.com", client_id=trigger.client_id)
    if base_url.endswith("/"): base_url = base_url[:-1]

    contacts_map = {}
    if trigger.is_bulk and trigger.contacts_list:
        for c in trigger.contacts_list:
            if isinstance(c, dict):
                p = c.get('phone') or c.get('telefone') or c.get('whatsapp') or ''
                if p:
                    clean_p = "".join(filter(str.isdigit, str(p)))
                    name = c.get('{{1}}') or c.get('1') or c.get('nome') or c.get('name') or c.get('full_name') or c.get('contact_name') or ""
                    if clean_p: contacts_map[clean_p] = name


    serialized_items = []
    if len(virtual_items) > 0:
        serialized_items = virtual_items
    else:
        for item in items:
            clean_item_p = "".join(filter(str.isdigit, str(item.phone_number)))
            item.contact_name = contacts_map.get(clean_item_p) or trigger.contact_name
            convo_id = item.chatwoot_conversation_id or (trigger.conversation_id if not trigger.is_bulk else None)
            account_id = item.chatwoot_account_id or trigger.chatwoot_account_id
            if convo_id and account_id: item.chatwoot_url = f"{base_url}/app/accounts/{account_id}/conversations/{convo_id}"
            else: item.chatwoot_url = None
            
            lead_tags = ", ".join(tags_for_phone(client_tags_map, item.phone_number)) or None

            reason_out = item.failure_reason
            if (
                item.status == "skipped"
                and trigger.template_name
                and reason_out
                and "últimas 24h" in reason_out
                and "último envio em" not in reason_out
            ):
                try:
                    from services.template_history_service import format_skip_24h_reason, get_last_template_sent_at
                    last_dt = get_last_template_sent_at(db, client_id, item.phone_number, trigger.template_name)
                    if last_dt:
                        reason_out = format_skip_24h_reason(last_dt)
                except Exception:
                    pass

            item_dict = {
                "id": item.id,
                "trigger_id": item.trigger_id,
                "message_id": item.message_id,
                "phone_number": item.phone_number,
                "status": item.status,
                "failure_reason": reason_out,
                "is_interaction": item.is_interaction,
                "message_type": item.message_type,
                "meta_price_category": item.meta_price_category,
                "meta_price_brl": item.meta_price_brl,
                "content": item.content,
                "private_note_posted": item.private_note_posted,
                "memory_webhook_status": item.memory_webhook_status,
                "memory_webhook_error": item.memory_webhook_error,
                "chatwoot_conversation_id": item.chatwoot_conversation_id,
                "chatwoot_account_id": item.chatwoot_account_id,
                "chatwoot_inbox_id": item.chatwoot_inbox_id,
                "timestamp": item.timestamp.isoformat() if item.timestamp else None,
                "updated_at": item.updated_at.isoformat() if item.updated_at else None,
                "contact_name": item.contact_name,
                "chatwoot_url": item.chatwoot_url,
                "lead_tags": lead_tags,
                "failure_resolution": item.failure_resolution,
                "failure_resolved_at": item.failure_resolved_at.isoformat() if item.failure_resolved_at else None,
                "retry_count": int(getattr(item, "retry_count", 0) or 0),
                "max_retries": int(getattr(item, "max_retries", 3) or 3),
                "next_retry_at": item.next_retry_at.isoformat() if getattr(item, "next_retry_at", None) else None,
            }
            serialized_items.append(item_dict)

    full_query = db.query(models.MessageStatus).filter(models.MessageStatus.trigger_id == trigger_id)
    if message_type:
        if message_type == 'template': full_query = full_query.filter(models.MessageStatus.message_type == 'TEMPLATE')
        elif message_type == 'free': full_query = full_query.filter(models.MessageStatus.message_type.in_(['FREE_MESSAGE', 'DIRECT_MESSAGE']))
    
    if full_query.count() == 0 and trigger.is_bulk:
        counts = {
            "all": trigger.total_contacts or 0,
            "sent": trigger.total_sent or 0,
            "delivered": trigger.total_delivered or 0,
            "read": trigger.total_read or 0,
            "failed": trigger.total_failed or 0,
            "free": trigger.total_sent or 0,
            "template": 0,
            "blocked": trigger.total_blocked or 0,
            "interaction": trigger.total_interactions or 0,
            "private_note": trigger.total_private_notes or 0,
            "queue": max(0, (trigger.total_sent or 0) - (trigger.total_delivered or 0)),
            "remaining": 0
        }
    else:
        # Se for bulk, calcular contadores baseado na query agrupada por telefone para garantir contagens únicas
        from sqlalchemy import and_
        if trigger.is_bulk:
            # Para bulk: usar os valores já salvos pelo reconcile no trigger.
            # Isso garante que os números nos tabs do modal são IDÊNTICOS aos dos ícones
            # da linha, sem recalcular com lógica SQL diferente que pode divergir.
            # Campos não armazenados no trigger (free, template, private_note) ainda são
            # calculados via SQL.
            total_c = trigger.total_contacts or counts_query.count()
            retrying_cnt = counts_query.filter(models.MessageStatus.status == 'retrying').count()
            proc_num = (trigger.total_sent or 0) + (trigger.total_failed or 0) + (trigger.total_skipped or 0) + (trigger.total_blocked or 0) + retrying_cnt
            counts = {
                "all": total_c,
                "sent": trigger.total_sent or 0,
                "delivered": trigger.total_delivered or 0,
                "read": trigger.total_read or 0,
                "failed": trigger.total_failed or 0,
                "blocked": trigger.total_blocked or 0,
                "skipped": trigger.total_skipped or 0,
                "interaction": trigger.total_interactions or 0,
                "queue": counts_query.filter(
                    models.MessageStatus.status == 'sent',
                    models.MessageStatus.delivered_counted == False,
                    models.MessageStatus.read_counted == False
                ).count(),
                "retrying": retrying_cnt,
                "free": counts_query.filter(models.MessageStatus.message_type.in_(['FREE_MESSAGE', 'DIRECT_MESSAGE'])).count(),
                "template": counts_query.filter(models.MessageStatus.message_type == 'TEMPLATE').count(),
                "private_note": trigger.total_private_notes if (trigger.total_private_notes is not None and trigger.total_private_notes > 0) else counts_query.filter(models.MessageStatus.private_note_posted == True).count(),
                "remaining": max(0, total_c - proc_num),
            }
        else:
            counts = {
                "all": full_query.count(),
                "sent": full_query.filter(or_(
                    models.MessageStatus.status.in_(['sent', 'delivered', 'read', 'interaction']),
                    models.MessageStatus.delivered_counted == True,
                    models.MessageStatus.read_counted == True
                )).count(),
                "delivered": full_query.filter(or_(
                    models.MessageStatus.status.in_(['delivered', 'read', 'interaction']),
                    models.MessageStatus.delivered_counted == True,
                    models.MessageStatus.is_interaction == True
                )).count(),
                "read": full_query.filter(or_(
                    models.MessageStatus.status.in_(['read', 'interaction']),
                    models.MessageStatus.read_counted == True,
                    and_(models.MessageStatus.is_interaction == True, models.MessageStatus.status != 'sent')
                )).count(),
                "failed": full_query.filter(models.MessageStatus.status == 'failed', or_(models.MessageStatus.failure_reason == None, models.MessageStatus.failure_reason != 'BLOCKED_VIA_BUTTON')).count(),
                "free": full_query.filter(models.MessageStatus.message_type.in_(['FREE_MESSAGE', 'DIRECT_MESSAGE'])).count(),
                "template": full_query.filter(models.MessageStatus.message_type == 'TEMPLATE').count(),
                "blocked": full_query.filter(models.MessageStatus.failure_reason == 'BLOCKED_VIA_BUTTON').count(),
                "skipped": full_query.filter(models.MessageStatus.status == 'skipped').count(),
                "interaction": full_query.filter(or_(models.MessageStatus.is_interaction == True, models.MessageStatus.interaction_counted == True)).count(),
                "private_note": full_query.filter(models.MessageStatus.private_note_posted == True).count(),
                "queue": full_query.filter(
                    models.MessageStatus.status == 'sent',
                    models.MessageStatus.delivered_counted == False,
                    models.MessageStatus.read_counted == False
                ).count(),
                "retrying": full_query.filter(models.MessageStatus.status == 'retrying').count(),
                "remaining": 0,
            }

    return {"items": serialized_items, "counts": counts, "total": total, "failure_reasons": unique_reasons, "failure_reason_counts": failure_reason_counts, "available_tags": available_tags}

@router.get("/{trigger_id}/failures-csv", summary="Exportar Falhas CSV")
def export_failures_csv(
    trigger_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    trigger = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.id == trigger_id,
        models.ScheduledTrigger.client_id == client_id
    ).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo não encontrado.")

    query = db.query(models.MessageStatus).filter(
        models.MessageStatus.trigger_id == trigger_id,
        models.MessageStatus.status == 'failed',
        or_(
            models.MessageStatus.failure_reason == None,
            ~models.MessageStatus.failure_reason.in_(['BLOCKED_VIA_BUTTON', 'Lista de Exclusão (Bloqueado)'])
        )
    ).order_by(models.MessageStatus.timestamp.desc(), models.MessageStatus.id.desc())
    if not query.first():
        raise HTTPException(status_code=404, detail="Nenhuma falha encontrada")

    from .csv_export_utils import stream_trigger_failures_csv
    return StreamingResponse(
        stream_trigger_failures_csv(query),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=falhas_disparo_{trigger_id}.csv"}
    )

@router.get("/{trigger_id}/failures", summary="Listar Falhas JSON")
def list_failures_json(
    trigger_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    page = max(1, page) if isinstance(page, int) else 1
    limit = max(1, min(limit, 100)) if isinstance(limit, int) else 50

    trigger = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.id == trigger_id,
        models.ScheduledTrigger.client_id == client_id
    ).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo não encontrado.")

    query = db.query(models.MessageStatus).filter(
        models.MessageStatus.trigger_id == trigger_id,
        models.MessageStatus.status == 'failed',
        or_(
            models.MessageStatus.failure_reason == None,
            ~models.MessageStatus.failure_reason.in_(['BLOCKED_VIA_BUTTON', 'Lista de Exclusão (Bloqueado)'])
        )
    )
    total = query.count()
    failures = (
        query.order_by(models.MessageStatus.timestamp.desc(), models.MessageStatus.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    items = []
    for f in failures:
        reason = f.failure_reason
        if reason is None or reason == '' or reason is True or str(reason).lower() in ('true', 'false', 'none'):
            reason = "Erro desconhecido (sem detalhe registrado)"
        dt = f.updated_at or f.timestamp
        time_str = dt.isoformat() if dt else None
        items.append({"phone": f.phone_number, "reason": str(reason), "time": time_str})

    total_pages = max(1, math.ceil(total / limit)) if limit else 1
    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }

@router.get("/{aggregator_id}/details", summary="Detalhes do Agregador")
def get_aggregator_details(aggregator_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    aggregator = db.query(models.ScheduledTrigger).get(aggregator_id)
    if not aggregator: raise HTTPException(status_code=404, detail="Agregador não encontrado")
    if not aggregator.is_bulk: return [aggregator]
    return db.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.client_id == aggregator.client_id, models.ScheduledTrigger.template_name == "HIDDEN_CHILD", models.ScheduledTrigger.funnel_id == aggregator.funnel_id).order_by(models.ScheduledTrigger.updated_at.desc(), models.ScheduledTrigger.id.desc()).limit(100).all()

@router.get("/{trigger_id}/children", summary="Listar Funis Filhos")
def list_trigger_children(
    trigger_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    filter_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    page = max(1, page) if isinstance(page, int) else 1
    limit = max(1, min(limit, 100)) if isinstance(limit, int) else 20
    filter_type = filter_type.strip().lower() if isinstance(filter_type, str) and filter_type.strip() else "all"
    status = status.strip().lower() if isinstance(status, str) and status.strip() else "all"

    query = db.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.id == trigger_id)
    if getattr(current_user, "role", None) != 'super_admin':
        query = query.filter(models.ScheduledTrigger.client_id == current_user.client_id)
    trigger = query.first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo não encontrado.")

    base_children = db.query(models.ScheduledTrigger).filter(models.ScheduledTrigger.parent_id == trigger_id)

    # Contadores agregados por tipo no banco
    counts_row = db.query(
        func.count(models.ScheduledTrigger.id),
        func.sum(case((models.ScheduledTrigger.is_followup == True, 1), else_=0)),
        func.sum(case(((models.ScheduledTrigger.is_interaction == True) & (or_(models.ScheduledTrigger.skip_block_check == False, models.ScheduledTrigger.skip_block_check.is_(None))), 1), else_=0)),
        func.sum(case((models.ScheduledTrigger.skip_block_check == True, 1), else_=0)),
    ).filter(models.ScheduledTrigger.parent_id == trigger_id).first()

    counts = {
        "all": int((counts_row[0] if counts_row else 0) or 0),
        "followup": int((counts_row[1] if counts_row else 0) or 0),
        "interaction": int((counts_row[2] if counts_row else 0) or 0),
        "block": int((counts_row[3] if counts_row else 0) or 0),
    }

    filtered = base_children.options(joinedload(models.ScheduledTrigger.funnel))
    if filter_type == "followup":
        filtered = filtered.filter(models.ScheduledTrigger.is_followup == True)
    elif filter_type == "interaction":
        filtered = filtered.filter(
            models.ScheduledTrigger.is_interaction == True,
            or_(models.ScheduledTrigger.skip_block_check == False, models.ScheduledTrigger.skip_block_check.is_(None))
        )
    elif filter_type == "block":
        filtered = filtered.filter(models.ScheduledTrigger.skip_block_check == True)

    if status and status != "all":
        if status == "cancelled":
            filtered = filtered.filter(func.lower(models.ScheduledTrigger.status).in_(["cancelled", "canceled"]))
        else:
            filtered = filtered.filter(func.lower(models.ScheduledTrigger.status) == status)

    total = filtered.count()
    children = (
        filtered.order_by(models.ScheduledTrigger.created_at.desc(), models.ScheduledTrigger.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    if children:
        child_ids = [c.id for c in children]

        # Batch 1: contagens de netos por parent_id
        grandchild_rows = db.query(
            models.ScheduledTrigger.parent_id,
            func.count(models.ScheduledTrigger.id),
            func.sum(case((models.ScheduledTrigger.is_interaction == True, 1), else_=0)),
            func.sum(case((models.ScheduledTrigger.skip_block_check == True, 1), else_=0)),
        ).filter(models.ScheduledTrigger.parent_id.in_(child_ids)).group_by(models.ScheduledTrigger.parent_id).all()
        grandchild_map = {
            pid: (int(cnt or 0), int(icnt or 0), int(bcnt or 0))
            for pid, cnt, icnt, bcnt in grandchild_rows
        }

        # Batch 2: private notes por trigger_id
        notes_rows = db.query(
            models.MessageStatus.trigger_id,
            func.count(models.MessageStatus.id)
        ).filter(
            models.MessageStatus.trigger_id.in_(child_ids),
            models.MessageStatus.private_note_posted == True
        ).group_by(models.MessageStatus.trigger_id).all()
        notes_map = {tid: int(cnt or 0) for tid, cnt in notes_rows}

        # Batch 3: primeiro message_type por trigger_id quando sent_as is None
        need_sent_as_ids = [c.id for c in children if c.sent_as is None]
        first_msg_type_map = {}
        if need_sent_as_ids:
            first_ids_subq = db.query(
                models.MessageStatus.trigger_id,
                func.min(models.MessageStatus.id).label("min_id")
            ).filter(models.MessageStatus.trigger_id.in_(need_sent_as_ids)).group_by(models.MessageStatus.trigger_id).all()
            min_ids = [mid for _, mid in first_ids_subq if mid]
            if min_ids:
                msgs = db.query(models.MessageStatus.trigger_id, models.MessageStatus.message_type).filter(
                    models.MessageStatus.id.in_(min_ids)
                ).all()
                first_msg_type_map = {tid: mtype for tid, mtype in msgs if mtype}

        for child in children:
            if child.sent_as is None and child.id in first_msg_type_map:
                child.sent_as = first_msg_type_map[child.id]
            cnt, icnt, bcnt = grandchild_map.get(child.id, (0, 0, 0))
            child.child_count = cnt
            child.interaction_child_count = icnt
            child.block_child_count = bcnt
            child.total_private_notes = notes_map.get(child.id, 0)

    serialized_items = [schemas.ScheduledTrigger.model_validate(c).model_dump() for c in children]
    total_pages = max(1, math.ceil(total / limit)) if limit else 1
    return {
        "items": serialized_items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "counts": counts,
    }
