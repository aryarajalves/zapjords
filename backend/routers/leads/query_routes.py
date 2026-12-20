import os
import re
import csv
import io
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Header, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, desc

import models
import schemas
from core.deps import get_db, get_validated_client_id
from core.permissions import require_feature, require_user
from core.logger import setup_logger
from .common_filters import (
    extract_ddi_ddd,
    _apply_common_lead_filters,
    _get_related_client_ids,
    _get_blocked_suffixes,
    _get_resting_suffix_map,
    _phone_suffix,
)

logger = setup_logger("LeadsRouter.Query")

router = APIRouter()


@router.get("/leads", response_model=schemas.WebhookLeadListResponse, summary="Listar Leads de Webhooks")
def list_leads(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    search: Optional[str] = None,
    event_type: Optional[str] = None,
    product_name: Optional[str] = None,
    tag: Optional[List[str]] = Query(None),
    tag_mode: Optional[str] = "OR",
    exclude_tag: Optional[List[str]] = Query(None),
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    interaction_preset: Optional[str] = None,
    interaction_from: Optional[str] = None,
    interaction_to: Optional[str] = None,
    imported_by_client_id: Optional[int] = None,
    origin: Optional[str] = None,
    is_locked: Optional[str] = None,  # 'true' | 'false' | None (todos)
    has_bsud: Optional[str] = None,  # 'true' | 'false' | None (todos) — filtra contatos com número BSUD de fallback disponível
    filter_ddi: Optional[str] = None,
    filter_ddd: Optional[str] = None,
    block_status: Optional[str] = None,  # 'blocked' (bloqueio real) | 'resting' (repouso temporário) | None (todos)
    has_appointment: Optional[str] = None,  # 'true' | 'false' | None (todos)
    appointment_status: Optional[str] = None,  # 'pending' | 'occurred' | None (todos)
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_feature("leads"))
):
    """
    Retorna a lista de leads capturados via webhook, com filtros e busca.
    Filtros de data (date_from, date_to) aceitam formato ISO 8601 (YYYY-MM-DD).
    'exclude_tag' remove da lista qualquer contato que possua ao menos uma das
    etiquetas informadas (mesmo que também possua etiquetas de 'tag').
    """


    if not isinstance(skip, int):
        skip = 0
    if not isinstance(limit, int):
        limit = 50
    skip = max(0, skip)
    limit = max(1, min(limit, 100))

    # Verificar se o cliente tem um projeto associado
    active_client = db.query(models.Client).filter(models.Client.id == client_id).first()
    proj_id = active_client.project_id if active_client else None

    if proj_id:
        query = db.query(models.WebhookLead).filter(models.WebhookLead.project_id == proj_id)
    else:
        query = db.query(models.WebhookLead).filter(models.WebhookLead.client_id == client_id)

    query = _apply_common_lead_filters(
        query, search, event_type, product_name, tag, tag_mode,
        is_locked, has_bsud, date_from, date_to, imported_by_client_id, origin,
        exclude_tag=exclude_tag,
        interaction_preset=interaction_preset,
        interaction_from=interaction_from,
        interaction_to=interaction_to
    )

    # Filtro de Agendamentos
    if has_appointment == 'true':
        query = query.filter(models.WebhookLead.event_datetime.isnot(None))
        if appointment_status == 'pending':
            query = query.filter(models.WebhookLead.event_datetime >= datetime.utcnow())
        elif appointment_status == 'occurred':
            query = query.filter(models.WebhookLead.event_datetime < datetime.utcnow())
    elif has_appointment == 'false':
        query = query.filter(models.WebhookLead.event_datetime.is_(None))

    # Filtro por DDI/DDD do telefone
    if filter_ddi:
        clean_ddi = re.sub(r"\D", "", filter_ddi)
        if clean_ddi:
            query = query.filter(models.WebhookLead.phone.like(f"{clean_ddi}%"))

    if filter_ddd:
        clean_ddd = re.sub(r"\D", "", filter_ddd)
        if clean_ddd:
            query = query.filter(or_(
                models.WebhookLead.phone.like(f"55{clean_ddd}%"),
                models.WebhookLead.phone.like(f"{clean_ddd}%")
            ))

    # Bloqueio real (BlockedContact) e repouso temporário (RestingContact)
    related_client_ids = _get_related_client_ids(db, client_id)
    blocked_suffixes = _get_blocked_suffixes(db, related_client_ids)
    resting_suffix_map = _get_resting_suffix_map(db, related_client_ids)

    if block_status == 'blocked':
        if blocked_suffixes:
            query = query.filter(or_(*(models.WebhookLead.phone.like(f"%{s}") for s in blocked_suffixes)))
        else:
            query = query.filter(models.WebhookLead.id == -1)
    elif block_status == 'resting':
        if resting_suffix_map:
            query = query.filter(or_(*(models.WebhookLead.phone.like(f"%{s}") for s in resting_suffix_map.keys())))
        else:
            query = query.filter(models.WebhookLead.id == -1)
    elif block_status in ('unblocked', 'not_blocked'):
        if blocked_suffixes:
            query = query.filter(~or_(*(models.WebhookLead.phone.like(f"%{s}") for s in blocked_suffixes)))

    total = query.count()
    items = query.order_by(desc(models.WebhookLead.updated_at), desc(models.WebhookLead.id)).offset(skip).limit(limit).all()

    # Dynamic Redirection Logic
    try:
        chatwoot_url_config = db.query(models.AppConfig).filter(
            models.AppConfig.client_id == client_id,
            models.AppConfig.key == "CHATWOOT_API_URL"
        ).first()
        raw_url = chatwoot_url_config.value if chatwoot_url_config and chatwoot_url_config.value else None
    except Exception as e:
        logger.error(f"Erro ao buscar CHATWOOT_API_URL do AppConfig: {e}")
        raw_url = None

    if not raw_url:
        raw_url = os.getenv("CHATWOOT_API_URL", "https://app.chatwoot.com")

    # Extrair apenas o host base (remover /api/v1 ou /api se houver)
    base_url = re.sub(r"/api(/v\d+)?/?$", "", raw_url.strip().rstrip("/"))

    for item in items:
        if item.chatwoot_conversation_id and item.chatwoot_account_id:
            item.chatwoot_url = f"{base_url}/app/accounts/{item.chatwoot_account_id}/conversations/{item.chatwoot_conversation_id}"
        else:
            item.chatwoot_url = None
        
        # Enriquecer o nome do cliente criador do lead
        if item.imported_by_client:
            item.imported_by_name = item.imported_by_client.name
        elif item.client:
            item.imported_by_name = item.client.name
        else:
            item.imported_by_name = None

        # Enriquecer com status de bloqueio real e repouso temporário
        suffix = _phone_suffix(item.phone)
        item.is_really_blocked = suffix in blocked_suffixes
        item.resting_expires_at = resting_suffix_map.get(suffix)

        # Enriquecer com status de disparo de lembrete de agendamento se aplicável
        if item.event_datetime:
            latest_status = db.query(models.MessageStatus).filter(
                models.MessageStatus.phone_number == item.phone,
                models.MessageStatus.message_type == 'TEMPLATE'
            ).order_by(desc(models.MessageStatus.id)).first()
            if latest_status:
                item.reminder_dispatch_status = latest_status.status
                item.reminder_dispatch_interaction = latest_status.is_interaction
                item.reminder_dispatch_failure_reason = latest_status.failure_reason
            else:
                item.reminder_dispatch_status = None
                item.reminder_dispatch_interaction = False
                item.reminder_dispatch_failure_reason = None
        else:
            item.reminder_dispatch_status = None
            item.reminder_dispatch_interaction = False
            item.reminder_dispatch_failure_reason = None

    # Enriquecer com a data da última interação registrada no chat
    item_phones = [it.phone for it in items if it.phone]
    if item_phones:
        convos = db.query(models.ChatConversation.phone, models.ChatConversation.last_contact_message_at).filter(
            models.ChatConversation.client_id == client_id,
            models.ChatConversation.phone.in_(item_phones),
            models.ChatConversation.last_contact_message_at.isnot(None)
        ).all()
        convo_map = {c[0]: c[1] for c in convos}
        for item in items:
            item.last_interaction_at = convo_map.get(item.phone)
    else:
        for item in items:
            item.last_interaction_at = None

    return {
        "items": items,
        "total": total
    }


@router.get("/leads/ddi-ddd-filters", summary="Obter DDIs/DDDs presentes nos leads filtrados")
def get_lead_ddi_ddd_filters(
    search: Optional[str] = None,
    event_type: Optional[str] = None,
    product_name: Optional[str] = None,
    tag: Optional[List[str]] = Query(None),
    tag_mode: Optional[str] = "OR",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    interaction_preset: Optional[str] = None,
    interaction_from: Optional[str] = None,
    interaction_to: Optional[str] = None,
    imported_by_client_id: Optional[int] = None,
    origin: Optional[str] = None,
    is_locked: Optional[str] = None,
    has_bsud: Optional[str] = None,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_feature("leads"))
):
    """
    Calcula, a partir dos MESMOS filtros aplicados na listagem de /leads (exceto
    DDI/DDD, que é o que estamos calculando aqui), quais DDIs e DDDs realmente
    existem entre os contatos resultantes — para popular os dropdowns do
    Frontend de forma dinâmica, nunca com uma lista fixa de códigos.
    """
    active_client = db.query(models.Client).filter(models.Client.id == client_id).first()
    proj_id = active_client.project_id if active_client else None

    if proj_id:
        query = db.query(models.WebhookLead.phone).filter(models.WebhookLead.project_id == proj_id)
    else:
        query = db.query(models.WebhookLead.phone).filter(models.WebhookLead.client_id == client_id)

    query = _apply_common_lead_filters(
        query, search, event_type, product_name, tag, tag_mode,
        is_locked, has_bsud, date_from, date_to, imported_by_client_id, origin,
        interaction_preset=interaction_preset,
        interaction_from=interaction_from,
        interaction_to=interaction_to
    )

    related_client_ids = _get_related_client_ids(db, client_id)
    blocked_suffixes = _get_blocked_suffixes(db, related_client_ids)
    resting_suffix_map = _get_resting_suffix_map(db, related_client_ids)

    ddis = set()
    ddds = set()
    has_blocked = False
    has_resting = False
    for (phone,) in query.distinct().yield_per(1000):
        ddi, ddd = extract_ddi_ddd(phone)
        if ddi:
            ddis.add(ddi)
        if ddd:
            ddds.add(ddd)

        suffix = _phone_suffix(phone)
        if suffix in blocked_suffixes:
            has_blocked = True
        if suffix in resting_suffix_map:
            has_resting = True

    sorted_ddis = sorted(ddis, key=lambda d: (d != "55", d))
    sorted_ddds = sorted(ddds, key=lambda d: int(d))

    return {
        "ddis": sorted_ddis,
        "ddds": sorted_ddds,
        "has_blocked": has_blocked,
        "has_resting": has_resting,
    }


@router.get("/leads/filters", summary="Obter valores únicos para filtros")
def get_lead_filters(
    only_leads: bool = False,
    only_with_email: bool = False,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_user)
):
    """
    Retorna os tipos de eventos e nomes de produtos únicos para preencher os filtros do Frontend.
    """
    # Verificar se o cliente tem um projeto associado
    active_client = db.query(models.Client).filter(models.Client.id == client_id).first()
    proj_id = active_client.project_id if active_client else None

    if proj_id:
        filter_clause = models.WebhookLead.project_id == proj_id
    else:
        filter_clause = models.WebhookLead.client_id == client_id

    event_types = db.query(models.WebhookLead.last_event_type)\
        .filter(filter_clause)\
        .distinct().all()
    
    product_names = db.query(models.WebhookLead.product_name)\
        .filter(filter_clause)\
        .distinct().all()
    
    # Get all tags, split them and return unique sorted list + contagem por etiqueta
    tag_query = db.query(models.WebhookLead.tags).filter(filter_clause, models.WebhookLead.tags != None)
    if only_with_email:
        tag_query = tag_query.filter(
            models.WebhookLead.email.isnot(None),
            models.WebhookLead.email != "",
            models.WebhookLead.email.like("%@%"),
        )
    all_tags_rows = tag_query.all()

    unique_tags_map = {}
    tag_counts_lower = {}
    for row in all_tags_rows:
        if row[0]:
            # Evita contar o mesmo contato duas vezes para a mesma etiqueta (case-insensitive)
            seen_in_lead = set()
            parts = [t.strip() for t in row[0].split(',') if t.strip()]
            for p in parts:
                key = p.lower()
                if key not in unique_tags_map:
                    unique_tags_map[key] = p
                if key not in seen_in_lead:
                    seen_in_lead.add(key)
                    tag_counts_lower[key] = tag_counts_lower.get(key, 0) + 1

    # Buscar também etiquetas internas mapeadas nas configurações de integração do cliente (a menos que only_leads seja True)
    if not only_leads:
        try:
            from services.unified_labels.helpers import merge_mapping_labels
            mapping_tags_raw = db.query(models.WebhookEventMapping.chatwoot_label, models.WebhookEventMapping.internal_tags)\
                .join(models.WebhookIntegration, models.WebhookEventMapping.integration_id == models.WebhookIntegration.id)\
                .filter(models.WebhookIntegration.client_id == client_id)\
                .all()
            for row in mapping_tags_raw:
                for p in merge_mapping_labels(row[0], row[1]):
                    key = p.lower()
                    if key not in unique_tags_map:
                        unique_tags_map[key] = p
        except Exception as e:
            logger.error(f"Erro ao buscar tags mapeadas em get_lead_filters: {e}")

        # Cadastro único de etiquetas: as etiquetas criadas em Configurações > Etiquetas
        # valem para contato e conversa, então também aparecem aqui
        try:
            registry_names = db.query(models.ChatLabel.name)\
                .filter(models.ChatLabel.client_id == client_id).all()
            for (name,) in registry_names:
                clean = (name or "").strip()
                if clean and clean.lower() not in unique_tags_map:
                    unique_tags_map[clean.lower()] = clean
        except Exception as e:
            logger.error(f"Erro ao buscar cadastro de etiquetas em get_lead_filters (cliente {client_id}): {e}")

    # Buscar a lista de clientes únicos que importaram ou criaram esses leads para preencher o filtro do frontend
    imported_by_clients = []
    try:
        # Clientes baseados no imported_by_client_id
        imported_by_ids = db.query(models.WebhookLead.imported_by_client_id)\
            .filter(filter_clause, models.WebhookLead.imported_by_client_id.isnot(None))\
            .distinct().all()
        ids = [c[0] for c in imported_by_ids if c[0]]
        
        # Também buscar o client_id principal dos leads caso imported_by_client_id seja nulo
        main_client_ids = db.query(models.WebhookLead.client_id)\
            .filter(filter_clause, models.WebhookLead.imported_by_client_id.is_(None))\
            .distinct().all()
        for mc in main_client_ids:
            if mc[0] and mc[0] not in ids:
                ids.append(mc[0])

        if ids:
            clients = db.query(models.Client.id, models.Client.name)\
                .filter(models.Client.id.in_(ids)).all()
            imported_by_clients = [{"id": c.id, "name": c.name} for c in clients]
    except Exception as e:
        logger.error(f"Erro ao buscar clientes criadores de leads: {e}")

    sorted_tags = sorted(list(unique_tags_map.values()), key=lambda x: x.lower())
    tag_counts = {tag: tag_counts_lower.get(tag.lower(), 0) for tag in sorted_tags}

    return {
        "event_types": [e[0] for e in event_types if e[0]],
        "product_names": [p[0] for p in product_names if p[0]],
        "tags": sorted_tags,
        "tag_counts": tag_counts,
        "imported_by_clients": imported_by_clients
    }


@router.get("/leads/custom-variables", summary="Obter chaves de variáveis customizadas dos contatos")
def get_lead_custom_variables(
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_user)
):
    """
    Retorna a lista de chaves únicas de variáveis customizadas armazenadas na coluna
    'variables' de 'webhook_leads' para o client_id do usuário.
    """
    logger.info(f"🔍 Buscando chaves de variáveis customizadas para o cliente {client_id}")
    
    try:
        from sqlalchemy import text
        dialect = db.bind.dialect.name if getattr(db, "bind", None) is not None else ""
        if dialect == "postgresql":
            rows = db.execute(
                text("""
                    SELECT DISTINCT jsonb_object_keys(variables::jsonb)
                    FROM webhook_leads
                    WHERE client_id = :cid
                      AND variables IS NOT NULL
                      AND jsonb_typeof(variables::jsonb) = 'object'
                """),
                {"cid": client_id}
            ).fetchall()
            unique_keys = {r[0] for r in rows if r and r[0]}
        else:
            leads = db.query(models.WebhookLead.variables).filter(
                models.WebhookLead.client_id == client_id,
                models.WebhookLead.variables.isnot(None)
            ).yield_per(1000)

            unique_keys = set()
            for row in leads:
                vars_dict = row[0]
                if isinstance(vars_dict, dict):
                    for k in vars_dict.keys():
                        unique_keys.add(k)

        result = sorted(list(unique_keys))
        logger.info(f"✅ Encontradas {len(result)} chaves de variáveis customizadas para o cliente {client_id}: {result}")
        return result
    except Exception as e:
        logger.error(f"❌ Erro ao buscar chaves de variáveis customizadas: {e}")
        raise HTTPException(status_code=500, detail="Erro interno ao buscar variáveis customizadas.")


@router.get("/leads/export", summary="Exportar Leads para CSV")
def export_leads_csv(
    search: Optional[str] = None,
    event_type: Optional[str] = None,
    product_name: Optional[str] = None,
    tag: Optional[List[str]] = Query(None),
    exclude_tag: Optional[List[str]] = Query(None),
    tag_mode: Optional[str] = "OR",
    ids: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    interaction_preset: Optional[str] = None,
    interaction_from: Optional[str] = None,
    interaction_to: Optional[str] = None,
    imported_by_client_id: Optional[int] = None,
    origin: Optional[str] = None,
    is_locked: Optional[str] = None,
    has_bsud: Optional[str] = None,
    filter_ddi: Optional[str] = None,
    filter_ddd: Optional[str] = None,
    block_status: Optional[str] = None,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_user)
):
    """
    Gera um arquivo CSV com todos os leads filtrados ou com os leads selecionados.
    Se 'ids' for informado, exporta apenas esses IDs. Caso contrário, exporta todos
    os contatos que batem com os filtros ativos.
    """
    active_client = db.query(models.Client).filter(models.Client.id == client_id).first()

    proj_id = active_client.project_id if active_client else None

    if proj_id:
        query = db.query(models.WebhookLead).filter(models.WebhookLead.project_id == proj_id)
    else:
        query = db.query(models.WebhookLead).filter(models.WebhookLead.client_id == client_id)

    # Se IDs específicos forem passados, ignora os demais filtros
    if ids:
        id_list = [int(i) for i in ids.split(",") if i.strip().isdigit()]
        if id_list:
            query = query.filter(models.WebhookLead.id.in_(id_list))
    else:
        query = _apply_common_lead_filters(
            query, search, event_type, product_name, tag, tag_mode,
            is_locked, has_bsud, date_from, date_to, imported_by_client_id, origin,
            exclude_tag=exclude_tag,
            interaction_preset=interaction_preset,
            interaction_from=interaction_from,
            interaction_to=interaction_to
        )

        blocked_suffixes = set()
        resting_suffix_map = {}
        if block_status:
            related_client_ids = _get_related_client_ids(db, client_id)
            blocked_suffixes = _get_blocked_suffixes(db, related_client_ids)
            resting_suffix_map = _get_resting_suffix_map(db, related_client_ids)

    ordered_query = query.order_by(desc(models.WebhookLead.updated_at), desc(models.WebhookLead.id))

    def csv_stream():
        output = io.StringIO()
        output.write('\ufeff')
        writer = csv.writer(output, delimiter=';')
        writer.writerow([
            'Nome', 'Telefone', 'Email', 'Etiquetas', 'Ultimo Evento', 'Data Evento',
            'Produto', 'Plataforma', 'Metodo Pagamento', 'Preço', 'Total Eventos'
        ])
        yield output.getvalue()
        output.seek(0)
        output.truncate(0)

        rows_in_chunk = 0
        for lead in ordered_query.yield_per(500):
            if filter_ddi or filter_ddd:
                ddi, ddd = extract_ddi_ddd(lead.phone)
                if filter_ddi and ddi != filter_ddi:
                    continue
                if filter_ddd and ddd != filter_ddd:
                    continue

            if block_status:
                suffix = _phone_suffix(lead.phone)
                is_blocked = suffix in blocked_suffixes
                is_resting = suffix in resting_suffix_map
                if block_status == 'normal' and (is_blocked or is_resting):
                    continue
                if block_status in ('unblocked', 'not_blocked') and is_blocked:
                    continue
                if block_status == 'blocked' and not is_blocked:
                    continue
                if block_status == 'resting' and not is_resting:
                    continue

            status_formatted = lead.last_event_type.replace('_', ' ').title() if lead.last_event_type else '-'
            writer.writerow([
                lead.name or '-',
                lead.phone or '-',
                lead.email or '-',
                lead.tags or '-',
                status_formatted,
                lead.last_event_at.strftime("%d/%m/%Y %H:%M:%S") if lead.last_event_at else '-',
                lead.product_name or '-',
                lead.platform or '-',
                lead.payment_method or '-',
                lead.price or '-',
                lead.total_events or 1
            ])
            rows_in_chunk += 1
            if rows_in_chunk >= 200:
                yield output.getvalue()
                output.seek(0)
                output.truncate(0)
                rows_in_chunk = 0

        rem = output.getvalue()
        if rem:
            yield rem

    filename = f"leads_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        csv_stream(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
