"""Busca de contatos/conversas do mesmo telefone (últimos 8 dígitos) dentro do cliente."""
from typing import Dict, Iterable, List

from sqlalchemy import or_
from sqlalchemy.orm import Session

from .helpers import phone_suffix

# Até este número de telefones usamos LIKE direto; acima disso lemos (id, phone)
# do cliente uma vez e filtramos em memória para não montar consultas gigantes.
_LIKE_LIMIT = 40
_ID_CHUNK = 500


def find_by_suffix(db: Session, model, client_id: int, suffixes: Iterable[str]) -> Dict[str, List]:
    """Retorna {sufixo: [objetos]} de `model` (WebhookLead ou ChatConversation) do cliente."""
    wanted = {s for s in suffixes if s}
    result: Dict[str, List] = {}
    if not wanted:
        return result

    if len(wanted) <= _LIKE_LIMIT:
        objs = db.query(model).filter(
            model.client_id == client_id,
            or_(*[model.phone.like(f"%{s}") for s in wanted]),
        ).all()
    else:
        id_rows = db.query(model.id, model.phone).filter(model.client_id == client_id).all()
        ids = [row_id for row_id, phone in id_rows if phone_suffix(phone) in wanted]
        objs = []
        for i in range(0, len(ids), _ID_CHUNK):
            objs.extend(db.query(model).filter(model.id.in_(ids[i:i + _ID_CHUNK])).all())

    for obj in objs:
        suf = phone_suffix(obj.phone)
        if suf in wanted:
            result.setdefault(suf, []).append(obj)
    return result
