"""
Funções puras do cadastro único de etiquetas (contato + conversa).

Regra: duas etiquetas são a mesma quando o nome bate ignorando maiúsculas,
acentos e espaços repetidos ("Cliente VIP" == "cliente vip" == "Clíente  VIP").
"""
import re
import unicodedata
from typing import Iterable, List, Optional, Set

DEFAULT_LABEL_COLOR = "#3B82F6"
UNIFIED_MARKER_KEY = "LABELS_UNIFIED_AT"


def label_key(name: Optional[str]) -> str:
    """Chave de comparação: sem acento, minúscula e com espaços normalizados."""
    if not name or not isinstance(name, str):
        return ""
    decomposed = unicodedata.normalize("NFKD", name)
    no_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", no_accents).strip().lower()


def parse_lead_tags(raw: Optional[str]) -> List[str]:
    """Converte o texto 'a, b, c' do contato em lista limpa (sem duplicadas)."""
    if not raw or not isinstance(raw, str):
        return []
    return dedupe_names(raw.split(","))


def join_lead_tags(names: Iterable[str]) -> Optional[str]:
    """Converte a lista de volta para o formato texto usado em WebhookLead.tags."""
    clean = dedupe_names(names)
    return ", ".join(clean) if clean else None


def clean_conversation_labels(raw) -> List[str]:
    """Normaliza o JSON de ChatConversation.labels para lista de nomes."""
    if not isinstance(raw, list):
        return []
    return dedupe_names(item for item in raw if isinstance(item, str))


def dedupe_names(names: Iterable[str]) -> List[str]:
    result: List[str] = []
    seen: Set[str] = set()
    for name in names:
        if not isinstance(name, str):
            continue
        clean = re.sub(r"\s+", " ", name).strip()
        key = label_key(clean)
        if key and key not in seen:
            seen.add(key)
            result.append(clean)
    return result


def keys_of(names: Iterable[str]) -> Set[str]:
    return {label_key(n) for n in names if label_key(n)}


def add_names(base: List[str], extra: Iterable[str]) -> List[str]:
    """Acrescenta ao final só os nomes que ainda não existem (por chave)."""
    result = list(base)
    present = keys_of(result)
    for name in extra:
        key = label_key(name)
        if key and key not in present:
            present.add(key)
            result.append(name.strip())
    return result


def remove_keys(base: List[str], keys_to_remove: Set[str]) -> List[str]:
    return [n for n in base if label_key(n) not in keys_to_remove]


def phone_suffix(phone: Optional[str]) -> str:
    """Últimos 8 dígitos do telefone (mesmo critério usado no resto do sistema)."""
    digits = re.sub(r"\D", "", str(phone or ""))
    return digits[-8:] if len(digits) >= 8 else ""


def merge_mapping_labels(chatwoot_label, internal_tags) -> List[str]:
    """
    Junta os dois campos antigos do gatilho de integração ("Etiquetas na conversa"
    e "Etiquetas internas") numa lista só, sem repetidas. Aceita dado legado em
    qualquer formato (lista, JSON em texto, 'a, b' ou None) sem levantar erro.
    """
    from core.utils import robust_extract_labels

    names: List[str] = []
    for raw in (chatwoot_label, internal_tags):
        try:
            names.extend(robust_extract_labels(raw))
        except Exception:
            continue
    return dedupe_names(names)


def mapping_labels(mapping) -> List[str]:
    """Etiquetas configuradas num mapeamento de webhook (campo unificado + legado)."""
    if mapping is None:
        return []
    return merge_mapping_labels(getattr(mapping, "chatwoot_label", None), getattr(mapping, "internal_tags", None))
