import copy
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

import models
from core.logger import logger
from services.bulk_ab_test import (
    get_active_ab_variants,
    mark_ab_variant_blocked,
    normalize_ab_test_config,
    record_ab_rescue,
)
from services.bulk_utility_guard import (
    _lookup_cached_category,
    _norm_category,
    format_utility_reclassified_reason,
)


def prepare_mapping_ab_config(raw_config: Optional[Dict[str, Any]], db: Optional[Session] = None, client_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """
    Valida e normaliza o ab_test_config de um WebhookEventMapping, preservando
    a categoria inicial ('initial_category') de cada variante para a Proteção Utilidade -> Marketing.
    """
    if not raw_config or not isinstance(raw_config, dict) or not raw_config.get("enabled"):
        return None

    normalized = normalize_ab_test_config(raw_config)
    if not normalized:
        return None

    raw_by_key = {
        str(v.get("key") or "").upper(): v
        for v in (raw_config.get("variants") or [])
        if isinstance(v, dict)
    }

    for v in normalized["variants"]:
        src = raw_by_key.get(v["key"], {})
        cat = _norm_category(src.get("initial_category") or src.get("category"))
        if not cat and db and client_id:
            cat = _lookup_cached_category(db, client_id, v["template_name"])
        v["initial_category"] = cat or "MARKETING"
        # Mapeamento de variáveis próprio da variante (B, C, D). A Variante A usa
        # o variables_mapping principal do gatilho (mesmo template do gatilho).
        if v["key"] != "A" and isinstance(src.get("variables_mapping"), list):
            v["variables_mapping"] = src["variables_mapping"]

    if isinstance(raw_config.get("rr_weights"), dict):
        normalized["rr_weights"] = dict(raw_config["rr_weights"])
    else:
        normalized["rr_weights"] = {}

    return normalized


def _enforce_webhook_utility_guard(db: Session, ab_cfg: Dict[str, Any], mapping: models.WebhookEventMapping, client_id: int) -> bool:
    """
    Verifica se alguma variante ativa que nasceu como UTILITY foi reclassificada para MARKETING
    no WhatsAppTemplateCache. Retorna True se houve alteração em ab_cfg.
    """
    if not getattr(mapping, "abort_on_utility_to_marketing", True):
        return False

    changed = False
    for v in ab_cfg.get("variants", []):
        if v.get("status") == "blocked":
            continue
        init_cat = _norm_category(v.get("initial_category") or v.get("category"))
        if init_cat != "UTILITY":
            continue
        current_cat = _lookup_cached_category(db, client_id, v.get("template_name", ""))
        if current_cat == "MARKETING":
            reason = format_utility_reclassified_reason(v.get("template_name", ""), source="cache_meta")
            mark_ab_variant_blocked(ab_cfg, v["key"], reason)
            changed = True
    return changed


def select_webhook_ab_variant(
    db: Session,
    mapping: models.WebhookEventMapping,
    client_id: int,
) -> Optional[Dict[str, Any]]:
    """
    Seleciona a próxima variante ativa do Teste A/B de um gatilho de Webhook usando
    Smooth Weighted Round-Robin persistido no próprio mapping.ab_test_config.
    Retorna None se o Teste A/B estiver ativo mas todas as variantes estiverem bloqueadas.
    """
    # O mapping recebido pode pertencer a outra sessão (carregado na rota do webhook).
    # Recarrega na sessão atual com lock de linha para persistir o estado do round-robin
    # e serializar webhooks concorrentes do mesmo gatilho.
    if getattr(mapping, "id", None) is not None:
        db_mapping = (
            db.query(models.WebhookEventMapping)
            .filter(models.WebhookEventMapping.id == mapping.id)
            .with_for_update()
            .first()
        )
        if db_mapping is not None:
            mapping = db_mapping

    raw_cfg = getattr(mapping, "ab_test_config", None)
    if not raw_cfg or not isinstance(raw_cfg, dict) or not raw_cfg.get("enabled"):
        return None

    ab_cfg = copy.deepcopy(raw_cfg)
    _enforce_webhook_utility_guard(db, ab_cfg, mapping, client_id)

    active = get_active_ab_variants(ab_cfg)
    if not active:
        mapping.ab_test_config = ab_cfg
        flag_modified(mapping, "ab_test_config")
        db.commit()
        return None

    if len(active) == 1:
        chosen = active[0]
    else:
        rr_weights = ab_cfg.setdefault("rr_weights", {})
        total_weight = sum(max(float(v.get("weight") or 1.0), 0.1) for v in active)
        chosen = None
        best_score = None
        for v in active:
            key = v["key"]
            w = max(float(v.get("weight") or 1.0), 0.1)
            new_score = float(rr_weights.get(key, 0.0)) + w
            rr_weights[key] = new_score
            if best_score is None or new_score > best_score:
                best_score = new_score
                chosen = v
        if chosen is not None:
            rr_weights[chosen["key"]] -= total_weight

    mapping.ab_test_config = ab_cfg
    flag_modified(mapping, "ab_test_config")
    # Commit imediato: grava o round-robin e libera o lock antes do restante do processamento
    db.commit()
    return chosen


def failover_webhook_ab_variant(
    db: Session,
    mapping_id: int,
    failed_variant_key: str,
    reason: str,
    client_id: int,
) -> Optional[Dict[str, Any]]:
    """
    Marca a variante que falhou (#132015/#132016/#132001 ou Utilidade->Marketing) como bloqueada
    no WebhookEventMapping e retorna imediatamente outra variante ativa para resgatar o lead.
    """
    mapping = db.query(models.WebhookEventMapping).filter(models.WebhookEventMapping.id == mapping_id).first()
    if not mapping or not isinstance(mapping.ab_test_config, dict) or not mapping.ab_test_config.get("enabled"):
        return None

    ab_cfg = copy.deepcopy(mapping.ab_test_config)
    has_remaining = mark_ab_variant_blocked(ab_cfg, failed_variant_key, reason)
    if not has_remaining:
        mapping.ab_test_config = ab_cfg
        flag_modified(mapping, "ab_test_config")
        db.commit()
        return None

    _enforce_webhook_utility_guard(db, ab_cfg, mapping, client_id)
    active = get_active_ab_variants(ab_cfg)
    if not active:
        mapping.ab_test_config = ab_cfg
        flag_modified(mapping, "ab_test_config")
        db.commit()
        return None

    next_variant = active[0]
    record_ab_rescue(ab_cfg, failed_variant_key, next_variant["key"], 1)
    mapping.ab_test_config = ab_cfg
    flag_modified(mapping, "ab_test_config")
    db.commit()

    logger.info(
        f"♻️ [WEBHOOK_AB_FAILOVER] Gatilho #{mapping_id}: Variante '{failed_variant_key}' bloqueada. "
        f"Lead resgatado imediatamente com Variante '{next_variant['key']}' ({next_variant['template_name']})."
    )
    return next_variant


def compute_webhook_mapping_ab_stats(
    db: Session,
    mapping: models.WebhookEventMapping,
    client_id: int,
    days: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Agrega via SQL (GROUP BY ab_variant) as métricas reais de todos os envios do Teste A/B
    realizados por um gatilho de Webhook específico (com filtro opcional por dias).
    """
    ab_cfg = getattr(mapping, "ab_test_config", None)
    if not ab_cfg or not isinstance(ab_cfg, dict) or not ab_cfg.get("enabled"):
        return {"enabled": False, "mapping_id": mapping.id, "variants": []}

    # Busca IDs dos ScheduledTriggers pertencentes a este mapping (filtrando por client_id e integration_id)
    trig_query = db.query(models.ScheduledTrigger.id, models.ScheduledTrigger.processed_data).filter(
        models.ScheduledTrigger.client_id == client_id,
        models.ScheduledTrigger.integration_id == str(mapping.integration_id),
        # Disparos simulados do Teste de Escala não entram no placar real
        or_(models.ScheduledTrigger.is_stress_test == False, models.ScheduledTrigger.is_stress_test.is_(None)),  # noqa: E712
    )
    if days and days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        trig_query = trig_query.filter(models.ScheduledTrigger.created_at >= cutoff)

    trigger_ids = [
        tid for tid, pdata in trig_query.all()
        if isinstance(pdata, dict) and str(pdata.get("webhook_mapping_id")) == str(mapping.id)
    ]

    stats_by_key: Dict[str, Any] = {}
    if trigger_ids:
        rows = (
            db.query(
                models.MessageStatus.ab_variant.label("ab_variant"),
                func.sum(
                    case(
                        (models.MessageStatus.status.in_(["sent", "delivered", "read", "interaction"]), 1),
                        else_=0,
                    )
                ).label("sent"),
                func.sum(
                    case(
                        (models.MessageStatus.status.in_(["delivered", "read", "interaction"]), 1),
                        else_=0,
                    )
                ).label("delivered"),
                func.sum(
                    case(
                        (models.MessageStatus.status.in_(["read", "interaction"]), 1),
                        else_=0,
                    )
                ).label("read"),
                func.sum(
                    case(
                        (models.MessageStatus.is_interaction == True, 1),  # noqa: E712
                        else_=0,
                    )
                ).label("interactions"),
                func.sum(case((models.MessageStatus.status == "failed", 1), else_=0)).label("failed"),
                func.coalesce(func.sum(models.MessageStatus.meta_price_brl), 0.0).label("cost_brl"),
            )
            .filter(models.MessageStatus.trigger_id.in_(trigger_ids))
            .group_by(models.MessageStatus.ab_variant)
            .all()
        )
        for r in rows:
            if r.ab_variant:
                stats_by_key[str(r.ab_variant).upper()] = r

    variants_report: List[Dict[str, Any]] = []
    total_rescued = 0
    best_variant_key = None
    best_score = (-1, -1.0)
    total_interactions_all = 0

    for v in ab_cfg.get("variants", []):
        key = str(v.get("key") or "").upper()
        row = stats_by_key.get(key)

        sent = int(row.sent or 0) if row else 0
        delivered = int(row.delivered or 0) if row else 0
        read = int(row.read or 0) if row else 0
        interactions = int(row.interactions or 0) if row else 0
        failed = int(row.failed or 0) if row else 0
        cost_brl = round(float(row.cost_brl or 0.0), 4) if row else 0.0

        delivery_rate = round((delivered / sent) * 100.0, 1) if sent > 0 else 0.0
        read_rate = round((read / delivered) * 100.0, 1) if delivered > 0 else 0.0
        interaction_base = delivered if delivered > 0 else sent
        interaction_rate = round((interactions / interaction_base) * 100.0, 1) if interaction_base > 0 else 0.0

        rescued_from = int(v.get("rescued_from") or 0)
        rescued_to = int(v.get("rescued_to") or 0)
        total_rescued += rescued_from
        total_interactions_all += interactions

        is_active_variant = str(v.get("status", "active")).lower() != "blocked"
        if is_active_variant and interactions > 0 and (interactions, interaction_rate) > best_score:
            best_score = (interactions, interaction_rate)
            best_variant_key = key

        variants_report.append({
            "key": key,
            "template_name": v.get("template_name"),
            "language": v.get("language", "pt_BR"),
            "weight": v.get("weight", 0),
            "status": v.get("status", "active"),
            "blocked_reason": v.get("blocked_reason"),
            "blocked_at": v.get("blocked_at"),
            "sent": sent,
            "delivered": delivered,
            "read": read,
            "interactions": interactions,
            "failed": failed,
            "cost_brl": cost_brl,
            "delivery_rate": delivery_rate,
            "read_rate": read_rate,
            "interaction_rate": interaction_rate,
            "rescued_from": rescued_from,
            "rescued_to": rescued_to,
        })

    return {
        "enabled": True,
        "mapping_id": mapping.id,
        "days": days,
        "winner_variant": best_variant_key if total_interactions_all > 0 else None,
        "winner_metric": "interactions",
        "total_rescued_contacts": total_rescued,
        "failover_events": copy.deepcopy(ab_cfg.get("failover_events") or []),
        "variants": variants_report,
    }
