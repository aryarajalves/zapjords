from datetime import datetime
from typing import Any, Dict, List

from sqlalchemy.orm import Session

import models
from core.logger import logger

# Status do ScheduledTrigger agrupados para o painel do Teste de Escala
_STATUS_GROUPS = {
    "completed": "completed",
    "sent": "completed",
    "paused_waiting_delivery": "completed",
    "pending": "pending",
    "queued": "pending",
    "processing": "pending",
    "failed": "failed",
    "cancelled": "cancelled",
}

MAX_STRESS_TRIGGERS = 20000


def _expected_pcts(variants: List[Dict[str, Any]]) -> Dict[str, float]:
    """Percentual esperado de cada variante (pesos das variantes ativas normalizados para 100%)."""
    active = [v for v in variants if str(v.get("status", "active")).lower() != "blocked"]
    total = sum(max(float(v.get("weight") or 0), 0.0) for v in active)
    out: Dict[str, float] = {}
    for v in variants:
        key = str(v.get("key") or "").upper()
        if v not in active or total <= 0:
            out[key] = 0.0
        else:
            out[key] = round(max(float(v.get("weight") or 0), 0.0) / total * 100.0, 1)
    return out


def compute_stress_ab_report(
    db: Session,
    integration: models.WebhookIntegration,
    client_id: int,
    since: datetime,
) -> Dict[str, Any]:
    """
    Relatório do Teste A/B para o Teste de Escala (modo Webhook): conta, por gatilho com A/B ativo,
    quantos disparos simulados (is_stress_test) caíram em cada variante desde `since`,
    comparando com o percentual configurado e agrupando o status dos envios.
    """
    mappings = (
        db.query(models.WebhookEventMapping)
        .filter(models.WebhookEventMapping.integration_id == integration.id)
        .all()
    )
    ab_mappings = {
        str(m.id): m for m in mappings
        if isinstance(m.ab_test_config, dict) and m.ab_test_config.get("enabled")
        and len(m.ab_test_config.get("variants") or []) >= 2
    }

    triggers = (
        db.query(models.ScheduledTrigger)
        .filter(
            models.ScheduledTrigger.client_id == client_id,
            models.ScheduledTrigger.integration_id == str(integration.id),
            models.ScheduledTrigger.is_stress_test == True,  # noqa: E712
            models.ScheduledTrigger.parent_id.is_(None),
            models.ScheduledTrigger.created_at >= since,
        )
        .order_by(models.ScheduledTrigger.id.asc())
        .limit(MAX_STRESS_TRIGGERS)
        .all()
    )

    buckets: Dict[str, Dict[str, Any]] = {}
    without_ab = 0
    for t in triggers:
        pdata = t.processed_data if isinstance(t.processed_data, dict) else {}
        variant = str(pdata.get("_ab_variant") or "").upper()
        mapping_id = str(pdata.get("webhook_mapping_id") or "")
        if not variant or mapping_id not in ab_mappings:
            without_ab += 1
            continue
        per_map = buckets.setdefault(mapping_id, {})
        row = per_map.setdefault(variant, {
            "count": 0, "completed": 0, "pending": 0, "failed": 0, "cancelled": 0,
            "delivered": 0, "read": 0, "interactions": 0, "templates": set(),
        })
        row["count"] += 1
        group = _STATUS_GROUPS.get(str(t.status or "").lower(), "pending")
        row[group] += 1
        row["delivered"] += int(t.total_delivered or 0)
        row["read"] += int(t.total_read or 0)
        row["interactions"] += int(t.total_interactions or 0)
        if t.template_name:
            row["templates"].add(t.template_name)

    mappings_report: List[Dict[str, Any]] = []
    for mapping_id, mapping in ab_mappings.items():
        cfg_variants = mapping.ab_test_config.get("variants") or []
        expected = _expected_pcts(cfg_variants)
        per_map = buckets.get(mapping_id, {})
        total = sum(r["count"] for r in per_map.values())
        variants_out = []
        for v in cfg_variants:
            key = str(v.get("key") or "").upper()
            r = per_map.get(key) or {}
            count = int(r.get("count", 0))
            real_pct = round(count / total * 100.0, 1) if total else 0.0
            variants_out.append({
                "key": key,
                "template_name": v.get("template_name"),
                "weight": v.get("weight", 0),
                "variant_status": v.get("status", "active"),
                "blocked_reason": v.get("blocked_reason"),
                "expected_pct": expected.get(key, 0.0),
                "real_pct": real_pct,
                "diff_pct": round(real_pct - expected.get(key, 0.0), 1) if total else 0.0,
                "count": count,
                "completed": int(r.get("completed", 0)),
                "pending": int(r.get("pending", 0)),
                "failed": int(r.get("failed", 0)),
                "cancelled": int(r.get("cancelled", 0)),
                "delivered": int(r.get("delivered", 0)),
                "read": int(r.get("read", 0)),
                "interactions": int(r.get("interactions", 0)),
                "templates_used": sorted(r.get("templates", set())),
            })
        mappings_report.append({
            "mapping_id": mapping.id,
            "event_type": mapping.event_type,
            "product_name": mapping.product_name,
            "total": total,
            "variants": variants_out,
        })

    logger.info(
        f"📊 [STRESS_AB] Relatório A/B do Teste de Escala | Integração {integration.id} | "
        f"{len(triggers)} disparos simulados | {len(ab_mappings)} gatilho(s) com A/B"
    )
    return {
        "integration_id": str(integration.id),
        "since": since.isoformat(),
        "total_stress_triggers": len(triggers),
        "without_ab": without_ab,
        "ab_mappings_count": len(ab_mappings),
        "mappings": mappings_report,
    }
