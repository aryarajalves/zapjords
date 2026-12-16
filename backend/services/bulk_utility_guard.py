import copy
from datetime import datetime
from typing import Any, Dict, List, Optional
import zoneinfo

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

import models
from core.logger import setup_logger
from services.bulk_ab_test import mark_ab_variant_blocked, normalize_ab_test_config

logger = setup_logger(__name__)

BRAZIL_TZ = zoneinfo.ZoneInfo("America/Sao_Paulo")


def _norm_category(cat: Optional[str]) -> str:
    val = str(cat or "").strip().upper()
    if val in ("UTILITY", "UTILIDADE"):
        return "UTILITY"
    if val in ("MARKETING",):
        return "MARKETING"
    if val in ("AUTHENTICATION", "AUTENTICACAO", "AUTENTICAÇÃO"):
        return "AUTHENTICATION"
    return val


def _lookup_cached_category(db: Optional[Session], client_id: Optional[int], template_name: str) -> str:
    if not db or not client_id or not template_name:
        return ""
    try:
        tpl = (
            db.query(models.WhatsAppTemplateCache)
            .filter(
                models.WhatsAppTemplateCache.client_id == client_id,
                models.WhatsAppTemplateCache.name == template_name,
            )
            .first()
        )
        return _norm_category(getattr(tpl, "category", None)) if tpl else ""
    except Exception:
        return ""


def build_utility_guard_config(
    enabled: bool,
    template_name: Optional[str] = None,
    template_category: Optional[str] = None,
    ab_config: Optional[Dict[str, Any]] = None,
    db: Optional[Session] = None,
    client_id: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """
    Constrói a configuração de Proteção Utilidade -> Marketing.
    Vigia individualmente apenas os templates que começaram como UTILITY.
    Templates conscientemente escolhidos como MARKETING não entram na lista vigiada.
    """
    if not enabled:
        return None

    guarded_templates: List[str] = []

    if ab_config and ab_config.get("enabled"):
        for v in ab_config.get("variants", []):
            t_name = str(v.get("template_name") or "").strip()
            if not t_name:
                continue
            cat = _norm_category(v.get("category") or v.get("initial_category"))
            if not cat:
                cat = _lookup_cached_category(db, client_id, t_name)
            if not cat and _norm_category(template_category) == "UTILITY":
                cat = "UTILITY"
            v["initial_category"] = cat or "MARKETING"
            if cat == "UTILITY" and t_name not in guarded_templates:
                guarded_templates.append(t_name)
    elif template_name:
        t_name = str(template_name).strip()
        cat = _norm_category(template_category) or _lookup_cached_category(db, client_id, t_name)
        if cat == "UTILITY":
            guarded_templates.append(t_name)

    if not guarded_templates:
        return None

    return {
        "enabled": True,
        "guarded_templates": guarded_templates,
        "tripped_templates": {},
    }


def format_utility_reclassified_reason(template_name: str, source: str = "meta") -> str:
    return (
        f"🛡️ Proteção Utilidade: o template '{template_name}' foi reclassificado pela Meta "
        f"de Utilidade para Marketing (detecção: {source})."
    )


def is_template_guarded(utility_guard: Optional[Dict[str, Any]], template_name: Optional[str]) -> bool:
    if not utility_guard or not isinstance(utility_guard, dict) or not utility_guard.get("enabled"):
        return False
    if not template_name:
        return False
    clean = str(template_name).split("|")[0].strip().lower()
    guarded = [str(t).split("|")[0].strip().lower() for t in (utility_guard.get("guarded_templates") or [])]
    return clean in guarded


def check_template_reclassified_to_marketing(
    db: Optional[Session],
    client_id: Optional[int],
    template_name: Optional[str],
    utility_guard: Optional[Dict[str, Any]],
) -> Optional[str]:
    """
    Camada 1: verifica antes/durante o envio se um template vigiado (UTILITY)
    já foi marcado como reclassificado ou mudou para MARKETING no WhatsAppTemplateCache.
    """
    if not is_template_guarded(utility_guard, template_name):
        return None

    clean_name = str(template_name).split("|")[0].strip()
    tripped = utility_guard.get("tripped_templates") or {}
    for k, reason in tripped.items():
        if str(k).strip().lower() == clean_name.lower():
            return str(reason)

    current_cat = _lookup_cached_category(db, client_id, clean_name)
    if current_cat == "MARKETING":
        return format_utility_reclassified_reason(clean_name, source="cache_meta")

    return None


def trip_trigger_utility_guard(
    db: Session,
    trigger: models.ScheduledTrigger,
    template_name: str,
    source: str = "meta",
) -> str:
    """
    Aciona a proteção de Utilidade -> Marketing em um ScheduledTrigger específico:
      - No Teste A/B: bloqueia apenas a variante afetada; se não restar nenhuma ativa, aborta o disparo.
      - No Disparo Simples: aborta imediatamente o disparo com o motivo explicativo.
    """
    clean_name = str(template_name).split("|")[0].strip()
    pdata = copy.deepcopy(trigger.processed_data or {})
    guard = pdata.get("utility_guard")
    if not isinstance(guard, dict) or not is_template_guarded(guard, clean_name):
        return "not_guarded"

    reason = format_utility_reclassified_reason(clean_name, source=source)
    guard.setdefault("tripped_templates", {})[clean_name] = reason
    pdata["utility_guard"] = guard
    trigger.processed_data = pdata
    flag_modified(trigger, "processed_data")

    ab_cfg = None
    try:
        ab_cfg = normalize_ab_test_config(getattr(trigger, "ab_test_config", None))
    except ValueError:
        ab_cfg = None

    if ab_cfg and ab_cfg.get("enabled"):
        matched_key = None
        for v in ab_cfg.get("variants", []):
            if str(v.get("template_name") or "").strip().lower() == clean_name.lower():
                matched_key = v.get("key")
                break
        if matched_key:
            has_remaining = mark_ab_variant_blocked(ab_cfg, matched_key, reason)
            trigger.ab_test_config = copy.deepcopy(ab_cfg)
            flag_modified(trigger, "ab_test_config")
            if not has_remaining:
                trigger.status = "aborted"
                trigger.failure_reason = (
                    "🛡️ Disparo abortado automaticamente pela Proteção Utilidade: "
                    "todos os templates do Teste A/B foram pausados/bloqueados ou reclassificados para Marketing pela Meta."
                )
                logger.error(f"🛑 [UTILITY_GUARD] Trigger #{trigger.id} abortado — nenhuma variante ativa restante.")
                return "aborted"
            logger.warning(
                f"🛡️ [UTILITY_GUARD] Variante '{matched_key}' ('{clean_name}') bloqueada no Trigger #{trigger.id}. "
                f"Disparo prossegue nas variantes ativas restantes."
            )
            return "variant_blocked"

    # Disparo simples (1 template)
    trigger.status = "aborted"
    trigger.failure_reason = reason
    logger.error(f"🛑 [UTILITY_GUARD] Disparo simples #{trigger.id} abortado: {reason}")
    return "aborted"


def handle_meta_template_category_update(
    db: Session,
    payload: Dict[str, Any],
    client_id: Optional[int] = None,
) -> int:
    """
    Camada 2: processa o webhook oficial 'message_template_category_update' da Meta.
    Atualiza WhatsAppTemplateCache e aciona a proteção nos disparos ativos/agendados.
    """
    updated_triggers = 0
    for entry in payload.get("entry", []) or []:
        waba_id = str(entry.get("id") or "").strip()
        for change in entry.get("changes", []) or []:
            if str(change.get("field") or "").strip().lower() != "message_template_category_update":
                continue
            value = change.get("value") or {}
            tpl_name = str(value.get("message_template_name") or "").strip()
            new_cat = _norm_category(value.get("new_category"))
            if not tpl_name or not new_cat:
                continue

            resolved_client_ids: List[int] = []
            if client_id:
                resolved_client_ids.append(int(client_id))
            elif waba_id:
                cfgs = (
                    db.query(models.AppConfig)
                    .filter(
                        models.AppConfig.key == "WA_BUSINESS_ACCOUNT_ID",
                        models.AppConfig.value == waba_id,
                    )
                    .all()
                )
                resolved_client_ids = [int(c.client_id) for c in cfgs if c.client_id]

            for cid in resolved_client_ids:
                db.query(models.WhatsAppTemplateCache).filter(
                    models.WhatsAppTemplateCache.client_id == cid,
                    models.WhatsAppTemplateCache.name == tpl_name,
                ).update({"category": new_cat}, synchronize_session=False)

                if new_cat == "MARKETING":
                    active_triggers = (
                        db.query(models.ScheduledTrigger)
                        .filter(
                            models.ScheduledTrigger.client_id == cid,
                            models.ScheduledTrigger.is_bulk == True,  # noqa: E712
                            models.ScheduledTrigger.status.in_(["queued", "processing", "pending"]),
                        )
                        .all()
                    )
                    for trig in active_triggers:
                        res = trip_trigger_utility_guard(db, trig, tpl_name, source="webhook_meta")
                        if res in ("variant_blocked", "aborted"):
                            updated_triggers += 1

    if updated_triggers > 0:
        db.commit()
    return updated_triggers


def handle_meta_pricing_marketing_detected(
    db: Session,
    trigger: Optional[models.ScheduledTrigger],
    message_record: Optional[models.MessageStatus],
    pricing_category: Optional[str],
) -> bool:
    """
    Camada 3: detecta em tempo real via pricing.category == 'marketing' no whatsapp_status.py
    que a Meta passou a cobrar um template vigiado como Marketing.
    """
    if not trigger or not message_record:
        return False
    if _norm_category(pricing_category) != "MARKETING":
        return False

    tpl_name = str(getattr(message_record, "template_name", None) or trigger.template_name or "").split("|")[0].strip()
    if not tpl_name:
        return False

    guard = (trigger.processed_data or {}).get("utility_guard")
    if not is_template_guarded(guard, tpl_name):
        return False

    # Atualiza o cache local imediatamente para proteger futuros disparos também
    try:
        db.query(models.WhatsAppTemplateCache).filter(
            models.WhatsAppTemplateCache.client_id == trigger.client_id,
            models.WhatsAppTemplateCache.name == tpl_name,
        ).update({"category": "MARKETING"}, synchronize_session=False)
    except Exception as e_cache:
        logger.warning(f"⚠️ [UTILITY_GUARD] Falha ao atualizar cache do template '{tpl_name}': {e_cache}")

    action = trip_trigger_utility_guard(db, trigger, tpl_name, source="pricing_tempo_real")
    return action in ("variant_blocked", "aborted")


def enforce_utility_guard_before_batch(
    db: Session,
    current_trig: models.ScheduledTrigger,
    ab_config: Optional[Dict[str, Any]],
    template_name: Optional[str],
    client_id: Optional[int],
) -> bool:
    """
    Executa a checagem de Proteção Utilidade -> Marketing antes de cada lote no bulk.py:
      1. Sincroniza bloqueios de variantes A/B gravados assincronamente por webhook/pricing.
      2. Verifica a Camada 1 (cache/tripped) para cada variante ativa (A/B) ou template único.
    Retorna True se o disparo deve ser abortado imediatamente, False caso possa prosseguir.
    """
    pdata = current_trig.processed_data or {}
    guard = pdata.get("utility_guard")

    # 1. Sincroniza variantes bloqueadas externamente no banco para o ab_config em memória
    if ab_config and ab_config.get("enabled") and isinstance(getattr(current_trig, "ab_test_config", None), dict):
        db_variants = {
            str(v.get("key") or "").upper(): v
            for v in (current_trig.ab_test_config.get("variants") or [])
        }
        for mem_v in ab_config.get("variants", []):
            db_v = db_variants.get(str(mem_v.get("key") or "").upper())
            if db_v and db_v.get("status") == "blocked" and mem_v.get("status") != "blocked":
                mem_v["status"] = "blocked"
                mem_v["blocked_reason"] = db_v.get("blocked_reason")
                mem_v["blocked_at"] = db_v.get("blocked_at")

    if not isinstance(guard, dict) or not guard.get("enabled"):
        return False

    # 2. Caso Teste A/B
    if ab_config and ab_config.get("enabled"):
        changed = False
        for v in ab_config.get("variants", []):
            if v.get("status") == "blocked":
                continue
            reason = check_template_reclassified_to_marketing(db, client_id, v.get("template_name"), guard)
            if reason:
                has_remaining = mark_ab_variant_blocked(ab_config, v["key"], reason)
                changed = True
                if not has_remaining:
                    current_trig.ab_test_config = copy.deepcopy(ab_config)
                    flag_modified(current_trig, "ab_test_config")
                    current_trig.status = "aborted"
                    current_trig.failure_reason = (
                        "🛡️ Disparo abortado automaticamente pela Proteção Utilidade: "
                        "todos os templates do Teste A/B foram pausados/bloqueados ou reclassificados para Marketing pela Meta."
                    )
                    db.commit()
                    return True
        if changed:
            current_trig.ab_test_config = copy.deepcopy(ab_config)
            flag_modified(current_trig, "ab_test_config")
            db.commit()
        return False

    # 3. Caso Disparo Simples
    reason = check_template_reclassified_to_marketing(db, client_id, template_name, guard)
    if reason:
        current_trig.status = "aborted"
        current_trig.failure_reason = reason
        db.commit()
        logger.error(f"🛑 [UTILITY_GUARD] Disparo #{current_trig.id} abortado antes do lote: {reason}")
        return True

    return False

