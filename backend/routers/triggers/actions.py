from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
import uuid
import models, schemas
from utils import normalize_phone
from core.deps import get_current_user, get_db, get_validated_client_id
from core.logger import logger
from rabbitmq_client import rabbitmq
from services.triggers_service import (
    reconcile_trigger_stats_logic, 
    cancel_trigger_with_report_logic,
    retry_trigger_logic,
    start_now_trigger_logic
)

router = APIRouter()

@router.post("/{trigger_id}/reconcile", summary="Reconciliar contadores do disparo")
async def reconcile_trigger_stats(
    trigger_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    result = await reconcile_trigger_stats_logic(trigger_id, client_id, db)
    if not result:
        raise HTTPException(status_code=404, detail="Disparo não encontrado.")
    
    return {
        "status": "success",
        "message": "Contadores reconciliados com sucesso.",
        "data": result
    }

@router.post("/{trigger_id}/sync-dynamic-label", summary="Sincronizar contatos da etiqueta dinâmica agora")
async def sync_dynamic_label(
    trigger_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    trigger = db.query(models.ScheduledTrigger).filter_by(id=trigger_id, client_id=client_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo não encontrado.")

    if not getattr(trigger, "is_dynamic_label", False):
        return {"status": "ignored", "message": "Este disparo não é por etiqueta dinâmica", "total_contacts": trigger.total_contacts or 0}

    from services.bulk import refresh_dynamic_label_contacts

    new_contacts = await refresh_dynamic_label_contacts(trigger, db=db)
    if new_contacts is not None:
        trigger.contacts_list = new_contacts
        trigger.total_contacts = len(new_contacts)
        db.commit()
        db.refresh(trigger)
        await rabbitmq.publish_event("trigger_updated", {"trigger_id": trigger.id, "status": trigger.status, "client_id": client_id})

    return {
        "status": "success",
        "message": f"Contatos da etiqueta atualizados ({trigger.total_contacts} contatos).",
        "total_contacts": trigger.total_contacts or 0
    }


@router.post("/backfill-sent-as", summary="Preencher sent_as histórico")
def backfill_sent_as(
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    triggers = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.client_id == client_id,
        models.ScheduledTrigger.sent_as == None
    ).all()


    updated = 0
    for trigger in triggers:
        if trigger.messages:
            from sqlalchemy import func
            first_msg = db.query(models.MessageStatus).filter(models.MessageStatus.trigger_id == trigger.id).order_by(models.MessageStatus.id).first()
            if first_msg and first_msg.message_type:
                trigger.sent_as = first_msg.message_type
                updated += 1

    db.commit()
    return {"status": "success", "updated": updated}

@router.post("/{trigger_id}/cancel-with-report", summary="Cancelar com Relatório Detalhado")
async def cancel_trigger_with_report(
    trigger_id: int, 
    payload: dict = Body(None),
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(get_current_user)
):
    result = await cancel_trigger_with_report_logic(trigger_id, payload, db)
    if result is None:
        raise HTTPException(status_code=404, detail="Trigger not found")
    if result == "finished":
        raise HTTPException(status_code=400, detail="Trigger already finished")
    return result

@router.post("/{trigger_id}/cancel", summary="Cancelar Disparo Simples")
async def cancel_trigger(trigger_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    trigger = db.query(models.ScheduledTrigger).get(trigger_id)
    if not trigger: raise HTTPException(status_code=404, detail="Trigger not found")
    if trigger.status in ['completed', 'failed', 'cancelled', 'cancelling']: return {"message": "Trigger already finished"}

    # Se o disparo está em processamento (bulk), usa cancelamento gracioso:
    # termina o batch atual e para no próximo.
    is_processing = trigger.status == 'processing'
    new_status = "cancelling" if is_processing else "cancelled"

    trigger.status = new_status
    db.commit()

    if new_status in ("cancelled", "cancelling"):
        try:
            child_fus = db.query(models.ScheduledTrigger).filter(
                models.ScheduledTrigger.parent_id == trigger.id,
                models.ScheduledTrigger.status.in_(["queued", "pending"])
            ).all()
            for fu in child_fus:
                fu.status = "cancelled"
                fu.failure_reason = f"Disparo pai #{trigger.id} cancelado pelo usuário"
            db.commit()
        except Exception as e_fu_c:
            logger.warning(f"⚠️ Erro ao cancelar follow-ups filhos: {e_fu_c}")

    # Log imediato só para cancelamentos diretos (não bulk em andamento)
    if new_status == "cancelled":
        try:
            from core.engine.logging import log_node_execution
            current_node = trigger.current_node_id or 'DELIVERY'
            log_node_execution(db, trigger, node_id=current_node, status="cancelled", details="Disparo cancelado pelo usuário.")
        except Exception as e_log:
            import logging
            logging.getLogger("FastAPI.CancelTrigger").error(f"Erro ao registrar log de cancelamento: {e_log}")

    await rabbitmq.publish_event("trigger_updated", {"trigger_id": trigger_id, "status": new_status, "client_id": current_user.client_id})
    return {"message": "Trigger cancelled successfully", "graceful": is_processing}

@router.post("/{trigger_id}/pause", summary="Pausar Disparo")
async def pause_trigger(trigger_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    trigger = db.query(models.ScheduledTrigger).get(trigger_id)
    if not trigger: raise HTTPException(status_code=404, detail="Trigger not found")
    if trigger.status != 'processing': raise HTTPException(status_code=400, detail="Somente disparos em processamento podem ser pausados")
    
    from datetime import datetime
    trigger.status = "paused"
    pdata = dict(trigger.processed_data or {})
    pdata["paused_at"] = datetime.utcnow().isoformat()
    trigger.processed_data = pdata
    
    db.commit()
    await rabbitmq.publish_event("trigger_updated", {"trigger_id": trigger_id, "status": "paused", "client_id": trigger.client_id})
    return {"message": "Trigger paused"}

@router.post("/{trigger_id}/resume", summary="Retomar Disparo")
async def resume_trigger(trigger_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    trigger = db.query(models.ScheduledTrigger).get(trigger_id)
    if not trigger: raise HTTPException(status_code=404, detail="Trigger not found")
    if trigger.status != 'paused': raise HTTPException(status_code=400, detail="Trigger não está pausado")
    
    from datetime import datetime
    trigger.status = "processing"
    pdata = dict(trigger.processed_data or {})
    paused_at_str = pdata.pop("paused_at", None)
    if paused_at_str:
        try:
            # Remover o sufixo Z se houver, convertendo para ISO format padrão
            if paused_at_str.endswith('Z'):
                paused_at_str = paused_at_str[:-1]
            paused_at = datetime.fromisoformat(paused_at_str)
            diff = (datetime.utcnow() - paused_at).total_seconds()
            pdata["paused_duration"] = pdata.get("paused_duration", 0) + int(diff)
        except Exception as e:
            import logging
            logging.getLogger("FastAPI.Resume").error(f"Erro ao calcular duracao da pausa: {e}")
    trigger.processed_data = pdata
    
    db.commit()
    await rabbitmq.publish_event("trigger_updated", {"trigger_id": trigger_id, "status": "processing", "client_id": trigger.client_id})
    return {"message": "Trigger resumed"}

@router.post("/{trigger_id}/retry", summary="Repetir Disparo")
async def retry_trigger(trigger_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    result = await retry_trigger_logic(trigger_id, db)
    if result is None: raise HTTPException(status_code=404, detail="Trigger not found")
    if result == "no_failures": raise HTTPException(status_code=404, detail="Nenhuma falha encontrada para repetir")
    return result

@router.post("/{trigger_id}/start-now", summary="Iniciar Disparo Imediatamente")
async def start_now_trigger(trigger_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    result = await start_now_trigger_logic(trigger_id, db)
    if result is None: raise HTTPException(status_code=404, detail="Trigger not found")
    if result == "already_processing": raise HTTPException(status_code=400, detail="O disparo já está sendo processado.")
    return result

class ChatwootLabelPayload(BaseModel):
    label: str = Field(..., description="Nome da etiqueta a aplicar nas conversas locais do atendimento")
    phones: List[str] = Field(default=[], description="Telefones selecionados (vazio = todos do disparo)")

@router.post("/{trigger_id}/chatwoot-label", summary="Aplicar etiqueta local nas conversas do disparo")
async def apply_chatwoot_label(
    trigger_id: int,
    payload: ChatwootLabelPayload,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    from core.logger import setup_logger
    logger = setup_logger("local-chat-label")

    trigger = db.query(models.ScheduledTrigger).filter_by(id=trigger_id, client_id=client_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo nao encontrado.")

    # Permitir espaços e caracteres naturais nas etiquetas locais do atendimento
    label_clean = payload.label.strip()
    if not label_clean:
        raise HTTPException(status_code=400, detail="Etiqueta invalida.")

    # Obter os telefones participantes a partir do MessageStatus do disparo
    q = db.query(models.MessageStatus).filter(
        models.MessageStatus.trigger_id == trigger_id
    )
    if payload.phones:
        from services.utils.phone_utils import normalize_phone
        normalized = [normalize_phone(p) for p in payload.phones if p]
        normalized = [p for p in normalized if p]
        if normalized:
            q = q.filter(models.MessageStatus.phone_number.in_(normalized))

    messages = q.all()
    if not messages:
        raise HTTPException(status_code=404, detail="Nenhum contato encontrado para os contatos selecionados.")

    success = 0
    failed = 0
    seen_phones = set()

    for msg in messages:
        phone_raw = msg.phone_number
        if not phone_raw:
            continue
        
        clean_phone = "".join(filter(str.isdigit, str(phone_raw)))
        if not clean_phone:
            continue
            
        if clean_phone in seen_phones:
            continue
        seen_phones.add(clean_phone)
        
        try:
            suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
            
            # Buscar conversa local pelo client_id e sufixo de 8 dígitos
            convo = db.query(models.ChatConversation).filter(
                models.ChatConversation.client_id == client_id,
                models.ChatConversation.phone.like(f"%{suffix}")
            ).first()
            
            if not convo:
                # Criar a conversa proativamente para que apareça no painel de atendimento local
                convo = models.ChatConversation(
                    client_id=client_id,
                    phone=clean_phone,
                    contact_name=msg.contact_name or clean_phone,
                    status="open",
                    unread_count=0,
                    labels=[]
                )
                db.add(convo)
                db.flush()
                logger.info(f"🆕 [CHAT-LOCAL-LABEL] Criada conversa local proativa para aplicar etiqueta para {clean_phone}")
            
            # Inicializa ou carrega a lista de etiquetas
            current_labels = list(convo.labels) if isinstance(convo.labels, list) else []
            
            # Adiciona a etiqueta apenas se ela não existir
            if label_clean not in current_labels:
                current_labels.append(label_clean)
                convo.labels = current_labels
                
            success += 1
        except Exception as e:
            logger.error(f"❌ [CHAT-LOCAL-LABEL] Falha ao aplicar etiqueta no telefone {clean_phone}: {e}")
            failed += 1

    db.commit()

    return {
        "status": "ok",
        "label": label_clean,
        "success": success,
        "failed": failed,
        "total": len(seen_phones),
    }


class ManualInteractionPayload(BaseModel):
    phones: List[str] = Field(..., description="Lista de telefones para ativar a interacao")

@router.post("/{trigger_id}/manual-interaction", summary="Ativar funil de interação manualmente")
async def trigger_manual_interaction(
    trigger_id: int,
    payload: ManualInteractionPayload,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    trigger = db.query(models.ScheduledTrigger).filter_by(id=trigger_id, client_id=client_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo não encontrado.")

    
    if not trigger.interaction_funnel_id:
        raise HTTPException(status_code=400, detail="Este disparo não possui um funil de interação configurado.")
    
    from services.utils.phone_utils import normalize_phone
    from datetime import datetime, timezone
    
    triggered_count = 0
    for phone_raw in payload.phones:
        phone = normalize_phone(phone_raw)
        if not phone:
            continue
            
        # 1. Tentar encontrar a mensagem correspondente
        msg = db.query(models.MessageStatus).filter_by(trigger_id=trigger_id, phone_number=phone).first()
        if msg:
            if msg.status != 'interaction':
                msg.status = 'interaction'
                msg.is_interaction = True
                if not msg.interaction_counted:
                    msg.interaction_counted = True
                    trigger.total_interactions = (trigger.total_interactions or 0) + 1
        else:
            # Se não existir, criar uma mensagem fictícia para o relatório
            msg = models.MessageStatus(
                trigger_id=trigger_id,
                message_id=f"manual_int_{uuid.uuid4().hex[:12]}",
                phone_number=phone,
                contact_name="Contato Manual",
                status='interaction',
                is_interaction=True,
                interaction_counted=True,
                message_type='FREE_MESSAGE',
                content="[Interação Manual]"
            )
            db.add(msg)
            trigger.total_interactions = (trigger.total_interactions or 0) + 1
            trigger.total_contacts = (trigger.total_contacts or 0) + 1
            trigger.total_sent = (trigger.total_sent or 0) + 1
            trigger.total_delivered = (trigger.total_delivered or 0) + 1
            
        db.commit()
        
        # 2. Criar a trigger filha para o funil de interação
        child_trigger = models.ScheduledTrigger(
            client_id=client_id,
            funnel_id=trigger.interaction_funnel_id,
            conversation_id=msg.chatwoot_conversation_id or 0,
            contact_phone=phone,
            contact_name=msg.contact_name or "Contato Manual",
            status='processing',
            scheduled_time=datetime.now(timezone.utc),
            is_bulk=False,
            is_interaction=True,
            parent_id=trigger_id
        )
        db.add(child_trigger)
        db.commit()
        db.refresh(child_trigger)
        
        # Criar registro inicial de status de mensagem para a trigger filha
        init_status = models.MessageStatus(
            trigger_id=child_trigger.id,
            message_id=f"funnel_init_{child_trigger.id}",
            phone_number=phone,
            contact_name=msg.contact_name or phone,
            status='sent',
            message_type='FREE_MESSAGE',
            content=f"[Funil Iniciado] {trigger.funnel.name if trigger.funnel else 'Funil'}"
        )
        db.add(init_status)
        db.commit()
        
        # Publicar no RabbitMQ para executar o funil de interação
        await rabbitmq.publish("zapvoice_funnel_executions", {
            "trigger_id": child_trigger.id,
            "funnel_id": trigger.interaction_funnel_id,
            "contact_phone": phone
        })
        triggered_count += 1
        
    await rabbitmq.publish_event("trigger_updated", {"trigger_id": trigger_id, "status": trigger.status, "client_id": client_id})
    return {"status": "success", "triggered_count": triggered_count}


class UpdateTriggerButtonActionsPayload(BaseModel):
    button_actions: Optional[Dict[str, Any]] = None


@router.get("/{trigger_id}/button-actions-info", summary="Obter dados e opções para configurar botões do disparo")
async def get_trigger_button_actions_info(
    trigger_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    trigger = db.query(models.ScheduledTrigger).filter_by(id=trigger_id, client_id=client_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo não encontrado.")

    # 1. Resolver ações atuais e nomes de funis
    current_actions = {}
    if trigger.button_actions and isinstance(trigger.button_actions, dict):
        for btn_text, act in trigger.button_actions.items():
            if isinstance(act, dict):
                act_copy = act.copy()
                fid = act.get("funnel_id")
                if fid:
                    fn = db.query(models.Funnel).filter_by(id=fid, client_id=client_id).first()
                    act_copy["funnel_name"] = fn.name if fn else f"Funil #{fid}"
                current_actions[btn_text] = act_copy
            else:
                current_actions[btn_text] = act

    # 2. Descobrir botões do template
    discovered_buttons = []
    if trigger.template_name:
        clean_name = trigger.template_name.split('|')[0].strip()
        tpl_cache = db.query(models.WhatsAppTemplateCache).filter(
            models.WhatsAppTemplateCache.client_id == client_id,
            models.WhatsAppTemplateCache.name == clean_name
        ).first()

        if tpl_cache and tpl_cache.components and isinstance(tpl_cache.components, list):
            for comp in tpl_cache.components:
                if isinstance(comp, dict) and comp.get("type") == "BUTTONS":
                    for b in comp.get("buttons", []):
                        if isinstance(b, dict) and b.get("type") not in ("URL", "PHONE"):
                            txt = b.get("text")
                            if txt and txt.strip() and txt.strip() not in discovered_buttons:
                                discovered_buttons.append(txt.strip())

    # Se já haviam botões salvos nas ações atuais, garantir que apareçam na lista de botões
    for btn_name in current_actions.keys():
        if btn_name and btn_name.strip() not in discovered_buttons:
            discovered_buttons.append(btn_name.strip())

    # 3. Lista de funis disponíveis do cliente
    funnels_query = db.query(models.Funnel).filter_by(client_id=client_id).order_by(models.Funnel.name.asc()).all()
    available_funnels = [
        {"id": f.id, "name": f.name, "tag": f.tag, "is_pinned": bool(getattr(f, "is_pinned", False))}
        for f in funnels_query
    ]

    return {
        "trigger_id": trigger.id,
        "template_name": trigger.template_name,
        "discovered_buttons": discovered_buttons,
        "template_buttons": discovered_buttons,
        "current_button_actions": current_actions,
        "button_actions": current_actions,
        "funnels": available_funnels
    }


@router.patch("/{trigger_id}/button-actions", summary="Atualizar ações dos botões do disparo")
async def update_trigger_button_actions(
    trigger_id: int,
    payload: UpdateTriggerButtonActionsPayload,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    trigger = db.query(models.ScheduledTrigger).filter_by(id=trigger_id, client_id=client_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo não encontrado.")

    clean_actions = {}
    if payload.button_actions and isinstance(payload.button_actions, dict):
        for btn_key, act in payload.button_actions.items():
            if not btn_key or not isinstance(act, dict):
                continue
            act_type = act.get("type", "none")
            fid = act.get("funnel_id")
            if fid:
                try:
                    fid = int(fid)
                except (ValueError, TypeError):
                    fid = None
            clean_actions[btn_key.strip()] = {
                "type": act_type,
                "funnel_id": fid,
                "activate_agent": bool(act.get("activate_agent", False))
            }

    trigger.button_actions = clean_actions if clean_actions else None
    flag_modified(trigger, "button_actions")
    db.commit()
    db.refresh(trigger)

    resolved_actions = {}
    if trigger.button_actions:
        for btn_text, action in trigger.button_actions.items():
            act_copy = action.copy()
            fid = action.get("funnel_id")
            if fid:
                fn = db.query(models.Funnel).filter_by(id=fid, client_id=client_id).first()
                act_copy["funnel_name"] = fn.name if fn else f"Funil #{fid}"
            resolved_actions[btn_text] = act_copy

    try:
        await rabbitmq.publish_event("trigger_updated", {
            "trigger_id": trigger_id,
            "client_id": client_id,
            "button_actions": resolved_actions
        })
    except Exception as e_pub:
        logger.warning(f"⚠️ Erro ao publicar trigger_updated: {e_pub}")

    logger.info(f"🔘 [TRIGGER_BUTTONS_UPDATED] Trigger {trigger_id} atualizou button_actions: {list(clean_actions.keys())}")

    return {
        "message": "Ações dos botões atualizadas com sucesso",
        "trigger_id": trigger_id,
        "button_actions": resolved_actions
    }



@router.post("/{trigger_id}/exclude-contact", summary="Excluir Contato Específico do Follow-up")
async def exclude_contact_from_followup(
    trigger_id: int,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    x_client_id: int = Depends(get_validated_client_id),
    current_user: models.User = Depends(get_current_user)
):
    phone = payload.get("phone")
    if not phone:
        raise HTTPException(status_code=400, detail="Telefone obrigatório")
    norm_phone = normalize_phone(phone)
    if not norm_phone:
        raise HTTPException(status_code=400, detail="Telefone inválido")

    trigger = db.query(models.ScheduledTrigger).filter_by(id=trigger_id, client_id=x_client_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo não encontrado")

    cur_excl = list(trigger.exclusion_list or [])
    if norm_phone not in cur_excl:
        cur_excl.append(norm_phone)
        trigger.exclusion_list = cur_excl
        db.commit()

    return {"message": f"Contato {norm_phone} excluído do disparo com sucesso", "trigger_id": trigger_id}


@router.get("/contacts/{phone}/pending-followup", summary="Buscar Follow-up Pendente para Contato")
async def get_contact_pending_followup(
    phone: str,
    db: Session = Depends(get_db),
    x_client_id: int = Depends(get_validated_client_id),
    current_user: models.User = Depends(get_current_user)
):
    norm_phone = normalize_phone(phone)
    if not norm_phone:
        return {"has_pending": False}

    pending_fus = db.query(models.ScheduledTrigger).filter(
        models.ScheduledTrigger.client_id == x_client_id,
        models.ScheduledTrigger.is_followup == True,
        models.ScheduledTrigger.status.in_(["queued", "pending"])
    ).order_by(models.ScheduledTrigger.scheduled_time.asc()).all()

    for fu in pending_fus:
        cur_excl = [normalize_phone(p) for p in (fu.exclusion_list or [])]
        if norm_phone in cur_excl:
            continue
        delivered = db.query(models.MessageStatus).filter(
            models.MessageStatus.trigger_id == fu.parent_id,
            models.MessageStatus.phone_number.like(f"%{norm_phone[-8:]}"),
            models.MessageStatus.status.in_(["delivered", "read"])
        ).first()
        if delivered:
            return {
                "has_pending": True,
                "followup_id": fu.id,
                "step_number": fu.followup_step_number or 1,
                "template_name": fu.template_name,
                "scheduled_time": fu.scheduled_time.isoformat() if fu.scheduled_time else None
            }

    return {"has_pending": False}


@router.post("/contacts/{phone}/cancel-followups", summary="Cancelar Todos os Follow-ups de um Contato")
async def cancel_contact_followups(
    phone: str,
    db: Session = Depends(get_db),
    x_client_id: int = Depends(get_validated_client_id),
    current_user: models.User = Depends(get_current_user)
):
    from services.followup_service import cancel_contact_from_pending_followups
    count = cancel_contact_from_pending_followups(db, x_client_id, phone, reason="cancelado_manual_chat", all_sequences=True)
    return {"message": f"{count} follow-ups cancelados para o contato", "cancelled_count": count}


class CancelQueueContactsPayload(BaseModel):
    phones: List[str] = Field(..., min_length=1, max_length=5000, description="Lista de telefones na Fila (Meta) para cancelar")


@router.post("/{trigger_id}/cancel-queue-contacts", summary="Cancelar contatos manualmente da Fila (Meta)")
async def cancel_queue_contacts(
    trigger_id: int,
    payload: CancelQueueContactsPayload,
    db: Session = Depends(get_db),
    x_client_id: int = Depends(get_validated_client_id),
    current_user: models.User = Depends(get_current_user)
):
    from datetime import datetime, timezone

    trigger = db.query(models.ScheduledTrigger).filter_by(id=trigger_id, client_id=x_client_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo não encontrado.")

    normalized_phones = list({normalize_phone(p) for p in payload.phones if p and normalize_phone(p)})
    if not normalized_phones:
        raise HTTPException(status_code=400, detail="Nenhum telefone válido informado.")

    queue_messages = db.query(models.MessageStatus).filter(
        models.MessageStatus.trigger_id == trigger_id,
        models.MessageStatus.status == 'sent',
        models.MessageStatus.delivered_counted == False,
        models.MessageStatus.read_counted == False,
        models.MessageStatus.phone_number.in_(normalized_phones)
    ).all()

    if not queue_messages:
        raise HTTPException(status_code=404, detail="Nenhum contato encontrado na Fila (Meta) para cancelamento.")

    now_utc = datetime.now(timezone.utc)
    cancelled_phones = []
    seen = set()

    for msg in queue_messages:
        msg.status = 'cancelled'
        msg.failure_reason = 'CANCELADO_MANUALMENTE'
        msg.updated_at = now_utc
        if msg.phone_number and msg.phone_number not in seen:
            seen.add(msg.phone_number)
            cancelled_phones.append(msg.phone_number)

    # Adiciona na lista de exclusão do disparo pai para evitar retentativas/follow-ups futuros
    cur_excl = list(trigger.exclusion_list or [])
    excl_set = set(cur_excl)
    for phone in cancelled_phones:
        if phone not in excl_set:
            cur_excl.append(phone)
            excl_set.add(phone)
    trigger.exclusion_list = cur_excl
    flag_modified(trigger, "exclusion_list")

    # Propaga exclusão para follow-ups filhos ainda pendentes
    try:
        child_fus = db.query(models.ScheduledTrigger).filter(
            models.ScheduledTrigger.parent_id == trigger.id,
            models.ScheduledTrigger.status.in_(["queued", "pending"])
        ).all()
        for fu in child_fus:
            fu_excl = list(fu.exclusion_list or [])
            fu_set = set(fu_excl)
            changed = False
            for phone in cancelled_phones:
                if phone not in fu_set:
                    fu_excl.append(phone)
                    fu_set.add(phone)
                    changed = True
            if changed:
                fu.exclusion_list = fu_excl
                flag_modified(fu, "exclusion_list")
    except Exception as e_fu:
        logger.warning(f"⚠️ [CANCEL_QUEUE] Erro ao propagar exclusão para follow-ups do disparo #{trigger_id}: {e_fu}")

    db.commit()

    logger.info(
        f"🚫 [CANCEL_QUEUE] Trigger #{trigger_id} | {len(cancelled_phones)} contato(s) cancelado(s) manualmente da Fila (Meta) "
        f"por user_id={getattr(current_user, 'id', None)}"
    )

    try:
        await rabbitmq.publish_event("trigger_updated", {
            "trigger_id": trigger_id,
            "status": trigger.status,
            "client_id": x_client_id
        })
    except Exception as e_pub:
        logger.warning(f"⚠️ [CANCEL_QUEUE] Erro ao publicar evento trigger_updated: {e_pub}")

    return {
        "status": "success",
        "cancelled_count": len(cancelled_phones),
        "cancelled_phones": cancelled_phones,
        "message": f"{len(cancelled_phones)} contato(s) cancelado(s) da Fila (Meta) com sucesso."
    }
