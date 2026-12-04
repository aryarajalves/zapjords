"""
Consulta consolidada de um contato pelo telefone (ferramenta consultar_contato_por_telefone).

Reaproveita os serviços existentes:
  - services/blocked_contacts_service.is_contact_blocked (bloqueio por sufixo, com projeto)
  - services/window_manager.is_window_open_strict (janela de 24h, só cache local, sem efeitos)
  - RestingContact com a mesma regra de irmãos de projeto usada em routers/resting.py
"""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

import models
from core.utils import robust_extract_labels
from services.blocked_contacts_service import is_contact_blocked, get_client_and_sibling_ids
from services.window_manager import is_window_open_strict


def _somente_digitos(valor: Optional[str]) -> str:
    return "".join(filter(str.isdigit, str(valor or "")))


def _iso(valor) -> Optional[str]:
    return valor.isoformat() if valor else None


def _buscar_lead(db: Session, client_id: int, digitos: str):
    """Busca o contato (WebhookLead) do cliente ou do projeto pelo telefone/sufixo."""
    sufixo = digitos[-8:]
    cliente = db.query(models.Client).filter(models.Client.id == client_id).first()
    projeto_id = cliente.project_id if cliente else None
    query = db.query(models.WebhookLead)
    if projeto_id:
        query = query.filter(models.WebhookLead.project_id == projeto_id)
    else:
        query = query.filter(models.WebhookLead.client_id == client_id)
    return query.filter(
        or_(models.WebhookLead.phone == digitos, models.WebhookLead.phone.like(f"%{sufixo}"))
    ).order_by(desc(models.WebhookLead.updated_at), desc(models.WebhookLead.id)).first()


def _buscar_repouso(db: Session, client_id: int, sufixo: str):
    """Repouso ativo (não expirado) do contato no cliente ou em clientes do mesmo projeto."""
    agora = datetime.now(timezone.utc).replace(tzinfo=None)
    ids = get_client_and_sibling_ids(db, client_id)
    return db.query(models.RestingContact).filter(
        models.RestingContact.client_id.in_(ids),
        models.RestingContact.phone.like(f"%{sufixo}"),
        models.RestingContact.expires_at > agora,
    ).order_by(desc(models.RestingContact.expires_at)).first()


async def consultar_contato(db: Session, client_id: int, telefone: str) -> dict:
    """Monta o retrato do contato: dados, etiquetas, bloqueio, repouso e janela de 24h."""
    digitos = _somente_digitos(telefone)
    if len(digitos) < 8:
        raise ValueError("Telefone inválido: informe ao menos 8 dígitos (com DDI/DDD de preferência).")
    sufixo = digitos[-8:]

    lead = _buscar_lead(db, client_id, digitos)
    conversa = db.query(models.ChatConversation).filter(
        models.ChatConversation.client_id == client_id,
        or_(models.ChatConversation.phone == digitos, models.ChatConversation.phone.like(f"%{sufixo}")),
    ).order_by(desc(models.ChatConversation.last_message_at)).first()

    repouso = _buscar_repouso(db, client_id, sufixo)
    telefone_ref = (lead.phone if lead and lead.phone else None) or (conversa.phone if conversa else None) or digitos

    janela_aberta = await is_window_open_strict(client_id, telefone_ref, None, db, chatwoot=None)
    janela = db.query(models.ContactWindow).filter(
        models.ContactWindow.client_id == client_id,
        models.ContactWindow.phone == _somente_digitos(telefone_ref),
    ).order_by(desc(models.ContactWindow.last_interaction_at)).first()

    etiquetas_contato = robust_extract_labels(lead.tags) if lead else []
    etiquetas_chat = robust_extract_labels(conversa.labels) if conversa else []

    return {
        "telefone_consultado": digitos,
        "encontrado": bool(lead or conversa),
        "contato": {
            "id": lead.id,
            "nome": lead.name,
            "telefone": lead.phone,
            "email": lead.email,
            "instagram": lead.instagram,
            "ultimo_evento": lead.last_event_type,
            "ultimo_evento_em": _iso(lead.last_event_at),
            "produto": lead.product_name,
            "plataforma": lead.platform,
            "total_eventos": lead.total_events,
            "ultimo_template": lead.last_template_name,
            "ultimo_template_em": _iso(lead.last_template_dispatched_at),
            "variaveis": lead.variables or {},
        } if lead else None,
        "etiquetas": etiquetas_contato,
        "conversa": {
            "id": conversa.id,
            "nome": conversa.contact_name,
            "status": conversa.status,
            "etiquetas_chat": etiquetas_chat,
            "ultima_mensagem_em": _iso(conversa.last_message_at),
            "ultima_mensagem_do_contato_em": _iso(conversa.last_contact_message_at),
        } if conversa else None,
        "bloqueado": is_contact_blocked(db, client_id, telefone_ref),
        "em_repouso": repouso is not None,
        "repouso_ate": _iso(repouso.expires_at) if repouso else None,
        "repouso_motivo": repouso.reason if repouso else None,
        "janela_24h_aberta": bool(janela_aberta),
        "ultima_interacao_janela_em": _iso(janela.last_interaction_at) if janela else None,
    }
