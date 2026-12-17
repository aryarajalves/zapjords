"""
Filtro (busca) e ordenação dos cards do Kanban de Vendas, aplicados direto no SQL
para funcionar com a paginação por coluna (o card ainda não carregado também é achado).
"""
from typing import Optional, List

from sqlalchemy import or_, func, case

from models.crm import SalesDeal

SORT_OPTIONS = ("recent", "oldest", "name_asc", "name_desc", "value_desc")
DEFAULT_SORT = "recent"

_NUMERIC_START_CHARS = list("0123456789+(")


def normalize_sort(sort: Optional[str]) -> str:
    """Retorna uma ordenação válida (padrão: mais recente na etapa)."""
    value = sort.strip().lower() if isinstance(sort, str) else ""
    return value if value in SORT_OPTIONS else DEFAULT_SORT


def normalize_search(search: Optional[str]) -> str:
    """Limpa o termo de busca (limite de 100 caracteres)."""
    return search.strip()[:100] if isinstance(search, str) else ""


def build_search_filter(search: Optional[str]):
    """
    Condição SQL de busca por nome, e-mail, título ou telefone (só dígitos).
    Retorna None quando não há termo.
    """
    term = normalize_search(search)
    if not term:
        return None

    term_lower = term.lower()
    conditions = [
        func.lower(SalesDeal.contact_name).contains(term_lower, autoescape=True),
        func.lower(SalesDeal.contact_email).contains(term_lower, autoescape=True),
        func.lower(SalesDeal.title).contains(term_lower, autoescape=True),
    ]
    digits = "".join(ch for ch in term if ch.isdigit())
    if len(digits) >= 3:
        conditions.append(SalesDeal.contact_phone.contains(digits, autoescape=True))
    return or_(*conditions)


def _missing_name_flag():
    """1 quando o card não tem nome de verdade (vazio, 'Sem Nome' ou só número); 0 caso contrário."""
    trimmed = func.trim(func.coalesce(SalesDeal.contact_name, ""))
    return case(
        (trimmed == "", 1),
        (func.lower(trimmed) == "sem nome", 1),
        (trimmed == SalesDeal.contact_phone, 1),
        (func.substr(trimmed, 1, 1).in_(_NUMERIC_START_CHARS), 1),
        else_=0,
    )


def build_order_by(sort: Optional[str]) -> List:
    """Cláusulas ORDER BY determinísticas (sempre terminam no id) para a ordenação escolhida."""
    sort_key = normalize_sort(sort)
    entered = func.coalesce(SalesDeal.stage_entered_at, SalesDeal.updated_at, SalesDeal.created_at)
    name_key = func.lower(func.trim(func.coalesce(SalesDeal.contact_name, "")))

    if sort_key == "oldest":
        return [entered.asc(), SalesDeal.id.asc()]
    if sort_key == "name_asc":
        return [_missing_name_flag().asc(), name_key.asc(), SalesDeal.id.asc()]
    if sort_key == "name_desc":
        return [_missing_name_flag().asc(), name_key.desc(), SalesDeal.id.desc()]
    if sort_key == "value_desc":
        return [func.coalesce(SalesDeal.value, 0.0).desc(), entered.desc(), SalesDeal.id.desc()]
    return [entered.desc(), SalesDeal.id.desc()]
