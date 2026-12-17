"""
Preenche `sales_deals.purchased_at` dos cards antigos com a data real da compra,
lida do histórico de webhooks de venda aprovada (mesmo telefone, mesmo cliente).
Sem data no payload, usa a hora em que o webhook de compra aprovada chegou.
"""
from datetime import timezone
from typing import Dict, Optional

from sqlalchemy.orm import Session

import models
from core.logger import setup_logger
from models.crm import SalesDeal
from services.crm_modules.crm_purchase_date import extract_purchase_datetime
from services.webhooks_parsing.event_helpers import normalize_event_type

logger = setup_logger("crm_purchase_backfill")

SALE_EVENT_TYPES = {"compra_aprovada", "compra_aprovada_ob", "compra_concluida"}


def _phone_suffix(raw) -> Optional[str]:
    digits = "".join(ch for ch in str(raw or "") if ch.isdigit())
    return digits[-8:] if len(digits) >= 8 else None


def _history_phone(history) -> Optional[str]:
    processed = history.processed_data if isinstance(history.processed_data, dict) else {}
    return processed.get("phone") or processed.get("contact_phone")


def build_purchase_map(db: Session, client_id: int) -> Dict[str, object]:
    """Mapa sufixo do telefone (8 dígitos) -> data da compra aprovada mais recente."""
    integration_ids = [
        row[0] for row in db.query(models.WebhookIntegration.id).filter(
            models.WebhookIntegration.client_id == client_id
        ).all()
    ]
    purchase_map: Dict[str, object] = {}
    if not integration_ids:
        return purchase_map

    histories = db.query(models.WebhookHistory).filter(
        models.WebhookHistory.integration_id.in_(integration_ids)
    ).order_by(models.WebhookHistory.id.asc()).yield_per(500)

    for history in histories:
        if normalize_event_type(history.event_type) not in SALE_EVENT_TYPES:
            continue
        suffix = _phone_suffix(_history_phone(history))
        if not suffix:
            continue
        sale_at = extract_purchase_datetime(history.payload) or history.created_at
        if not sale_at:
            continue
        if sale_at.tzinfo is None:
            sale_at = sale_at.replace(tzinfo=timezone.utc)
        current = purchase_map.get(suffix)
        if current is None or sale_at > current:
            purchase_map[suffix] = sale_at
    return purchase_map


def backfill_deals_purchased_at(db: Session, client_id: Optional[int] = None) -> int:
    """Atualiza os cards sem `purchased_at` que têm compra aprovada no histórico. Retorna quantos foram atualizados."""
    client_query = db.query(SalesDeal.client_id).filter(SalesDeal.purchased_at.is_(None))
    if client_id is not None:
        client_query = client_query.filter(SalesDeal.client_id == client_id)
    client_ids = sorted({row[0] for row in client_query.distinct().all()})

    updated = 0
    for cid in client_ids:
        purchase_map = build_purchase_map(db, cid)
        if not purchase_map:
            continue
        deals = db.query(SalesDeal).filter(
            SalesDeal.client_id == cid,
            SalesDeal.purchased_at.is_(None)
        ).all()
        for deal in deals:
            sale_at = purchase_map.get(_phone_suffix(deal.contact_phone))
            if sale_at:
                deal.purchased_at = sale_at
                updated += 1
        db.commit()
        logger.info(f"✅ [CRM_PURCHASE_BACKFILL] Cliente {cid}: datas de compra preenchidas até aqui = {updated}")
    return updated
