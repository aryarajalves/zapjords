"""
Onde cada etiqueta do cadastro único está configurada (somente configurações ativas)
e renomeação da etiqueta dentro dessas configurações.

Cada "uso" devolvido tem: place (tipo de lugar), title (qual item), field (qual campo)
e view (tela do frontend para abrir o lugar).
"""
import json
from typing import Callable, Dict, List

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from .helpers import label_key

ACTIVE_BULK_STATUSES = ("pending", "queued", "scheduled", "processing", "paused", "retrying")
ACTIVE_EMAIL_DISPATCH_STATUSES = ("scheduled", "pending", "processing", "draft")
WHATSAPP_LABEL_SETTINGS = {
    "WA_HUMAN_LABEL": "Etiqueta de atendimento humano",
    "WA_ROBO_LABEL": "Etiqueta de atendimento robô",
    "AUTO_REMOVE_WINDOW_LABELS": "Remover ao fechar a janela de 24h",
}
# Campos dos nós de funil que guardam etiqueta (por tipo de nó)
FUNNEL_NODE_FIELDS = {
    "labelNode": ("label", "remove_label"),
    "chatwoot_label": ("label", "remove_label"),
    "crmActionsNode": ("label", "remove_label", "tagName"),
    "crm_actions": ("label", "remove_label", "tagName"),
    "localSegmentNode": ("tagName",),
    "local_segment": ("tagName",),
    "conditionNode": ("tag", "tags"),
    "condition": ("tag", "tags"),
}
# Campos de texto que guardam VÁRIAS etiquetas separadas por vírgula (os demais textos guardam uma só)
MULTI_VALUE_TEXT_FIELDS = {"associated_tags", "internal_tags", "tags", "AUTO_REMOVE_WINDOW_LABELS"}
FUNNEL_NODE_NAMES = {
    "labelNode": "Etiqueta do Chat", "chatwoot_label": "Etiqueta do Chat",
    "crmActionsNode": "Ações do Chat/CRM", "crm_actions": "Ações do Chat/CRM",
    "localSegmentNode": "Segmentação Local", "local_segment": "Segmentação Local",
    "conditionNode": "Condição", "condition": "Condição",
}


# ---------------------------------------------------------------- valores ----

def _json_list(value):
    """Alguns registros antigos guardam a lista como texto JSON ('["a", "b"]')."""
    if isinstance(value, str) and value.strip().startswith("["):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else None
        except ValueError:
            return None
    return None


def _names(value) -> List[str]:
    """Lê lista JSON, texto 'a, b' ou texto único como lista de nomes."""
    if value is None:
        return []
    as_list = _json_list(value)
    if as_list is not None:
        return _names(as_list)
    if isinstance(value, (list, tuple)):
        out = []
        for v in value:
            out.extend(_names(v))
        return out
    if isinstance(value, dict):
        return _names(value.get("name") or value.get("label") or value.get("value"))
    if isinstance(value, str):
        return [p.strip() for p in value.split(",") if p.strip()]
    return []


def _has(value, key: str) -> bool:
    return any(label_key(n) == key for n in _names(value))


def _renamed(value, old_key: str, new_name: str):
    """Mesmo formato de entrada, com a etiqueta trocada. None se não mudou."""
    if not _has(value, old_key):
        return None
    as_list = _json_list(value)
    if as_list is not None:
        return json.dumps(_renamed(as_list, old_key, new_name), ensure_ascii=False)
    if isinstance(value, list):
        result, seen = [], set()
        for item in value:
            if isinstance(item, str) and label_key(item) == old_key:
                item = new_name
            elif isinstance(item, dict):
                item = dict(item)
                for k in ("name", "label", "value"):
                    if isinstance(item.get(k), str) and label_key(item[k]) == old_key:
                        item[k] = new_name
            marker = label_key(item) if isinstance(item, str) else id(item)
            if marker not in seen:
                seen.add(marker)
                result.append(item)
        return result
    if isinstance(value, str):
        parts = [new_name if label_key(p) == old_key else p.strip() for p in value.split(",") if p.strip()]
        deduped = []
        for p in parts:
            if label_key(p) not in {label_key(d) for d in deduped}:
                deduped.append(p)
        return ", ".join(deduped)
    return None


def _copied(value, old_key: str, new_name: str, multi_text: bool):
    """Mesmo formato, com `new_name` adicionada junto da antiga. None se não mudou
    (ou se o campo só aceita uma etiqueta)."""
    if not _has(value, old_key) or _has(value, label_key(new_name)):
        return None
    as_list = _json_list(value)
    if as_list is not None:
        return json.dumps(as_list + [new_name], ensure_ascii=False)
    if isinstance(value, list):
        return list(value) + [new_name]
    if isinstance(value, str) and multi_text:
        parts = [p.strip() for p in value.split(",") if p.strip()]
        return ", ".join(parts + [new_name])
    return None


def _transformed(value, old_key: str, new_name: str, mode: str, field: str):
    if mode == "copy":
        return _copied(value, old_key, new_name, field in MULTI_VALUE_TEXT_FIELDS)
    return _renamed(value, old_key, new_name)


# ------------------------------------------------------- lugares (fontes) ----

def _simple_sources(models):
    """(consulta, campos[(atributo, nome do campo)], título, lugar, tela)."""
    return [
        (
            lambda db, cid: db.query(models.WebhookEventMapping, models.WebhookIntegration)
            .join(models.WebhookIntegration, models.WebhookEventMapping.integration_id == models.WebhookIntegration.id)
            .filter(models.WebhookIntegration.client_id == cid, models.WebhookEventMapping.is_active.isnot(False))
            .all(),
            [("chatwoot_label", "Etiquetas na conversa"), ("internal_tags", "Etiquetas internas")],
            lambda pair: f"{pair[1].name} → {pair[0].event_type}",
            "Integração webhook", "integrations",
        ),
        (
            lambda db, cid: db.query(models.ScheduledTrigger).filter(
                models.ScheduledTrigger.client_id == cid,
                models.ScheduledTrigger.is_bulk.is_(True),
                models.ScheduledTrigger.status.in_(ACTIVE_BULK_STATUSES),
            ).all(),
            [("contact_labels", "Etiquetas aplicadas"), ("chatwoot_label", "Etiquetas na conversa"),
             ("stop_tags", "Etiqueta de parada"), ("exclusion_tags", "Exclusão"),
             ("dynamic_label_name", "Público por etiqueta")],
            lambda t: f"Disparo #{t.id}" + (f" ({t.template_name})" if t.template_name else ""),
            "Disparo em massa / agendado", "schedules",
        ),
        (
            lambda db, cid: db.query(models.RecurringTrigger).filter(
                models.RecurringTrigger.client_id == cid, models.RecurringTrigger.is_active.isnot(False)
            ).all(),
            [("tag", "Público por etiqueta"), ("exclusion_tags", "Exclusão"), ("contact_labels", "Etiquetas aplicadas")],
            lambda r: f"Recorrente #{r.id}" + (f" ({r.template_name})" if r.template_name else ""),
            "Disparo recorrente", "recurring_schedules",
        ),
        (
            lambda db, cid: db.query(models.ChatAutoTagRule).filter(
                models.ChatAutoTagRule.client_id == cid, models.ChatAutoTagRule.is_active.is_(True)
            ).all(),
            [("conversation_labels", "Etiquetas"), ("contact_tags", "Etiquetas")],
            lambda r: r.name,
            "Regra automática do Chat", "chat_conversations",
        ),
        (
            lambda db, cid: db.query(models.SalesPipeline).filter(models.SalesPipeline.client_id == cid).all(),
            [("associated_tags", "Etiquetas vinculadas")],
            lambda p: p.name,
            "Pipeline do CRM", "sales_kanban",
        ),
        (
            lambda db, cid: db.query(models.SalesPipelineStage).filter(models.SalesPipelineStage.client_id == cid).all(),
            [("contact_tag_trigger", "Etiqueta que move o lead")],
            lambda s: f"Coluna {s.name}",
            "Coluna do CRM", "sales_kanban",
        ),
        (
            lambda db, cid: db.query(models.EmailDispatch).filter(
                models.EmailDispatch.client_id == cid,
                models.EmailDispatch.status.in_(ACTIVE_EMAIL_DISPATCH_STATUSES),
            ).all(),
            [("tag_name", "Público por etiqueta")],
            lambda d: d.title or d.subject or f"Envio #{d.id}",
            "Disparo de e-mail", "email_marketing",
        ),
        (
            lambda db, cid: db.query(models.CapturePageConfig).filter(models.CapturePageConfig.client_id == cid).all(),
            [("tag_name", "Etiqueta aplicada no lead")],
            lambda c: c.slug or f"Página #{c.id}",
            "Página de captura", "capture_page",
        ),
        (
            lambda db, cid: db.query(models.CheckoutConfig).filter(models.CheckoutConfig.client_id == cid).all(),
            [("tag_name", "Etiqueta aplicada no lead")],
            lambda c: c.title or c.slug or f"Checkout #{c.id}",
            "Checkout / Presell", "pagina_captura",
        ),
    ]


def _funnel_nodes(steps):
    if isinstance(steps, dict):
        return steps.get("nodes") or []
    if isinstance(steps, list):
        return steps
    return []


def _walk_funnels(db, models, client_id, visitor: Callable):
    funnels = db.query(models.Funnel).filter(
        models.Funnel.client_id == client_id, models.Funnel.is_archived.isnot(True)
    ).all()
    for funnel in funnels:
        for node in _funnel_nodes(funnel.steps):
            if not isinstance(node, dict):
                continue
            ntype = node.get("type")
            data = node.get("data") if isinstance(node.get("data"), dict) else {}
            for field in FUNNEL_NODE_FIELDS.get(ntype, ()):
                if field in data:
                    visitor(funnel, node, data, field, FUNNEL_NODE_NAMES.get(ntype, ntype))


def _walk_email_funnels(db, models, client_id, visitor: Callable):
    funnels = db.query(models.EmailFunnel).filter(
        models.EmailFunnel.client_id == client_id, models.EmailFunnel.is_active.isnot(False)
    ).all()
    for ef in funnels:
        cfg = ef.trigger_config if isinstance(ef.trigger_config, dict) else {}
        if ef.trigger_type == "tag" and "tag" in cfg:
            visitor(ef, cfg, "tag", "Gatilho por etiqueta", "trigger_config")
        if ef.stop_tags:
            visitor(ef, ef, "stop_tags", "Etiqueta de parada", None)
        for step in ef.steps if isinstance(ef.steps, list) else []:
            if isinstance(step, dict) and step.get("type") == "tag_action" and "tag" in step:
                visitor(ef, step, "tag", "Passo que adiciona/remove etiqueta", "steps")


def _first(obj):
    """Consulta com duas entidades devolve Row (não é tuple no SQLAlchemy 2)."""
    return obj[0] if isinstance(obj, tuple) or hasattr(obj, "_mapping") else obj


# --------------------------------------------------------------- consulta ----

def collect_label_usages(db: Session, client_id: int) -> Dict[str, List[dict]]:
    """{chave_da_etiqueta: [uso, ...]} das configurações ativas do cliente."""
    import models

    usages: Dict[str, List[dict]] = {}

    def add(value, place, title, field, view):
        for name in _names(value):
            key = label_key(name)
            if not key:
                continue
            entry = {"place": place, "title": title, "field": field, "view": view}
            bucket = usages.setdefault(key, [])
            if entry not in bucket:
                bucket.append(entry)

    for query, fields, title_fn, place, view in _simple_sources(models):
        for obj in query(db, client_id):
            row = _first(obj)
            for attr, field_name in fields:
                add(getattr(row, attr, None), place, title_fn(obj), field_name, view)

    _walk_funnels(db, models, client_id, lambda f, node, data, field, node_name: add(
        data.get(field), "Funil", f.name, f"Nó {node_name}", "funnels"))
    _walk_email_funnels(db, models, client_id, lambda ef, holder, attr, field_name, _: add(
        holder.get(attr) if isinstance(holder, dict) else getattr(holder, attr), "Funil de e-mail",
        ef.name, field_name, "email_marketing"))

    settings = db.query(models.AppConfig).filter(
        models.AppConfig.client_id == client_id, models.AppConfig.key.in_(list(WHATSAPP_LABEL_SETTINGS))
    ).all()
    for cfg in settings:
        add(cfg.value, "Configurações do WhatsApp", WHATSAPP_LABEL_SETTINGS[cfg.key], "Configuração", "settings")

    return usages


def usages_for(db: Session, client_id: int, name: str) -> List[dict]:
    return collect_label_usages(db, client_id).get(label_key(name), [])


# -------------------------------------------------------------- renomear ----

def rename_label_in_configs(db: Session, client_id: int, old_name: str, new_name: str) -> int:
    """Troca a etiqueta nas configurações ativas. Retorna quantos campos mudaram. Sem commit."""
    return apply_label_in_configs(db, client_id, old_name, new_name, "rename")


def apply_label_in_configs(db: Session, client_id: int, old_name: str, new_name: str, mode: str = "rename") -> int:
    """
    Nas configurações ativas que usam `old_name`:
    - mode="rename": troca pela `new_name`;
    - mode="copy": adiciona `new_name` junto (só em campos que aceitam várias etiquetas).
    Retorna quantos campos mudaram. Sem commit.
    """
    import models

    old_key = label_key(old_name)
    if not old_key or not new_name or label_key(new_name) == old_key and (mode == "copy" or old_name == new_name):
        return 0
    changed = 0

    def set_attr(obj, attr, field=None):
        nonlocal changed
        new_value = _transformed(getattr(obj, attr, None), old_key, new_name, mode, field or attr)
        if new_value is not None:
            setattr(obj, attr, new_value)
            flag_modified(obj, attr)
            changed += 1

    for query, fields, _title, _place, _view in _simple_sources(models):
        for obj in query(db, client_id):
            row = _first(obj)
            for attr, _ in fields:
                set_attr(row, attr)

    # Funis: JSON alterado no lugar e marcado com flag_modified
    touched_funnels = {}

    def funnel_visitor(funnel, node, data, field, _name):
        nonlocal changed
        new_value = _transformed(data.get(field), old_key, new_name, mode, field)
        if new_value is not None:
            data[field] = new_value
            touched_funnels[funnel.id] = funnel
            changed += 1

    _walk_funnels(db, models, client_id, funnel_visitor)
    for f in touched_funnels.values():
        flag_modified(f, "steps")

    touched_email = {}

    def email_visitor(ef, holder, attr, _field, json_attr):
        nonlocal changed
        current = holder.get(attr) if isinstance(holder, dict) else getattr(holder, attr)
        new_value = _transformed(current, old_key, new_name, mode, attr)
        if new_value is None:
            return
        if isinstance(holder, dict):
            holder[attr] = new_value
            touched_email.setdefault(ef.id, (ef, set()))[1].add(json_attr)
        else:
            setattr(holder, attr, new_value)
            flag_modified(holder, attr)
        changed += 1

    _walk_email_funnels(db, models, client_id, email_visitor)
    for ef, attrs in touched_email.values():
        for attr in attrs:
            flag_modified(ef, attr)

    settings = db.query(models.AppConfig).filter(
        models.AppConfig.client_id == client_id, models.AppConfig.key.in_(list(WHATSAPP_LABEL_SETTINGS))
    ).all()
    for cfg in settings:
        set_attr(cfg, "value", cfg.key)

    return changed


def count_contacts_by_label(db: Session, client_id: int) -> Dict[str, int]:
    """Quantos contatos (WebhookLead) do cliente têm cada etiqueta."""
    import models

    from .helpers import parse_lead_tags

    counts: Dict[str, int] = {}
    rows = db.query(models.WebhookLead.tags).filter(
        models.WebhookLead.client_id == client_id, models.WebhookLead.tags.isnot(None)
    ).yield_per(2000)
    for (tags,) in rows:
        for key in {label_key(n) for n in parse_lead_tags(tags)}:
            if key:
                counts[key] = counts.get(key, 0) + 1
    return counts
