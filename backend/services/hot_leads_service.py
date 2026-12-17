"""Serviço compartilhado de Leads Quentes.

Usado pelo nó "Leads Quentes" do funil e pela ação manual "Marcar como Lead Quente"
do menu da conversa no Atendimento: escolha de vendedor, serialização e evento em tempo real.
"""
import random
import re
from typing import Optional

import models
from core.logger import logger
from models.auth import User
from models.trigger import HotLead, RoundRobinState

VALID_PRIORITIES = ("Alta", "Média", "Baixa")

# Chave do rodízio para marcações manuais (não há funil/nó de origem)
MANUAL_FUNNEL_ID = 0
MANUAL_NODE_ID = "manual_chat"


def normalize_phone(phone: Optional[str]) -> str:
    return re.sub(r"\D", "", phone or "")


def get_eligible_sellers(db, client_id: int, selected_ids=None):
    conditions = [
        models.Client.id == client_id,
        User.role == "vendedor",
        User.is_active == True,  # noqa: E712
    ]
    if selected_ids:
        conditions.append(User.id.in_(selected_ids))
    return db.query(User).join(User.accessible_clients).filter(*conditions).all()


def pick_seller_id(db, client_id: int, funnel_id: int, node_id: str, users, distribution_mode: str = "round_robin"):
    """Escolhe o vendedor por rodízio sequencial ponderado (padrão) ou sorteio ponderado."""
    if not users:
        return None

    if distribution_mode == "random":
        weights = [max(1, u.seller_weight or 1) for u in users]
        chosen = random.choices(users, weights=weights, k=1)[0]
        logger.info(f"Distribuição Aleatória Ponderada: Lead atribuído ao vendedor ID {chosen.id} (Peso: {chosen.seller_weight})")
        return chosen.id

    weighted_cycle = []
    for user in sorted(users, key=lambda x: x.id):
        weighted_cycle.extend([user.id] * max(1, user.seller_weight or 1))

    state = db.query(RoundRobinState).filter(
        RoundRobinState.client_id == client_id,
        RoundRobinState.funnel_id == funnel_id,
        RoundRobinState.node_id == node_id,
    ).first()

    if not state:
        assigned = weighted_cycle[0]
        db.add(RoundRobinState(client_id=client_id, funnel_id=funnel_id, node_id=node_id, last_path_id=f"0:{assigned}"))
        return assigned

    try:
        last_saved = state.last_path_id
        if last_saved and ":" in last_saved:
            last_index = int(last_saved.split(":")[0])
        else:
            # Compatibilidade com estado antigo (apenas o ID do vendedor)
            last_id = int(last_saved) if last_saved else -1
            last_index = weighted_cycle.index(last_id) if last_id in weighted_cycle else -1
        next_index = (last_index + 1) % len(weighted_cycle)
        assigned = weighted_cycle[next_index]
        state.last_path_id = f"{next_index}:{assigned}"
    except Exception as robin_err:
        logger.error(f"Erro ao recuperar estado do Round Robin ponderado (cliente {client_id}, nó {node_id}): {robin_err}")
        assigned = weighted_cycle[0]
        state.last_path_id = f"0:{assigned}"
    return assigned


def serialize_hot_lead(lead: HotLead, assigned_user_name: Optional[str] = None) -> dict:
    if assigned_user_name is None and getattr(lead, "assigned_user", None):
        assigned_user_name = lead.assigned_user.full_name or lead.assigned_user.email
    return {
        "id": lead.id,
        "client_id": lead.client_id,
        "contact_name": lead.contact_name,
        "contact_phone": lead.contact_phone,
        "alert_name": lead.alert_name,
        "priority": lead.priority,
        "context_message": lead.context_message,
        "assigned_user_id": lead.assigned_user_id,
        "assigned_user_name": assigned_user_name,
        "created_at": lead.created_at.isoformat() if lead.created_at else None,
        "updated_at": lead.updated_at.isoformat() if getattr(lead, "updated_at", None) else None,
    }


async def publish_hot_lead_event(event: str, data: dict):
    """Publica no fanout de eventos; a API repassa via WebSocket só para o client_id do lead.

    Funciona tanto na API quanto no worker (o worker não tem conexões WebSocket próprias).
    """
    try:
        from rabbitmq_client import rabbitmq
        await rabbitmq.publish_event(event, data)
    except Exception as e:
        logger.error(f"Erro ao publicar evento {event} do lead quente {data.get('id')} (cliente {data.get('client_id')}): {e}")
