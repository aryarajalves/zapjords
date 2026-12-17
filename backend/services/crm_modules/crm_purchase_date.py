"""
Extrai a data real da compra (pagamento aprovado) do payload de webhooks de vendas
(Hotmart, Kiwify, PagTrust, Eduzz e similares) para o card do Kanban de Vendas.
Só considera campos de aprovação/pagamento, então boleto gerado ou carrinho abandonado não viram "venda".
"""
from datetime import datetime, timezone, timedelta
from typing import Any, Optional
from zoneinfo import ZoneInfo

from core.logger import setup_logger

logger = setup_logger("crm_purchase_date")

BRT = ZoneInfo("America/Sao_Paulo")

# Campos que só existem (ou só têm valor) quando o pagamento foi aprovado
_APPROVAL_KEYS = (
    "approved_date",
    "approvedDate",
    "approved_at",
    "approvedAt",
    "confirmation_purchase_date",
    "paid_at",
    "paidAt",
    "payment_date",
    "data_aprovacao",
    "data_pagamento",
)
_NESTED_KEYS = ("purchase", "order", "sale", "transaction", "payment")
_TEXT_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d")


def parse_purchase_datetime(raw: Any) -> Optional[datetime]:
    """Converte epoch (s/ms), ISO ou texto BR em datetime UTC. Texto sem fuso é tratado como horário de Brasília."""
    if raw is None or isinstance(raw, bool):
        return None

    parsed: Optional[datetime] = None
    text = str(raw).strip()
    if isinstance(raw, (int, float)) or text.isdigit():
        try:
            num = float(text)
            if num > 1e11:
                num = num / 1000.0
            parsed = datetime.fromtimestamp(num, tz=timezone.utc)
        except (ValueError, OverflowError, OSError):
            return None
    elif text:
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            for fmt in _TEXT_FORMATS:
                try:
                    parsed = datetime.strptime(text, fmt)
                    break
                except ValueError:
                    continue

    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=BRT)
    parsed = parsed.astimezone(timezone.utc)

    # Descarta datas absurdas (ex.: epoch 0 ou futuro distante)
    now_utc = datetime.now(timezone.utc)
    if parsed.year < 2000 or parsed > now_utc + timedelta(days=1):
        return None
    return parsed


def _candidate_dicts(payload: dict):
    yield payload
    data = payload.get("data")
    if isinstance(data, dict):
        yield data
        for key in _NESTED_KEYS:
            if isinstance(data.get(key), dict):
                yield data[key]
    for key in _NESTED_KEYS:
        if isinstance(payload.get(key), dict):
            yield payload[key]


def extract_purchase_datetime(payload: Any) -> Optional[datetime]:
    """Procura a data de aprovação da compra no payload do webhook. Retorna None se não houver."""
    if not isinstance(payload, dict):
        return None
    try:
        for container in _candidate_dicts(payload):
            for key in _APPROVAL_KEYS:
                value = container.get(key)
                if value in (None, "", 0):
                    continue
                parsed = parse_purchase_datetime(value)
                if parsed:
                    return parsed
    except Exception as err:
        logger.error(f"❌ [CRM_PURCHASE_DATE] Falha ao extrair data da compra do payload: {err}")
    return None
