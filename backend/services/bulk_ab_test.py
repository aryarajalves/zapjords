from copy import deepcopy
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import zoneinfo

from sqlalchemy import case, func
from sqlalchemy.orm import Session

import models
from core.logger import setup_logger

logger = setup_logger(__name__)

BRAZIL_TZ = zoneinfo.ZoneInfo("America/Sao_Paulo")

AB_VARIANT_KEYS: Tuple[str, ...] = ("A", "B", "C", "D")
MAX_AB_VARIANTS = 4
MIN_AB_VARIANTS = 2

# Códigos/trechos da Meta que indicam bloqueio/pausa/inexistência do template (acionam failover)
TEMPLATE_BLOCKED_MARKERS: Tuple[str, ...] = (
    "132015",
    "132016",
    "132001",
    "paused due to low quality",
    "template is paused",
    "template is disabled",
    "permanently disabled",
    "template does not exist",
    "pausado devido à baixa qualidade",
    "pausado devido a baixa qualidade",
)


def is_template_blocked_error(reason: Optional[str]) -> bool:
    """Retorna True se o erro da Meta indicar template pausado, bloqueado ou desativado."""
    if not reason:
        return False
    low = str(reason).lower()
    return any(marker in low for marker in TEMPLATE_BLOCKED_MARKERS)


def normalize_ab_test_config(raw_config: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Valida e normaliza a configuração de Teste A/B (2 a 4 variantes: A, B, C, D).
    Retorna None se o Teste A/B não estiver habilitado.
    Levanta ValueError se habilitado com dados inválidos.
    """
    if not raw_config or not isinstance(raw_config, dict):
        return None
    if not raw_config.get("enabled"):
        return None

    raw_variants = raw_config.get("variants")
    if not isinstance(raw_variants, list):
        raise ValueError("Teste A/B requer uma lista de variantes.")

    cleaned_variants: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_variants[:MAX_AB_VARIANTS]):
        if not isinstance(item, dict):
            continue
        tpl_name = str(item.get("template_name") or "").strip()
        if not tpl_name:
            continue

        key = str(item.get("key") or AB_VARIANT_KEYS[len(cleaned_variants)]).strip().upper()
        if key not in AB_VARIANT_KEYS:
            key = AB_VARIANT_KEYS[len(cleaned_variants)]

        try:
            weight = float(item.get("weight", 0))
        except (TypeError, ValueError):
            weight = 0.0
        if weight < 0:
            weight = 0.0

        status = str(item.get("status") or "active").strip().lower()
        if status not in ("active", "blocked"):
            status = "active"

        cleaned_variants.append({
            "key": key,
            "template_name": tpl_name,
            "language": str(item.get("language") or "pt_BR").strip() or "pt_BR",
            "components": item.get("components") if isinstance(item.get("components"), list) else [],
            "weight": weight,
            "status": status,
            "blocked_reason": item.get("blocked_reason"),
            "blocked_at": item.get("blocked_at"),
            "rescued_from": int(item.get("rescued_from") or 0),
            "rescued_to": int(item.get("rescued_to") or 0),
        })

    if len(cleaned_variants) < MIN_AB_VARIANTS:
        raise ValueError("O Teste A/B exige pelo menos 2 templates (variantes) configurados.")

    # Garante que não há templates duplicados entre as variantes
    seen_templates = set()
    for v in cleaned_variants:
        tpl_norm = v["template_name"].lower()
        if tpl_norm in seen_templates:
            raise ValueError(
                f"Não é permitido usar o mesmo template ('{v['template_name']}') em mais de uma variante do Teste A/B."
            )
        seen_templates.add(tpl_norm)

    # Garante chaves únicas A, B, C, D na ordem
    seen_keys = set()
    for idx, v in enumerate(cleaned_variants):
        if v["key"] in seen_keys:
            v["key"] = AB_VARIANT_KEYS[idx]
        seen_keys.add(v["key"])

    # Normaliza os pesos para somar 100.0
    total_weight = sum(v["weight"] for v in cleaned_variants)
    if total_weight <= 0:
        equal = round(100.0 / len(cleaned_variants), 2)
        for v in cleaned_variants:
            v["weight"] = equal
    else:
        for v in cleaned_variants:
            v["weight"] = round((v["weight"] / total_weight) * 100.0, 2)

    failover_events = raw_config.get("failover_events")
    if not isinstance(failover_events, list):
        failover_events = []

    return {
        "enabled": True,
        "variants": cleaned_variants,
        "failover_events": list(failover_events),
    }


def get_active_ab_variants(ab_config: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Retorna apenas as variantes ainda ativas do Teste A/B."""
    if not ab_config or not ab_config.get("enabled"):
        return []
    return [v for v in ab_config.get("variants", []) if v.get("status", "active") == "active"]


class SmoothWeightedSelector:
    """
    Seletor Smooth Weighted Round-Robin (padrão NGINX).
    Garante distribuição proporcional exata (ex.: 50/50 => 50 A e 50 B) e
    rebalanceamento automático quando alguma variante é marcada como 'blocked'.
    """

    def __init__(self, ab_config: Dict[str, Any]):
        self.ab_config = ab_config
        self._current_weights: Dict[str, float] = {}

    def pick_next(self) -> Optional[Dict[str, Any]]:
        active = get_active_ab_variants(self.ab_config)
        if not active:
            return None
        if len(active) == 1:
            return active[0]

        total_weight = sum(max(float(v.get("weight") or 1.0), 0.1) for v in active)
        best_variant = None
        best_score = None

        for v in active:
            key = v["key"]
            w = max(float(v.get("weight") or 1.0), 0.1)
            new_score = self._current_weights.get(key, 0.0) + w
            self._current_weights[key] = new_score
            if best_score is None or new_score > best_score:
                best_score = new_score
                best_variant = v

        if best_variant is not None:
            self._current_weights[best_variant["key"]] -= total_weight

        return best_variant


def mark_ab_variant_blocked(ab_config: Dict[str, Any], variant_key: str, reason: str) -> bool:
    """
    Marca a variante informada como 'blocked' por pausa/bloqueio da Meta.
    Retorna True se ainda existir ao menos 1 variante ativa para failover,
    ou False se todas as variantes do teste foram bloqueadas.
    """
    now_iso = datetime.now(BRAZIL_TZ).isoformat()
    already_blocked = False

    for v in ab_config.get("variants", []):
        if v.get("key") == variant_key:
            if v.get("status") == "blocked":
                already_blocked = True
            else:
                v["status"] = "blocked"
                v["blocked_reason"] = str(reason or "Template pausado/bloqueado pela Meta")
                v["blocked_at"] = now_iso
            break

    active_remaining = get_active_ab_variants(ab_config)
    if not already_blocked:
        ab_config.setdefault("failover_events", []).append({
            "variant": variant_key,
            "reason": str(reason or "Template pausado/bloqueado pela Meta"),
            "timestamp": now_iso,
            "remaining_active": [v["key"] for v in active_remaining],
        })
        logger.warning(
            f"🔄 [AB_FAILOVER] Variante '{variant_key}' bloqueada pela Meta ({reason}). "
            f"Variantes ativas restantes: {[v['key'] for v in active_remaining]}"
        )

    return len(active_remaining) > 0


def record_ab_rescue(ab_config: Dict[str, Any], from_variant: str, to_variant: str, count: int = 1) -> None:
    """Incrementa os contadores de contatos resgatados por failover entre variantes."""
    if not ab_config or not from_variant or not to_variant:
        return
    for v in ab_config.get("variants", []):
        if v.get("key") == from_variant:
            v["rescued_from"] = int(v.get("rescued_from") or 0) + count
        elif v.get("key") == to_variant:
            v["rescued_to"] = int(v.get("rescued_to") or 0) + count


def compute_ab_test_stats(
    db: Session,
    trigger_id: int,
    ab_config: Optional[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """
    Agrega métricas reais por variante (A, B, C, D) diretamente no banco via GROUP BY.
    Retorna placar comparativo e variante líder por taxa de interação (quando houver interações).
    """
    if not ab_config or not isinstance(ab_config, dict) or not ab_config.get("enabled"):
        return None

    rows = (
        db.query(
            models.MessageStatus.ab_variant.label("ab_variant"),
            func.count(models.MessageStatus.id).label("total"),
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
            func.sum(
                case((models.MessageStatus.status == "failed", 1), else_=0)
            ).label("failed"),
            func.sum(
                case((models.MessageStatus.status == "blocked", 1), else_=0)
            ).label("blocked"),
            func.sum(
                case((models.MessageStatus.status == "skipped", 1), else_=0)
            ).label("skipped"),
            func.coalesce(func.sum(models.MessageStatus.meta_price_brl), 0.0).label("cost_brl"),
        )
        .filter(models.MessageStatus.trigger_id == trigger_id)
        .group_by(models.MessageStatus.ab_variant)
        .all()
    )

    stats_by_key: Dict[str, Any] = {}
    for r in rows:
        if r.ab_variant:
            stats_by_key[str(r.ab_variant).upper()] = r

    variants_report: List[Dict[str, Any]] = []
    total_rescued = 0
    best_variant_key = None
    best_score = (-1, -1.0)
    total_interactions_all = 0

    for v in ab_config.get("variants", []):
        key = str(v.get("key") or "").upper()
        row = stats_by_key.get(key)

        sent = int(row.sent or 0) if row else 0
        delivered = int(row.delivered or 0) if row else 0
        read = int(row.read or 0) if row else 0
        interactions = int(row.interactions or 0) if row else 0
        failed = int(row.failed or 0) if row else 0
        blocked = int(row.blocked or 0) if row else 0
        skipped = int(row.skipped or 0) if row else 0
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
            "blocked": blocked,
            "skipped": skipped,
            "cost_brl": cost_brl,
            "delivery_rate": delivery_rate,
            "read_rate": read_rate,
            "interaction_rate": interaction_rate,
            "rescued_from": rescued_from,
            "rescued_to": rescued_to,
        })

    return {
        "enabled": True,
        "trigger_id": trigger_id,
        "winner_variant": best_variant_key if total_interactions_all > 0 else None,
        "winner_metric": "interactions",
        "total_rescued_contacts": total_rescued,
        "failover_events": deepcopy(ab_config.get("failover_events") or []),
        "variants": variants_report,
    }
