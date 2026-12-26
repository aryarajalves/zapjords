"""Filtros compartilhados para listagem e re-tentativa em lote do histórico de webhooks."""

from datetime import datetime, timedelta, timezone as dt_tz
from typing import Optional
import zoneinfo

from fastapi import HTTPException
from sqlalchemy import String, and_, cast, not_, or_

import models


BRT_TZ = zoneinfo.ZoneInfo("America/Sao_Paulo")


def _parse_brt_day(raw_date: str, field_label: str = "data") -> datetime:
    try:
        parsed = datetime.strptime(raw_date.strip(), "%Y-%m-%d")
        return parsed.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=BRT_TZ)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Formato de {field_label} inválido. Use YYYY-MM-DD.",
        )


def apply_webhook_history_filters(
    query,
    *,
    event_type: Optional[str] = None,
    status: Optional[str] = None,
    mapping: Optional[str] = None,
    stress_test: Optional[str] = None,
    manychat_status: Optional[str] = None,
    search: Optional[str] = None,
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
):
    """Aplica todos os filtros suportados sobre uma query de models.WebhookHistory."""
    eff_event_type = (event_type or status or "").strip()
    if eff_event_type:
        query = query.filter(models.WebhookHistory.event_type == eff_event_type)

    if mapping and mapping.strip().lower() in ("mapped", "unmapped"):
        is_unmapped = and_(
            models.WebhookHistory.status == "skipped",
            or_(
                models.WebhookHistory.error_message.ilike("%mapeamento%"),
                models.WebhookHistory.error_message.ilike("%mapping%"),
            ),
        )
        if mapping.strip().lower() == "unmapped":
            query = query.filter(is_unmapped)
        else:
            query = query.filter(not_(is_unmapped))

    if stress_test and stress_test.strip().lower() in ("only", "exclude"):
        is_stress_expr = or_(
            cast(models.WebhookHistory.processed_data, String).ilike('%"is_stress_test": true%'),
            cast(models.WebhookHistory.processed_data, String).ilike('%"is_stress_test":true%'),
        )
        if stress_test.strip().lower() == "only":
            query = query.filter(models.WebhookHistory.processed_data.isnot(None), is_stress_expr)
        else:
            query = query.filter(or_(models.WebhookHistory.processed_data.is_(None), not_(is_stress_expr)))

    if manychat_status and manychat_status.strip().lower() in (
        "failed",
        "error",
        "failed_other",
        "success",
        "pending",
        "skipped",
    ):
        mc_filter = manychat_status.strip().lower()
        mc_status_col = models.WebhookHistory.processed_data["manychat_sync"]["status"].as_string()
        mc_error_col = models.WebhookHistory.processed_data["manychat_sync"]["error"].as_string()
        mc_has_error = or_(
            mc_status_col.in_(["failed", "partial_success"]),
            and_(mc_error_col.isnot(None), mc_error_col != "", mc_error_col != "null"),
        )
        if mc_filter in ("failed", "error"):
            query = query.filter(
                models.WebhookHistory.processed_data.isnot(None),
                mc_has_error,
            )
        elif mc_filter == "failed_other":
            is_invalid_or_missing_phone_expr = or_(
                mc_error_col.ilike("%telefone ausente ou inv%"),
                mc_error_col.ilike("%sem n%mero%"),
                mc_error_col.ilike("%missing phone%"),
                mc_error_col.ilike("%no phone%"),
                mc_error_col.ilike("%not a valid whatsapp id%"),
                mc_error_col.ilike("%whatsapp id%inv%lido%"),
                mc_error_col.ilike("%n%mero%inv%lido%"),
                mc_error_col.ilike("%invalid phone%"),
            )
            query = query.filter(
                models.WebhookHistory.processed_data.isnot(None),
                mc_has_error,
                or_(mc_error_col.is_(None), not_(is_invalid_or_missing_phone_expr)),
            )
        else:
            query = query.filter(
                models.WebhookHistory.processed_data.isnot(None),
                mc_status_col == mc_filter,
            )

    if search and search.strip():
        search_clean = search.strip()
        search_digits = "".join(filter(str.isdigit, search_clean))

        filters = [
            cast(models.WebhookHistory.processed_data["name"], String).ilike(f"%{search_clean}%"),
            cast(models.WebhookHistory.processed_data["phone"], String).ilike(f"%{search_clean}%"),
            cast(models.WebhookHistory.payload, String).ilike(f"%{search_clean}%"),
        ]

        if search_digits and len(search_digits) > 5:
            filters.append(cast(models.WebhookHistory.processed_data["phone"], String).ilike(f"%{search_digits}%"))
            filters.append(cast(models.WebhookHistory.payload, String).ilike(f"%{search_digits}%"))

        query = query.filter(or_(*filters))

    # Filtro de período (America/Sao_Paulo): date_from/date_to têm precedência; 'date' mantido por compatibilidade
    eff_from = (date_from or "").strip()
    eff_to = (date_to or "").strip()
    eff_single = (date or "").strip()

    if eff_from or eff_to:
        if eff_from:
            start_brt = _parse_brt_day(eff_from, "data inicial")
            query = query.filter(models.WebhookHistory.created_at >= start_brt.astimezone(dt_tz.utc))
        if eff_to:
            end_brt = _parse_brt_day(eff_to, "data final") + timedelta(days=1)
            query = query.filter(models.WebhookHistory.created_at < end_brt.astimezone(dt_tz.utc))
    elif eff_single:
        start_brt = _parse_brt_day(eff_single, "data")
        end_brt = start_brt + timedelta(days=1)
        query = query.filter(
            models.WebhookHistory.created_at >= start_brt.astimezone(dt_tz.utc),
            models.WebhookHistory.created_at < end_brt.astimezone(dt_tz.utc),
        )

    return query
