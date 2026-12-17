from core.logger import setup_logger
from models.auth import User
from models.trigger import HotLead
from services.hot_leads_service import (
    get_eligible_sellers,
    pick_seller_id,
    publish_hot_lead_event,
    serialize_hot_lead,
)
from ..logging import log_node_execution

logger = setup_logger("FunnelEngine.Nodes.HotLeads")


async def handle_hot_leads_node(db, trigger, node, contact_phone):
    current_node_id = node.get("id")
    data = node.get("data", {})

    alert_name = data.get("alertName", "Interesse")
    priority = data.get("priority", "Média")
    context_message = data.get("contextMessage", "")
    sellers_queue_type = data.get("sellersQueueType", "all")
    selected_seller_ids = data.get("selectedSellerIds", [])
    distribution_mode = data.get("distributionMode", "round_robin")

    log_node_execution(
        db, trigger, current_node_id, "processing",
        f"🔥 Processando alerta de Lead Quente (Categoria: {alert_name}, Prioridade: {priority})..."
    )

    try:
        # 1. Vendedores elegíveis e ativos do cliente (todos ou só os selecionados no nó)
        selected_ids = None
        if sellers_queue_type == "selected" and selected_seller_ids:
            try:
                selected_ids = [int(sid) for sid in selected_seller_ids]
            except Exception:
                selected_ids = []
        if selected_ids == []:
            users = []
        else:
            users = get_eligible_sellers(db, trigger.client_id, selected_ids)

        if not users:
            logger.warning(f"Nenhum vendedor ativo encontrado para o cliente {trigger.client_id}. O lead ficará sem atribuição.")
            log_node_execution(
                db, trigger, current_node_id, "processing",
                "⚠️ Nenhum vendedor ativo disponível para atribuição. O lead ficará sem vendedor associado."
            )

        assigned_user_id = pick_seller_id(
            db, trigger.client_id, trigger.funnel_id, current_node_id, users, distribution_mode
        )

        # 2. Criar e salvar o registro do Lead Quente
        hot_lead = HotLead(
            client_id=trigger.client_id,
            contact_name=trigger.contact_name or contact_phone,
            contact_phone=contact_phone,
            alert_name=alert_name,
            priority=priority,
            context_message=context_message,
            assigned_user_id=assigned_user_id
        )
        db.add(hot_lead)
        db.commit()
        db.refresh(hot_lead)

        log_node_execution(
            db, trigger, current_node_id, "completed",
            f"✅ Lead Quente registrado com sucesso! Atribuído ao vendedor ID: {assigned_user_id}."
        )

        # 3. Notificar o frontend (tempo real) via fanout de eventos → WebSocket da API
        assigned_user_name = None
        if assigned_user_id:
            assigned_user = db.query(User).filter(User.id == assigned_user_id).first()
            if assigned_user:
                assigned_user_name = assigned_user.full_name or assigned_user.email

        await publish_hot_lead_event("new_hot_lead", serialize_hot_lead(hot_lead, assigned_user_name))

        # Retorna default para continuar o fluxo pela porta de saída única
        return "default"

    except Exception as e:
        logger.error(f"Erro ao processar nó de Lead Quente {current_node_id}: {e}")
        db.rollback()
        log_node_execution(
            db, trigger, current_node_id, "failed",
            f"Erro interno ao processar lead quente: {str(e)}"
        )
        return "default"
