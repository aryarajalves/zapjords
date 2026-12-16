import asyncio
from core.logger import setup_logger
from datetime import datetime, timezone
import models
from config_loader import get_setting
from .utils import apply_vars, get_next_node
from .logging import log_node_execution
from .nodes.message import handle_message_node
from .nodes.audio import handle_audio_node
from .nodes.media import handle_media_node
from .nodes.delay import handle_delay_node
from .nodes.date import handle_date_node
from .nodes.condition import handle_condition_node
from .nodes.template import handle_template_node
from .nodes.actions import handle_update_contact_node, handle_label_node, handle_randomizer_node, handle_link_funnel_node
from .nodes.http_request import handle_http_request_node
from .nodes.roulette import handle_roulette_node
from .nodes.local_segment import handle_local_segment_node
from .nodes.pixel import handle_pixel_node
from .nodes.business_hours import handle_business_hours_node
from .nodes.crm_actions import handle_crm_actions_node
from .nodes.hot_leads import handle_hot_leads_node
from .nodes.send_template import handle_send_template_node
from .nodes.check_window import handle_check_window_node
from .nodes.wait_event import handle_wait_event_node
from .nodes.input_data import handle_input_data_node
from .nodes.new_conversation import handle_new_conversation_node
from .nodes.kanban import handle_kanban_node
from .nodes.mcp_account import handle_mcp_account_node


logger = setup_logger("FunnelEngine.GraphExecutor")

async def execute_graph_funnel(trigger, graph_data, chatwoot, conversation_id, contact_phone, db, apply_vars_func, chatwoot_contact_id=None):
    current_node_id = trigger.current_node_id
    nodes = {str(n["id"]): n for n in graph_data.get("nodes", [])}
    edges = graph_data.get("edges", [])
    funnel = trigger.funnel
    
    if not current_node_id:
        # 1. Tentar encontrar nó do tipo 'start' ou marcado com isStart
        start_node = next((n for n in nodes.values() if n.get("type") == "start" or n.get("data", {}).get("isStart")), None)
        
        # 2. Fallback: Se não encontrou, pegar o primeiro nó que não seja um 'start' (pois se fosse start teria sido pego acima)
        # e que faça sentido começar (ex: mensagem, áudio, mídia)
        if not start_node and nodes:
            logger.warning(f"⚠️ [GRAPH] Nenhum nó de início (start) encontrado para o Funil {funnel.id}. Usando fallback para o primeiro nó disponível.")
            # Priorizar tipos de conteúdo e gatilhos de nova conversa
            priority_nodes = [n for n in nodes.values() if n.get("type") in ["newConversationNode", "new_conversation", "message", "messageNode", "audioNode", "mediaNode", "templateNode", "delayNode", "delay", "httpRequestNode", "http_request", "conditionNode", "condition", "businessHoursNode"]]
            if priority_nodes:
                start_node = priority_nodes[0]
            else:
                start_node = list(nodes.values())[0]
        
        if not start_node:
            logger.error(f"❌ [GRAPH] Falha crítica: Funil {funnel.id} não possui NENHUM nó configurado.")
            trigger.status = 'failed'
            trigger.failure_reason = "Funil sem nós configurados."
            db.commit()
            return
            
        current_node_id = start_node["id"]
        logger.info(f"🚀 [GRAPH] Iniciando execução pelo Nó: {current_node_id} (Tipo: {start_node.get('type')})")
    
    while current_node_id:
        try:
            db.expire(trigger)
            db.refresh(trigger)
        except Exception:
            pass
        if trigger.status == 'cancelled':
            logger.info(f"🛑 [GRAPH] Disparo {trigger.id} cancelado externamente. Interrompendo execução.")
            return

        node = nodes.get(current_node_id)
        if not node: 
            logger.warning(f"⚠️ [GRAPH] Nó {current_node_id} não encontrado no dicionário de nós.")
            break
            
        node_type = node.get("type")
        logger.info(f"📍 [GRAPH] Processando Nó: {current_node_id} (Tipo: {node_type})")
        source_handle = None 
        
        try:
            # Orquestração de Handlers
            if node_type == "start": pass
            elif node_type in ["message", "messageNode"]:
                res = await handle_message_node(db, trigger, node, chatwoot, conversation_id, contact_phone, apply_vars_func, funnel)
                if isinstance(res, dict): conversation_id = res.get("conversation_id", conversation_id)
                if res == "stop":
                    logger.info(f"🛑 [GRAPH] Nó {current_node_id} solicitou interrupção.")
                    return
                elif res == "abort":
                    logger.warning(f"❌ [GRAPH] Nó {current_node_id} abortado.")
                    log_node_execution(db, trigger, current_node_id, "failed", f"Nó {node_type} ({current_node_id}) falhou durante a execução.")
                    return
            elif node_type == "audioNode":
                res = await handle_audio_node(db, trigger, node, chatwoot, conversation_id, contact_phone, apply_vars_func, funnel)
                if isinstance(res, dict): conversation_id = res.get("conversation_id", conversation_id)
                if res == "stop":
                    logger.info(f"🛑 [GRAPH] Nó {current_node_id} solicitou interrupção.")
                    return
                elif res == "abort":
                    logger.warning(f"❌ [GRAPH] Nó {current_node_id} abortado.")
                    log_node_execution(db, trigger, current_node_id, "failed", f"Nó {node_type} ({current_node_id}) falhou durante a execução.")
                    return
            elif node_type in ["media", "mediaNode"]:
                res = await handle_media_node(db, trigger, node, chatwoot, conversation_id, contact_phone, apply_vars_func, funnel, chatwoot_contact_id)
                if isinstance(res, dict): conversation_id = res.get("conversation_id", conversation_id)
                if res == "stop":
                    logger.info(f"🛑 [GRAPH] Nó {current_node_id} solicitou interrupção.")
                    return
                elif res == "abort":
                    logger.warning(f"❌ [GRAPH] Nó {current_node_id} abortado.")
                    log_node_execution(db, trigger, current_node_id, "failed", f"Nó {node_type} ({current_node_id}) falhou durante a execução.")
                    return
            elif node_type in ["delay", "delayNode"]:
                res = await handle_delay_node(db, trigger, node, edges, funnel)
                if res == "stop": 
                    logger.info(f"🛑 [GRAPH] Nó {current_node_id} (Delay) interrompeu a execução.")
                    return
                if res == "break": 
                    logger.info(f"⏸️ [GRAPH] Nó {current_node_id} (Delay) pausou a execução (Scheduled).")
                    break
                source_handle = res
            elif node_type in ["date", "dateNode"]:
                res = await handle_date_node(db, trigger, node, edges, funnel)
                if res == "stop": 
                    logger.info(f"🛑 [GRAPH] Nó {current_node_id} (Date) interrompeu a execução.")
                    return
                if res == "break": 
                    logger.info(f"⏸️ [GRAPH] Nó {current_node_id} (Date) pausou a execução (Scheduled).")
                    break
                source_handle = res
            elif node_type in ["condition", "conditionNode"]:
                res = await handle_condition_node(db, trigger, node, chatwoot, contact_phone, edges, conversation_id)
                if res == "stop": return
                if res == "break": break
                if res == "abort":
                    logger.warning(f"❌ [GRAPH] Nó {current_node_id} abortado.")
                    log_node_execution(db, trigger, current_node_id, "failed", f"Nó {node_type} ({current_node_id}) falhou durante a execução.")
                    return
                source_handle = res
            elif node_type in ["template", "templateNode"]:
                res = await handle_template_node(db, trigger, node, chatwoot, conversation_id, contact_phone, apply_vars_func, chatwoot_contact_id)
                if isinstance(res, dict): conversation_id = res.get("conversation_id", conversation_id)
                if res == "stop": return
                if res == "abort":
                    logger.warning(f"❌ [GRAPH] Nó {current_node_id} abortado.")
                    log_node_execution(db, trigger, current_node_id, "failed", f"Nó {node_type} ({current_node_id}) falhou durante a execução.")
                    return
            elif node_type in ["update_contact", "updateContactNode"]:
                await handle_update_contact_node(db, trigger, node, chatwoot, contact_phone, apply_vars_func)
            elif node_type in ["chatwoot_label", "labelNode"]:
                await handle_label_node(db, trigger, node, chatwoot, contact_phone, conversation_id)
            elif node_type in ["randomizer", "randomizerNode"]:
                source_handle = await handle_randomizer_node(db, trigger, node)
            elif node_type in ["link_funnel", "linkFunnelNode"]:
                await handle_link_funnel_node(db, trigger, node, contact_phone, conversation_id)
            elif node_type in ["httpRequestNode", "http_request"]:
                source_handle = await handle_http_request_node(db, trigger, node, apply_vars_func)
            elif node_type in ["rouletteNode", "roulette"]:
                source_handle = await handle_roulette_node(db, trigger, node, contact_phone)
            elif node_type in ["localSegmentNode", "local_segment"]:
                source_handle = await handle_local_segment_node(db, trigger, node, contact_phone)
            elif node_type in ["pixelNode", "pixel"]:
                source_handle = await handle_pixel_node(db, trigger, node, contact_phone)
            elif node_type in ["crmActionsNode", "crm_actions"]:
                source_handle = await handle_crm_actions_node(db, trigger, node, chatwoot, contact_phone, conversation_id, apply_vars_func)
            elif node_type in ["businessHoursNode", "business_hours"]:
                res = await handle_business_hours_node(db, trigger, node, edges, funnel)
                if res == "break":
                    logger.info(f"⏸️ [GRAPH] Nó {current_node_id} (Business Hours) pausou a execução (Scheduled).")
                    break
                source_handle = res
            elif node_type in ["hotLeadsNode", "hot_leads"]:
                source_handle = await handle_hot_leads_node(db, trigger, node, contact_phone)
            elif node_type in ["sendTemplateNode", "send_template"]:
                res = await handle_send_template_node(db, trigger, node, chatwoot, contact_phone, apply_vars_func)
                if res == "stop": 
                    logger.info(f"⏸️ [GRAPH] Nó {current_node_id} (Template) pausou a execução (Suspended).")
                    return
                source_handle = res
            elif node_type in ["checkWindowNode", "check_window"]:
                source_handle = await handle_check_window_node(db, trigger, node, chatwoot, contact_phone, conversation_id)
            elif node_type in ["waitEventNode", "wait_event"]:
                res = await handle_wait_event_node(db, trigger, node, chatwoot, contact_phone)
                if res == "stop":
                    logger.info(f"⏸️ [GRAPH] Nó {current_node_id} (WaitEvent) pausou a execução (Suspended).")
                    return
                source_handle = res
            elif node_type in ["inputDataNode", "input_data"]:
                res = await handle_input_data_node(db, trigger, node, chatwoot, conversation_id, contact_phone, apply_vars_func, funnel)
                if isinstance(res, dict): conversation_id = res.get("conversation_id", conversation_id)
                if res == "stop":
                    logger.info(f"⏸️ [GRAPH] Nó {current_node_id} (InputData) pausou a execução (Suspended).")
                    return
                elif res == "abort":
                    logger.warning(f"❌ [GRAPH] Nó {current_node_id} abortado.")
                    log_node_execution(db, trigger, current_node_id, "failed", f"Nó {node_type} ({current_node_id}) falhou durante a execução.")
                    return
                source_handle = res
            elif node_type in ["newConversationNode", "new_conversation"]:
                source_handle = await handle_new_conversation_node(db, trigger, node, contact_phone, conversation_id)
            elif node_type in ["kanbanNode", "kanban_node", "salesKanbanNode"]:
                source_handle = await handle_kanban_node(db, trigger, node, contact_phone, apply_vars_func)
            elif node_type in ["communityAccountNode", "community_account", "bussolaAccountNode", "bussola_account"]:
                source_handle = await handle_mcp_account_node(db, trigger, node, apply_vars_func)
            elif node_type in ["folderNode", "folder", "groupNode", "group"]:
                logger.info(f"📁 [GRAPH] Nó {current_node_id} ({node_type}) é organizador visual. Prosseguindo.")
                source_handle = "default"
        except Exception as node_err:
            logger.error(f"❌ [GRAPH] Erro ao executar Nó {current_node_id} (Tipo: {node_type}): {node_err}")
            log_node_execution(db, trigger, current_node_id, "failed", f"Erro no nó {node_type}: {node_err}")
            trigger.status = 'failed'
            trigger.failure_reason = f"Erro no nó {node_type}: {node_err}"
            db.commit()
            raise node_err

        next_node_id = get_next_node(current_node_id, edges, source_handle)
        if not next_node_id and source_handle == "exists":
            # Nós de criar conta salvos antes da saída "Já existe" seguem por Sucesso
            next_node_id = get_next_node(current_node_id, edges, "success")
        if not next_node_id and source_handle in ["default", "approach", "past"]:
            # Fallbacks robustos para portas do DelayNode
            next_node_id = get_next_node(current_node_id, edges, "default")
            if not next_node_id:
                next_node_id = get_next_node(current_node_id, edges, None)
                
        if next_node_id:
            logger.info(f"➡️ [GRAPH] Avançando do Nó {current_node_id} para {next_node_id}")
            current_node_id = next_node_id
            try:
                db.expire(trigger)
            except Exception:
                pass
            trigger.current_node_id = current_node_id
            db.commit()
        else: 
            logger.info(f"🔚 [GRAPH] Fim do caminho alcançado no Nó {current_node_id}")
            break

    try:
        db.expire(trigger)
    except Exception:
        pass
    trigger.status = 'completed'
    client_name = get_setting("CLIENT_NAME", "ZAPVOICE", client_id=trigger.client_id)
    log_node_execution(db, trigger, "FINISH", "completed", f"{client_name}: Funil concluído com sucesso.")
    try:
        db.expire(trigger)
    except Exception:
        pass
    db.commit()
