"""
Etiquetas dos contatos no modal de contatos de um disparo.

Usa o cadastro único de etiquetas (WebhookLead.tags, espelhado com as conversas)
casando telefone pelos últimos 8 dígitos, dentro do cliente.
"""
from typing import Dict, Iterable, List, Optional

from sqlalchemy.orm import Session

import models
from services.unified_labels.helpers import add_names, keys_of, label_key, parse_lead_tags, phone_suffix


class TagFilter:
    """Filtro de etiquetas: incluir (OU/E) e excluir, comparando nomes por label_key."""

    def __init__(self, tags=None, exclude_tags=None, tag_mode: Optional[str] = "OR"):
        self.include = keys_of(_clean_list(tags))
        self.exclude = keys_of(_clean_list(exclude_tags))
        self.mode = "AND" if str(tag_mode or "OR").upper() == "AND" else "OR"

    @property
    def active(self) -> bool:
        return bool(self.include or self.exclude)

    def matches(self, names: Iterable[str]) -> bool:
        keys = keys_of(names or [])
        if self.exclude and keys & self.exclude:
            return False
        if not self.include:
            return True
        if self.mode == "AND":
            return self.include.issubset(keys)
        return bool(keys & self.include)


def _clean_list(values) -> List[str]:
    # Chamadas diretas da rota (testes) podem passar o objeto Query do FastAPI
    if not isinstance(values, (list, tuple)):
        return []
    result = []
    for v in values:
        if isinstance(v, str):
            result.extend(part for part in v.split(",") if part.strip())
    return result


def load_client_tags_by_suffix(db: Session, client_id: int) -> Dict[str, List[str]]:
    """{sufixo do telefone: [etiquetas]} de todos os contatos etiquetados do cliente."""
    rows = db.query(models.WebhookLead.phone, models.WebhookLead.tags).filter(
        models.WebhookLead.client_id == client_id,
        models.WebhookLead.tags != None,  # noqa: E711
        models.WebhookLead.tags != "",
    ).all()
    result: Dict[str, List[str]] = {}
    for phone, tags in rows:
        suf = phone_suffix(phone)
        names = parse_lead_tags(tags)
        if suf and names:
            result[suf] = add_names(result.get(suf, []), names)
    return result


def tags_for_phone(tags_map: Dict[str, List[str]], phone, extra_raw: Optional[str] = None) -> List[str]:
    names = list(tags_map.get(phone_suffix(phone), []))
    if extra_raw:
        names = add_names(names, parse_lead_tags(extra_raw))
    return names


def count_tags(names_per_contact: Iterable[List[str]]) -> List[dict]:
    """Lista [{name, count}] das etiquetas presentes, ordenada pelo nome."""
    counts: Dict[str, dict] = {}
    for names in names_per_contact:
        for name in names or []:
            key = label_key(name)
            if not key:
                continue
            if key not in counts:
                counts[key] = {"name": name, "count": 0}
            counts[key]["count"] += 1
    return sorted(counts.values(), key=lambda item: label_key(item["name"]))
