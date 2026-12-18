import zoneinfo
from core.logger import setup_logger
import json
import httpx
from datetime import datetime, timezone, timedelta
from ..utils import normalize_text, get_next_node
from ..logging import log_node_execution
from config_loader import get_setting

logger = setup_logger("FunnelEngine.Nodes.Condition")

async def handle_condition_node(db, trigger, node, chatwoot, contact_phone, edges, conversation_id=None):
    data = node.get("data", {})
    current_node_id = node["id"]
    condition_type = data.get("conditionType", "text")
    source_handle = 'no'
    
    if condition_type == "tag":
        raw_tags = data.get("tags")
        if not raw_tags and data.get("tag"):
            raw_tags = [data.get("tag")]
        elif isinstance(raw_tags, str):
            raw_tags = [raw_tags]
        elif not isinstance(raw_tags, list):
            raw_tags = []

        required_tags = [normalize_text(t) for t in raw_tags if t and str(t).strip()]
        tag_operator = data.get("tagOperator", data.get("tagMatchMode", "any"))

        if not required_tags:
            source_handle = 'no'
        else:
            clean_phone = ''.join(filter(str.isdigit, str(contact_phone or '')))
            suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
            client_id = getattr(trigger, "client_id", None)
            contact_all_tags = set()

            # 1. Prioridade: Coletar etiquetas da conversa do Chat Local do ZapVoice (ChatConversation)
            if client_id and suffix:
                import models
                chat_convo = db.query(models.ChatConversation).filter(
                    models.ChatConversation.client_id == client_id,
                    models.ChatConversation.phone.like(f"%{suffix}")
                ).first()
                if chat_convo and chat_convo.labels and isinstance(chat_convo.labels, list):
                    for t in chat_convo.labels:
                        if isinstance(t, str):
                            contact_all_tags.add(normalize_text(t))

            # 2. Fallback: Coletar etiquetas do lead no ZapVoice (WebhookLead.tags)
            if client_id and suffix:
                import models
                lead = db.query(models.WebhookLead).filter(
                    models.WebhookLead.client_id == client_id,
                    models.WebhookLead.phone.like(f"%{suffix}")
                ).first()
                if lead and lead.tags:
                    for t in lead.tags.split(','):
                        if t.strip():
                            contact_all_tags.add(normalize_text(t.strip()))

            # Avaliar de acordo com o operador lógico (all = E, any = OU)
            if tag_operator == "all":
                matched = all(req_tag in contact_all_tags for req_tag in required_tags)
            else:
                matched = any(req_tag in contact_all_tags for req_tag in required_tags)

            if matched:
                logger.info(f"✅ [CONDITION_TAG] Validação de etiquetas atendida (Operador: {tag_operator}, Exigidas: {required_tags}) para {contact_phone}.")
                source_handle = 'yes'
            else:
                logger.info(f"ℹ️ [CONDITION_TAG] Validação de etiquetas NÃO atendida (Operador: {tag_operator}, Exigidas: {required_tags}) para {contact_phone}.")

    elif condition_type == "datetime_range":
        tz = zoneinfo.ZoneInfo('America/Sao_Paulo')
        now_dt = datetime.now(tz)
        start_str, end_str = data.get("startDateTime"), data.get("endDateTime")
        
        if start_str and end_str:
            start_dt = datetime.fromisoformat(start_str).replace(tzinfo=tz)
            end_dt = datetime.fromisoformat(end_str).replace(tzinfo=tz)
            
            try:
                near_end_val = int(data.get("nearEndValue", 30))
            except (ValueError, TypeError):
                near_end_val = 30
            near_end_unit = data.get("nearEndUnit", "minutes")
            
            if near_end_unit == "hours":
                near_delta = timedelta(hours=near_end_val)
            else:
                near_delta = timedelta(minutes=near_end_val)
            
            approach_dt = end_dt - near_delta
            if approach_dt < start_dt:
                approach_dt = start_dt
            
            if now_dt < start_dt:
                result = 'before'
            elif now_dt > end_dt:
                result = 'after'
            elif near_end_val > 0 and now_dt >= approach_dt:
                result = 'approach'
            else:
                result = 'between'
            
            action = data.get(f"{result}Action", "follow")
            if action == "stop":
                log_node_execution(
                    db, trigger, current_node_id, "completed",
                    f"Condição de data/hora ({result}): Fluxo encerrado conforme configurado."
                )
                return "break"
            elif action == "wait":
                wait_until = start_dt if result == "before" else (end_dt if result in ["between", "approach"] else None)
                next_h = "between" if result == "before" else ("after" if result in ["between", "approach"] else None)
                if wait_until:
                    next_node_id = get_next_node(current_node_id, edges, next_h)
                    if next_node_id:
                        trigger.status = 'queued'
                        trigger.scheduled_time = wait_until.astimezone(timezone.utc)
                        trigger.current_node_id = next_node_id
                        db.commit()
                        wait_until_br = wait_until.astimezone(tz)
                        label_action = "início" if result == "before" else "fim"
                        log_node_execution(
                            db, trigger, current_node_id, "waiting", 
                            f"Aguardando {label_action} até {wait_until_br.strftime('%d/%m/%Y às %H:%M')}", 
                            {"target_time": wait_until.isoformat()}
                        )
                        logger.info(f"⏳ [CONDITION_DATE] Lead pausado no Nó {current_node_id}. Aguardando {label_action} até {wait_until_br.strftime('%d/%m/%Y %H:%M:%S')}. Próximo nó: {next_node_id} (via '{next_h}')")
                        return "stop"
                    else:
                        logger.warning(f"⚠️ [CONDITION_DATE] Ação 'wait' configurada para '{result}', mas nenhuma saída conectada em '{next_h}'.")
                        log_node_execution(
                            db, trigger, current_node_id, "completed",
                            f"Condição avaliada como '{result}' (Aguardar), mas nenhuma saída conectada em '{next_h}'. Fluxo finalizado."
                        )
                return "break"
            else:
                # Fallback: se avaliou 'approach' mas não há nó conectado em 'approach', tenta 'between'
                if result == 'approach' and not get_next_node(current_node_id, edges, 'approach'):
                    source_handle = 'between'
                else:
                    source_handle = result
                log_node_execution(
                    db, trigger, current_node_id, "completed",
                    f"Condição de data/hora avaliada como '{result}'. Seguindo pela saída correspondente."
                )

    elif condition_type == "weekday":
        tz = zoneinfo.ZoneInfo('America/Sao_Paulo')
        current_day = str(datetime.now(tz).weekday())
        if current_day in data.get("allowedDays", []): source_handle = 'yes'
    
    elif condition_type == "ai_question":
        ai_question = data.get("aiQuestion", "").strip()
        ai_instructions = data.get("aiInstructions", "").strip()
        ai_limit = int(data.get("aiLimit") or 15)

        if not ai_question:
            logger.warning("⚠️ [AI_CONDITION] Pergunta do nó de IA está vazia. Seguindo fluxo 'error'.")
            log_node_execution(db, trigger, current_node_id, "failed", "Nó de IA sem pergunta configurada.")
            return "error"

        # Histórico vem do Chat Local do ZapVoice (Chatwoot foi desativado)
        clean_phone = ''.join(filter(str.isdigit, str(contact_phone or '')))
        suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
        import models
        chat_convo = None
        if suffix:
            chat_convo = db.query(models.ChatConversation).filter(
                models.ChatConversation.client_id == trigger.client_id,
                models.ChatConversation.phone.like(f"%{suffix}")
            ).order_by(models.ChatConversation.last_message_at.desc()).first()
        if not chat_convo:
            logger.warning(f"⚠️ [AI_CONDITION] Nenhuma conversa no Chat Local para {contact_phone}. Seguindo fluxo 'error'.")
            log_node_execution(db, trigger, current_node_id, "failed", "Nenhuma conversa encontrada no Atendimento.")
            return "error"

        logger.info(f"📖 [AI_CONDITION] Buscando mensagens da conversa local {chat_convo.id} (limite: {ai_limit})...")
        local_msgs = db.query(models.ChatMessage).filter(
            models.ChatMessage.conversation_id == chat_convo.id,
            models.ChatMessage.sender_type.in_(["contact", "user"])
        ).order_by(models.ChatMessage.timestamp.desc()).limit(ai_limit).all()

        valid_msgs = []
        for msg in local_msgs:
            content = msg.content
            if not content:
                if msg.media_url:
                    content = "[Mídia/Anexo enviado]"
                else:
                    continue
            valid_msgs.append({
                "sender": "Contato" if msg.sender_type == "contact" else "Agente",
                "content": content,
                "created_at": msg.timestamp.timestamp() if msg.timestamp else 0
            })

        # Ordenar e pegar as mais recentes
        valid_msgs.sort(key=lambda x: x["created_at"])
        recent_msgs = valid_msgs[-ai_limit:]

        if not recent_msgs:
            logger.warning(f"⚠️ [AI_CONDITION] Histórico de mensagens vazio para conversa local {chat_convo.id}. Seguindo fluxo 'error'.")
            log_node_execution(db, trigger, current_node_id, "failed", "Histórico de mensagens do contato está vazio.")
            return "error"

        formatted_history = "\n".join([f"{m['sender']}: {m['content']}" for m in recent_msgs])

        # Chamar a OpenAI
        openai_key = get_setting("OPENAI_API_KEY", "", client_id=trigger.client_id)
        default_model = get_setting("OPENAI_API_MODEL", "gpt-5-mini", client_id=trigger.client_id)

        if not openai_key:
            logger.error("❌ [AI_CONDITION] OPENAI_API_KEY não configurada. Seguindo fluxo 'error'.")
            log_node_execution(db, trigger, current_node_id, "failed", "OPENAI_API_KEY não configurada nas configurações.")
            return "error"

        system_prompt = (
            "Você é um assistente de análise de conversas de WhatsApp para automação de vendas.\n"
            "Sua tarefa é analisar o histórico de mensagens recente entre o 'Agente' e o 'Contato' e responder se o 'Contato' respondeu a uma pergunta específica do Agente.\n"
            "Pergunta específica a verificar: \"" + ai_question + "\"\n"
        )
        if ai_instructions:
            system_prompt += f"Instruções e critérios adicionais para considerar a resposta como válida (Sim):\n\"{ai_instructions}\"\n"
            
        system_prompt += (
            "\nRetorne estritamente um objeto JSON com o seguinte formato:\n"
            "{\n"
            "  \"answered\": true ou false,\n"
            "  \"reason\": \"uma justificativa curta em português\"\n"
            "}\n"
            "Não adicione nenhuma outra informação, marcação markdown como ```json ou comentários extras além do JSON bruto."
        )

        user_content = f"Histórico de Mensagens Recentes:\n{formatted_history}"

        openai_url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {openai_key}",
            "Content-Type": "application/json"
        }

        # Modelos a tentar
        models_to_try = [default_model, "gpt-4o-mini"]
        if default_model == "gpt-4o-mini":
            models_to_try = ["gpt-4o-mini"]

        model_used = None
        response_json = None

        for model in models_to_try:
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                "temperature": 0.0,
                "response_format": {"type": "json_object"}
            }

            try:
                logger.info(f"🤖 [AI_CONDITION] Enviando requisição para OpenAI usando modelo {model}...")
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(openai_url, json=payload, headers=headers)
                    if resp.status_code == 200:
                        response_json = resp.json()
                        model_used = model
                        break
                    else:
                        logger.warning(f"⚠️ [AI_CONDITION] Falha com modelo {model} (Status {resp.status_code}): {resp.text}")
            except Exception as e:
                logger.error(f"❌ [AI_CONDITION] Erro de rede ou timeout com modelo {model}: {e}")

        if not response_json or not model_used:
            logger.error("❌ [AI_CONDITION] Todas as tentativas de chamada à OpenAI falharam.")
            log_node_execution(db, trigger, current_node_id, "failed", "Falha crítica nas chamadas à OpenAI (ambos os modelos falharam).")
            return "error"

        try:
            choice = response_json["choices"][0]["message"]["content"]
            result_data = json.loads(choice.strip())
            is_answered = result_data.get("answered", False)
            reason = result_data.get("reason", "")
            
            logger.info(f"🎯 [AI_CONDITION] IA Analisou (modelo: {model_used}). Resposta? {is_answered}. Motivo: {reason}")
            log_node_execution(
                db, trigger, current_node_id, "completed",
                f"IA concluiu usando o modelo {model_used}. Resposta identificada? {'Sim' if is_answered else 'Não'}. Motivo: {reason}",
                {"model_used": model_used, "openai_response": result_data}
            )

            return "yes" if is_answered else "no"

        except Exception as parse_err:
            logger.error(f"❌ [AI_CONDITION] Erro ao parsear resposta da OpenAI: {parse_err}")
            log_node_execution(db, trigger, current_node_id, "failed", f"Erro no parse do JSON retornado pela OpenAI: {parse_err}")
            return "error"

    if condition_type != "ai_question":
        if condition_type == "tag":
            status_msg = f"Validação de etiquetas: {'Atendida (Sim)' if source_handle == 'yes' else 'Não atendida (Não)'}."
        elif condition_type == "datetime_range":
            status_msg = f"Validação de período: Caminho '{source_handle}' selecionado."
        elif condition_type == "weekday":
            status_msg = f"Validação de dia da semana: {'Permitido (Sim)' if source_handle == 'yes' else 'Não permitido (Não)'}."
        else:
            status_msg = f"Condição avaliada: {'Sim' if source_handle == 'yes' else 'Não'}."

        log_node_execution(
            db, trigger, current_node_id, "completed",
            status_msg,
            {"source_handle": source_handle, "condition_type": condition_type}
        )

    return source_handle
