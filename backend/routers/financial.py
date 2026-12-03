from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from typing import Optional
from datetime import datetime, timezone, timedelta
import pytz
from collections import defaultdict
import models
from core.deps import get_current_user, get_db, get_validated_client_id
from services.webhooks_utils import normalize_phone_suf, normalize_product_key
from services.financial_meta_service import get_meta_costs_summary

router = APIRouter()


@router.get("/financial/meta-costs", summary="Custos Detalhados da Meta API (Regras Out/2026)")
def get_meta_costs_endpoint(
    month: Optional[str] = None, # Formato "YYYY-MM"
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retorna o consumo e estimativa de fatura da Meta API sob a nova política (01/10/2026):
    - Franquia mensal de 1.000 mensagens de serviço gratuitas
    - Tarifas por mensagem/template (Marketing, Utilidade, Serviço)
    - Projeção de custo no fechamento do mês
    """
    return get_meta_costs_summary(db=db, client_id=client_id, target_month=month)


@router.get("/financial/summary", summary="Resumo Financeiro de Disparos")
def get_financial_summary(
    period: str = "monthly",  # daily, weekly, monthly, yearly
    source: str = "all",      # all, bulk, webhook, other
    month: Optional[str] = None, # Formato "YYYY-MM" para filtrar por um mês específico
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retorna resumo financeiro de disparos agrupados por período.
    Mostra quantos templates foram pagos vs gratuitos, custo total e economia estimada.
    source: 'all' | 'bulk' (disparo em massa) | 'webhook' (integração webhook) | 'other' (funil/manual)
    month: Filtro opcional por mês específico ('YYYY-MM')
    """


    from sqlalchemy import or_

    query = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.client_id == client_id,
        models.ScheduledTrigger.status.in_(["completed", "processing"]),
        # Exclui registros técnicos internos
        or_(
            models.ScheduledTrigger.template_name != "HIDDEN_CHILD",
            models.ScheduledTrigger.template_name == None
        ),
        or_(
            models.ScheduledTrigger.product_name != "HIDDEN_CHILD",
            models.ScheduledTrigger.product_name == None
        ),
    )

    # Filter by source/origin
    if source == "bulk":
        query = query.filter(models.ScheduledTrigger.is_bulk == True)
    elif source == "webhook":
        query = query.filter(models.ScheduledTrigger.integration_id != None)
    elif source == "other":
        query = query.filter(
            models.ScheduledTrigger.is_bulk != True,
            models.ScheduledTrigger.integration_id == None
        )

    # Filter by specific month (YYYY-MM)
    if month and month.strip():
        try:
            from calendar import monthrange
            parts = month.strip().split("-")
            m_year = int(parts[0])
            m_month = int(parts[1])
            _, last_day = monthrange(m_year, m_month)
            tz_br = pytz.timezone('America/Sao_Paulo')
            start_dt_br = tz_br.localize(datetime(m_year, m_month, 1, 0, 0, 0))
            end_dt_br = tz_br.localize(datetime(m_year, m_month, last_day, 23, 59, 59, 999999))
            start_dt_utc = start_dt_br.astimezone(timezone.utc)
            end_dt_utc = end_dt_br.astimezone(timezone.utc)
            query = query.filter(
                models.ScheduledTrigger.created_at >= start_dt_utc,
                models.ScheduledTrigger.created_at <= end_dt_utc
            )
        except Exception:
            pass

    # Build per-day buckets
    from collections import defaultdict
    from sqlalchemy import func, case, literal, text

    buckets = defaultdict(lambda: {
        "total_triggers": 0,
        "total_sent": 0,
        "paid_triggers": 0,
        "paid_sent": 0,
        "free_triggers": 0,
        "free_sent": 0,
        "total_cost": 0.0,
        "estimated_savings": 0.0,
    })

    # Average Meta marketing template price in BRL (used to estimate savings)
    AVG_TEMPLATE_PRICE_BRL = 0.35
    dialect = db.bind.dialect.name if getattr(db, "bind", None) is not None else ""

    if dialect == "postgresql":
        day_expr = func.to_char(
            func.timezone('America/Sao_Paulo', models.ScheduledTrigger.created_at),
            'YYYY-MM-DD'
        )
        total_deliv_expr = func.coalesce(models.ScheduledTrigger.total_delivered, 0)
        raw_paid_expr = func.coalesce(models.ScheduledTrigger.total_paid_templates, 0)
        raw_cost_expr = func.coalesce(models.ScheduledTrigger.total_cost, 0.0)
        unit_cost_expr = func.coalesce(models.ScheduledTrigger.cost_per_unit, AVG_TEMPLATE_PRICE_BRL)
        is_session_expr = or_(
            models.ScheduledTrigger.sent_as == "FREE_MESSAGE",
            models.ScheduledTrigger.is_free_message == True,
        )
        paid_sent_expr = case(
            (is_session_expr, 0),
            (
                (models.ScheduledTrigger.template_name.isnot(None))
                & (raw_paid_expr == 0)
                & (total_deliv_expr > 0)
                & (raw_cost_expr != 0),
                total_deliv_expr,
            ),
            else_=raw_paid_expr,
        )
        free_sent_expr = func.greatest(0, total_deliv_expr - paid_sent_expr)
        calc_cost_expr = case(
            (paid_sent_expr <= 0, 0.0),
            (raw_cost_expr == 0, unit_cost_expr * paid_sent_expr),
            else_=raw_cost_expr,
        )

        # Reaplica os filtros da query base sobre ScheduledTrigger sem carregar linhas inteiras
        agg_rows = (
            query.filter(models.ScheduledTrigger.created_at.isnot(None))
            .with_entities(
                day_expr.label("day_key"),
                func.count(models.ScheduledTrigger.id).label("total_triggers"),
                func.sum(total_deliv_expr).label("total_sent"),
                func.sum(case((paid_sent_expr > 0, 1), else_=0)).label("paid_triggers"),
                func.sum(paid_sent_expr).label("paid_sent"),
                func.sum(case((free_sent_expr > 0, 1), else_=0)).label("free_triggers"),
                func.sum(free_sent_expr).label("free_sent"),
                func.sum(calc_cost_expr).label("total_cost"),
                func.sum(case((free_sent_expr > 0, unit_cost_expr * free_sent_expr), else_=0.0)).label("estimated_savings"),
            )
            .group_by(day_expr)
            .all()
        )
        for row in agg_rows:
            if not row.day_key:
                continue
            b = buckets[row.day_key]
            b["total_triggers"] = int(row.total_triggers or 0)
            b["total_sent"] = int(row.total_sent or 0)
            b["paid_triggers"] = int(row.paid_triggers or 0)
            b["paid_sent"] = int(row.paid_sent or 0)
            b["free_triggers"] = int(row.free_triggers or 0)
            b["free_sent"] = int(row.free_sent or 0)
            b["total_cost"] = float(row.total_cost or 0.0)
            b["estimated_savings"] = float(row.estimated_savings or 0.0)
    else:
        tz_br = pytz.timezone('America/Sao_Paulo')
        rows_iter = query.with_entities(
            models.ScheduledTrigger.created_at,
            models.ScheduledTrigger.total_delivered,
            models.ScheduledTrigger.total_paid_templates,
            models.ScheduledTrigger.sent_as,
            models.ScheduledTrigger.is_free_message,
            models.ScheduledTrigger.template_name,
            models.ScheduledTrigger.total_cost,
            models.ScheduledTrigger.cost_per_unit,
        ).yield_per(500)

        for (created_at, total_delivered_v, paid_sent_v, sent_as, is_free_message, template_name, total_cost_v, cost_per_unit_v) in rows_iter:
            if not created_at:
                continue

            dt_utc = created_at
            if dt_utc.tzinfo is None:
                dt_utc = dt_utc.replace(tzinfo=timezone.utc)

            dt_br = dt_utc.astimezone(tz_br)
            day_key = dt_br.strftime("%Y-%m-%d")
            b = buckets[day_key]

            total_delivered = total_delivered_v or 0
            paid_sent = paid_sent_v or 0
            is_session_message = (sent_as == "FREE_MESSAGE") or (is_free_message == True)

            if is_session_message:
                paid_sent = 0
                free_sent = total_delivered
            else:
                if template_name and paid_sent == 0 and total_delivered > 0:
                    if (total_cost_v or 0) == 0 and total_delivered > 0:
                        paid_sent = 0
                    else:
                        paid_sent = total_delivered
                free_sent = max(0, total_delivered - paid_sent)

            b["total_triggers"] += 1
            b["total_sent"] += total_delivered

            if paid_sent > 0:
                b["paid_triggers"] += 1
                b["paid_sent"] += paid_sent
                cost = float(total_cost_v or 0)
                if cost == 0:
                    cost = float(cost_per_unit_v or AVG_TEMPLATE_PRICE_BRL) * paid_sent
                b["total_cost"] += cost

            if free_sent > 0:
                b["free_triggers"] += 1
                b["free_sent"] += free_sent
                cost_per = float(cost_per_unit_v or AVG_TEMPLATE_PRICE_BRL)
                b["estimated_savings"] += cost_per * free_sent

    # Aggregate into requested period
    def group_key(day_str: str, period: str) -> str:
        d = datetime.strptime(day_str, "%Y-%m-%d")
        if period == "daily":
            return day_str
        elif period == "weekly":
            # ISO week: YYYY-Www
            return d.strftime("%Y-W%W")
        elif period == "monthly":
            return d.strftime("%Y-%m")
        elif period == "yearly":
            return d.strftime("%Y")
        return day_str

    grouped = defaultdict(lambda: {
        "total_triggers": 0,
        "total_sent": 0,
        "paid_triggers": 0,
        "paid_sent": 0,
        "free_triggers": 0,
        "free_sent": 0,
        "total_cost": 0.0,
        "estimated_savings": 0.0,
    })

    for day_str, data in buckets.items():
        key = group_key(day_str, period)
        g = grouped[key]
        g["total_triggers"] += data["total_triggers"]
        g["total_sent"] += data["total_sent"]
        g["paid_triggers"] += data["paid_triggers"]
        g["paid_sent"] += data["paid_sent"]
        g["free_triggers"] += data["free_triggers"]
        g["free_sent"] += data["free_sent"]
        g["total_cost"] += data["total_cost"]
        g["estimated_savings"] += data["estimated_savings"]

    # Sort by period key descending
    sorted_items = sorted(grouped.items(), key=lambda x: x[0], reverse=True)

    rows = []
    for key, data in sorted_items:
        rows.append({
            "period": key,
            **{k: round(v, 2) if isinstance(v, float) else v for k, v in data.items()}
        })

    # Build totals
    totals = {
        "total_triggers": sum(r["total_triggers"] for r in rows),
        "total_sent": sum(r["total_sent"] for r in rows),
        "paid_triggers": sum(r["paid_triggers"] for r in rows),
        "paid_sent": sum(r["paid_sent"] for r in rows),
        "free_triggers": sum(r["free_triggers"] for r in rows),
        "free_sent": sum(r["free_sent"] for r in rows),
        "total_cost": round(sum(r["total_cost"] for r in rows), 2),
        "estimated_savings": round(sum(r["estimated_savings"] for r in rows), 2),
    }

    return {
        "period_type": period,
        "rows": rows,
        "totals": totals,
    }


@router.get("/financial/sales", summary="Métricas de Vendas dos Webhooks")
def get_financial_sales(
    period: str = "monthly",  # daily, weekly, monthly, yearly
    status: str = "all",      # all, approved, pending, refunded, canceled
    platform: str = "all",    # all, hotmart, kiwify, eduzz, etc.
    product: str = "all",     # all, ou nomes separados por vírgula
    label: Optional[str] = None,       # all, ou marcadores/etiquetas da aba de contatos
    start_date: Optional[str] = None, # YYYY-MM-DD
    end_date: Optional[str] = None,   # YYYY-MM-DD
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retorna estatísticas de faturamento de vendas recebidas via webhooks.
    """


    # Busca históricos de webhook relacionados à integrações desse cliente
    query = db.query(models.WebhookHistory).join(
        models.WebhookIntegration,
        models.WebhookHistory.integration_id == models.WebhookIntegration.id
    ).filter(
        models.WebhookIntegration.client_id == client_id
    )

    # Brasilia Timezone
    tz_br = pytz.timezone('America/Sao_Paulo')

    # Calculate default start/end dates based on period if not explicitly provided
    if not (start_date and start_date.strip()) and not (end_date and end_date.strip()):
        now_br = datetime.now(tz_br)
        if period == "daily":
            # Last 30 days
            start_dt = now_br - timedelta(days=30)
            start_date = start_dt.strftime("%Y-%m-%d")
        elif period == "weekly":
            # Last 12 weeks (84 days)
            start_dt = now_br - timedelta(days=84)
            start_date = start_dt.strftime("%Y-%m-%d")
        elif period == "monthly":
            # Last 12 months (365 days)
            start_dt = now_br - timedelta(days=365)
            start_date = start_dt.strftime("%Y-%m-%d")
        elif period == "yearly":
            # Last 5 years
            start_dt = now_br - timedelta(days=5*365)
            start_date = start_dt.strftime("%Y-%m-%d")

    # Apply date filters if provided
    # The database holds UTC timestamps, so we should convert start_date/end_date (which are local to BR)
    # into UTC bounds.
    if start_date and start_date.strip():
        try:
            # start of day in BR
            dt_start_br = datetime.strptime(start_date, "%Y-%m-%d")
            dt_start_br = tz_br.localize(dt_start_br.replace(hour=0, minute=0, second=0, microsecond=0))
            dt_start_utc = dt_start_br.astimezone(pytz.utc)
            query = query.filter(models.WebhookHistory.created_at >= dt_start_utc)
        except ValueError:
            pass

    if end_date and end_date.strip():
        try:
            # end of day in BR
            dt_end_br = datetime.strptime(end_date, "%Y-%m-%d")
            dt_end_br = tz_br.localize(dt_end_br.replace(hour=23, minute=59, second=59, microsecond=999999))
            dt_end_utc = dt_end_br.astimezone(pytz.utc)
            query = query.filter(models.WebhookHistory.created_at <= dt_end_utc)
        except ValueError:
            pass

    histories = query.order_by(models.WebhookHistory.created_at.asc(), models.WebhookHistory.id.asc()).yield_per(1000)

    # Rastreamento de compras ativas por contato e produto para evitar reembolsos duplicados
    # Chave: (lead_key, product_key) -> int (saldo de compras aprovadas disponíveis para reembolso)
    active_purchases_balance = defaultdict(int)

    totals = {
        "total_revenue": 0.0,
        "total_sales": 0,
        "total_refunds": 0,
        "total_pending": 0,
    }

    # Grouped by period buckets
    buckets = defaultdict(lambda: {
        "revenue": 0.0,
        "sales_count": 0,
    })

    # Grouped by day and product for stacked chart
    product_buckets = defaultdict(lambda: defaultdict(lambda: {
        "revenue": 0.0,
        "sales_count": 0,
    }))

    # Ranking of products
    product_stats = defaultdict(lambda: {
        "sales_count": 0,
        "total_revenue": 0.0
    })

    # Todos os produtos distintos (para popular dropdown no frontend)
    all_product_names: set = set()

    # Buscar todas as etiquetas/marcadores do cliente para o dropdown
    available_labels_details = db.query(models.ChatLabel).filter(models.ChatLabel.client_id == client_id).all()
    all_labels_list = sorted([l.name for l in available_labels_details]) if available_labels_details else []

    # Se houver filtro por etiqueta de contato, extrai os telefones que possuem essa(s) etiqueta(s) em ChatConversation
    matching_phones_for_label = None
    if label and label.strip() and label.strip() != 'all':
        req_labels = [lb.strip().lower() for lb in label.split(',') if lb.strip() and lb.strip() != 'all']
        if req_labels:
            from sqlalchemy import text
            dialect = db.bind.dialect.name if getattr(db, "bind", None) is not None else ""
            matching_phones_set = set()
            if dialect == "postgresql":
                rows = db.execute(
                    text("""
                        SELECT DISTINCT c.phone
                        FROM chat_conversations c,
                             LATERAL jsonb_array_elements_text(c.labels::jsonb) AS elem
                        WHERE c.client_id = :cid
                          AND c.labels IS NOT NULL
                          AND jsonb_typeof(c.labels::jsonb) = 'array'
                          AND LOWER(TRIM(elem)) = ANY(:req_labels)
                    """),
                    {"cid": client_id, "req_labels": req_labels}
                ).fetchall()
                for (c_phone,) in rows:
                    digits = "".join(filter(str.isdigit, str(c_phone or "")))
                    if len(digits) >= 8:
                        matching_phones_set.add(digits[-8:])
            else:
                convos = db.query(models.ChatConversation.phone, models.ChatConversation.labels).filter(
                    models.ChatConversation.client_id == client_id,
                    models.ChatConversation.labels.isnot(None)
                ).yield_per(500)
                for c_phone, c_labels_raw in convos:
                    c_labels = [str(l).strip().lower() for l in (c_labels_raw or [])]
                    if any(rl in c_labels for rl in req_labels):
                        digits = "".join(filter(str.isdigit, str(c_phone or "")))
                        if len(digits) >= 8:
                            matching_phones_set.add(digits[-8:])
            matching_phones_for_label = matching_phones_set

    # Filtro por produto (suporta múltiplos nomes separados por vírgula)
    product_list = [p.strip() for p in product.split(',') if p.strip() and p.strip() != 'all']

    # Detailed transactions list
    transactions = []

    for h in histories:
        if not h.created_at:
            continue
            
        data = h.processed_data or {}
        price_str = data.get("price") or "0"
        try:
            price_val = float(price_str)
        except ValueError:
            price_val = 0.0

        p_name = data.get("product_name") or "Produto Desconhecido"
        tx_platform = (data.get("platform") or "outros").lower().strip()
        payment_method = data.get("payment_method") or "—"
        raw_status = data.get("raw_status") or h.status
        buyer_name = data.get("name") or "—"
        buyer_phone = data.get("phone") or ""
        buyer_email = data.get("email") or ""
        
        # Filtro de etiqueta de contato (compara os 8 últimos dígitos do comprador com a conversa etiquetada)
        if matching_phones_for_label is not None:
            phone_digits = "".join(filter(str.isdigit, str(buyer_phone)))
            phone_suf = phone_digits[-8:] if len(phone_digits) >= 8 else phone_digits
            if not phone_suf or phone_suf not in matching_phones_for_label:
                continue
        
        evt = h.event_type or ""

        # Determine transaction category for status filter
        tx_status_category = "other"
        if evt in ["compra_aprovada", "compra_aprovada_ob", "compra_aprovada_com_ob", "compra_aprovada_upsell"]:
            tx_status_category = "approved"
        elif evt in ["pix_gerado", "boleto_impresso"]:
            tx_status_category = "pending"
        elif evt in ["reembolso", "chargeback"]:
            tx_status_category = "refunded"
        elif evt in ["cartao_recusado", "pix_expirado"]:
            tx_status_category = "canceled"

        # Coleta todos os nomes de produto distintos (antes de qualquer filtro de produto)
        # para retornar a lista completa ao frontend
        if p_name and p_name != "Produto Desconhecido":
            all_product_names.add(p_name)

        # Apply platform filter (suporta múltiplas plataformas separadas por vírgula)
        platform_list = [p.strip().lower() for p in platform.split(',') if p.strip() and p.strip() != 'all']
        if platform_list and tx_platform not in platform_list:
            continue

        # Apply product filter (filtra por nome exato do produto)
        if product_list and p_name not in product_list:
            continue

        # Trava de Reembolso Duplicado:
        # Vincula compras e reembolsos pelo contato (telefone ou e-mail) + produto.
        # Se for reembolso mas o contato não tiver saldo de compra aprovada disponível, ignora.
        lead_key = (
            normalize_phone_suf(buyer_phone)
            or (str(buyer_email).strip().lower() if buyer_email else None)
            or (str(buyer_name).strip().lower() if buyer_name and buyer_name != "—" else None)
        )
        prod_key = normalize_product_key(p_name)
        buyer_prod_token = (lead_key, prod_key) if lead_key else None

        APPROVED_EVENTS = {"compra_aprovada", "compra_aprovada_ob", "compra_aprovada_com_ob", "compra_aprovada_upsell"}
        REFUND_EVENTS = {"reembolso", "chargeback"}
        if evt in APPROVED_EVENTS:
            if buyer_prod_token:
                active_purchases_balance[buyer_prod_token] += 1
        elif evt in REFUND_EVENTS:
            if buyer_prod_token:
                if active_purchases_balance[buyer_prod_token] <= 0:
                    # Reembolso ou Chargeback repetido/duplicado sem nova compra aprovada correspondente
                    continue
                active_purchases_balance[buyer_prod_token] -= 1

        # Classify totals
        # Adjust UTC to Brasilia Timezone for period grouping
        dt_utc = h.created_at
        if dt_utc.tzinfo is None:
            dt_utc = dt_utc.replace(tzinfo=timezone.utc)
        dt_br = dt_utc.astimezone(tz_br)

        if evt in APPROVED_EVENTS:
            totals["total_revenue"] += price_val
            totals["total_sales"] += 1
            product_stats[p_name]["sales_count"] += 1
            product_stats[p_name]["total_revenue"] += price_val
            
            day_key = dt_br.strftime("%Y-%m-%d")
            buckets[day_key]["revenue"] += price_val
            buckets[day_key]["sales_count"] += 1
            product_buckets[day_key][p_name]["revenue"] += price_val
            product_buckets[day_key][p_name]["sales_count"] += 1
        elif evt in REFUND_EVENTS:
            totals["total_refunds"] += 1
            totals["total_revenue"] -= price_val
            totals["total_sales"] = max(0, totals["total_sales"] - 1)
            product_stats[p_name]["total_revenue"] -= price_val
            
            day_key = dt_br.strftime("%Y-%m-%d")
            buckets[day_key]["revenue"] -= price_val
            buckets[day_key]["sales_count"] -= 1
            product_buckets[day_key][p_name]["revenue"] -= price_val
            product_buckets[day_key][p_name]["sales_count"] -= 1
        elif evt in ["pix_gerado", "boleto_impresso"]:
            totals["total_pending"] += 1

        # Apply status filter para a lista de transações
        status_list = [s.strip() for s in status.split(',') if s.strip() and s.strip() != 'all']
        if status_list:
            if tx_status_category not in status_list:
                continue
        else:
            # Sem filtro específico: histórico de transações exibe compra_aprovada, reembolso e chargeback
            if evt not in ['compra_aprovada', 'compra_aprovada_ob', 'compra_aprovada_com_ob', 'compra_aprovada_upsell', 'reembolso', 'chargeback']:
                continue

        EVENT_TYPE_LABELS = {
            "compra_aprovada": "Compra Aprovada",
            "compra_aprovada_ob": "Compra Aprovada (OB)",
            "compra_aprovada_com_ob": "Compra Aprovada + OB",
            "compra_aprovada_upsell": "Compra Aprovada (Upsell)",
            "compra_concluida": "Compra Concluída",
            "compra_cancelada": "Compra Cancelada",
            "cartao_recusado": "Cartão Recusado",
            "reembolso": "Reembolso",
            "chargeback": "Chargeback",
            "carrinho_abandonado": "Carrinho Abandonado",
            "pix_gerado": "Pix Gerado",
            "pix_expirado": "Pix Expirado",
            "boleto_impresso": "Boleto Gerado",
            "boleto_expirado": "Boleto Expirado",
            "assinatura_cancelada": "Assinatura Cancelada",
            "assinatura_atrasada": "Assinatura Atrasada",
            "assinatura_vencida": "Assinatura Vencida",
            "assinatura_renovada": "Assinatura Renovada",
            "form_submission": "Formulário",
            "formulario": "Formulário",
            "evento_aluno": "Evento de Aluno",
            "outros": "Outro",
        }
        status_label = EVENT_TYPE_LABELS.get(evt, raw_status or evt)

        transactions.append({
            "id": h.id,
            "created_at": dt_br.isoformat(),
            "buyer_name": buyer_name,
            "product_name": p_name,
            "price": price_val,
            "platform": tx_platform.upper(),
            "payment_method": payment_method,
            "status": status_label,
            "event_type": evt,
            "category": tx_status_category
        })

    def group_key(day_str: str, period: str) -> str:
        d = datetime.strptime(day_str, "%Y-%m-%d")
        if period == "daily":
            return day_str
        elif period == "weekly":
            return d.strftime("%Y-W%W")
        elif period == "monthly":
            return d.strftime("%Y-%m")
        elif period == "yearly":
            return d.strftime("%Y")
        return day_str

    grouped = defaultdict(lambda: {
        "revenue": 0.0,
        "sales_count": 0,
    })

    for day_str, data in buckets.items():
        key = group_key(day_str, period)
        grouped[key]["revenue"] += data["revenue"]
        grouped[key]["sales_count"] += data["sales_count"]

    sorted_rows = []
    for key in sorted(grouped.keys(), reverse=True):
        sorted_rows.append({
            "period": key,
            "revenue": round(grouped[key]["revenue"], 2),
            "sales_count": grouped[key]["sales_count"]
        })

    sorted_products = []
    for p_name, stats in sorted(product_stats.items(), key=lambda x: x[1]["total_revenue"], reverse=True):
        sorted_products.append({
            "product_name": p_name,
            "sales_count": stats["sales_count"],
            "total_revenue": round(stats["total_revenue"], 2)
        })

    # Série temporal por produto (Top 6 produtos + Outros) em ordem cronológica crescente
    top_6_names = [p["product_name"] for p in sorted_products[:6]]
    top_6_set = set(top_6_names)
    grouped_products = defaultdict(lambda: defaultdict(lambda: {"revenue": 0.0, "sales_count": 0}))
    has_other_products = False

    for day_str, prods in product_buckets.items():
        pkey = group_key(day_str, period)
        for pname, pdata in prods.items():
            bucket_name = pname if pname in top_6_set else "Outros"
            if bucket_name == "Outros":
                has_other_products = True
            grouped_products[pkey][bucket_name]["revenue"] += pdata["revenue"]
            grouped_products[pkey][bucket_name]["sales_count"] += pdata["sales_count"]

    chart_products = list(top_6_names)
    if has_other_products:
        chart_products.append("Outros")

    chart_series = []
    for key in sorted(grouped.keys()):
        chart_series.append({
            "period": key,
            "total_revenue": round(grouped[key]["revenue"], 2),
            "total_sales": grouped[key]["sales_count"],
            "by_product": {
                pname: {
                    "revenue": round(pdata["revenue"], 2),
                    "sales_count": pdata["sales_count"],
                }
                for pname, pdata in grouped_products[key].items()
            },
        })

    transactions.sort(key=lambda x: x["created_at"], reverse=True)

    totals["total_revenue"] = round(totals["total_revenue"], 2)

    # Lista completa de produtos distintos (ordenada alfabeticamente)
    all_products_list = sorted(list(all_product_names))

    return {
        "period_type": period,
        "totals": totals,
        "rows": sorted_rows,
        "top_products": sorted_products,
        "chart_series": chart_series,
        "chart_products": chart_products,
        "all_products": all_products_list,
        "all_labels": all_labels_list,
        "transactions": transactions
    }

