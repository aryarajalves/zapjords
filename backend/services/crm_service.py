from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from core.logger import setup_logger
from models.crm import SalesPipeline, SalesPipelineStage, SalesDeal, CRMProduct as CrmProduct
from models.trigger import WebhookLead
from models.chat import ChatConversation, ChatMessage

# Re-exports modulares mantendo compatibilidade total com imports existentes
from services.crm_modules.crm_bulk_service import (
    bulk_delete_deals,
    bulk_update_deals,
    add_pipeline_private_note,
    bulk_add_contacts_to_pipeline,
)
from services.crm_modules.crm_board_service import (
    build_pipeline_board_data,
    resolve_deal_chat_metrics,
)

logger = setup_logger("crm_service")

DEFAULT_STAGE_TEMPLATES = [
    {"name": "Prospect", "color": "blue", "stage_type": "initial", "webhook_event_trigger": None, "order_index": 0},
    {"name": "Lead", "color": "cyan", "stage_type": "in_progress", "webhook_event_trigger": "carrinho_abandonado", "order_index": 1},
    {"name": "Oportunidade", "color": "amber", "stage_type": "in_progress", "webhook_event_trigger": "pix_gerado,boleto_gerado", "order_index": 2},
    {"name": "Venda", "color": "emerald", "stage_type": "won", "webhook_event_trigger": "compra_aprovada", "order_index": 3},
    {"name": "Desistencia", "color": "rose", "stage_type": "lost", "webhook_event_trigger": None, "order_index": 4},
]


def create_default_stages(db: Session, pipeline_id: int, client_id: int) -> List[SalesPipelineStage]:
    """Cria os estágios padrão para um novo pipeline."""
    stages = []
    for tpl in DEFAULT_STAGE_TEMPLATES:
        stage = SalesPipelineStage(
            pipeline_id=pipeline_id,
            client_id=client_id,
            name=tpl["name"],
            color=tpl["color"],
            stage_type=tpl["stage_type"],
            webhook_event_trigger=tpl["webhook_event_trigger"],
            order_index=tpl["order_index"]
        )
        db.add(stage)
        stages.append(stage)
    db.commit()
    for s in stages:
        db.refresh(s)
    return stages


def get_or_create_default_pipeline(db: Session, client_id: int) -> SalesPipeline:
    """Retorna o pipeline padrão do cliente ou cria um inicial."""
    pipeline = db.query(SalesPipeline).filter(
        SalesPipeline.client_id == client_id,
        SalesPipeline.is_default == True
    ).first()

    if not pipeline:
        pipeline = db.query(SalesPipeline).filter(
            SalesPipeline.client_id == client_id
        ).order_by(SalesPipeline.order_index.asc()).first()

    if not pipeline:
        logger.info(f"Criando pipeline de vendas padrão para o cliente {client_id}...")
        pipeline = SalesPipeline(
            client_id=client_id,
            name="Pipeline Geral de Vendas",
            product_name=None,
            associated_tags=None,
            order_index=0,
            is_default=True
        )
        db.add(pipeline)
        db.commit()
        db.refresh(pipeline)
        create_default_stages(db, pipeline.id, client_id)

    return pipeline


def sync_pipeline_history(db: Session, client_id: int, pipeline_id: int) -> Dict[str, Any]:
    """
    Sincroniza retroativamente os leads de WebhookLead para o pipeline.
    """
    pipeline = db.query(SalesPipeline).filter(
        SalesPipeline.id == pipeline_id,
        SalesPipeline.client_id == client_id
    ).first()

    if not pipeline:
        return {"total_synced": 0, "created_deals": 0, "updated_deals": 0, "skipped": 0, "message": "Pipeline não encontrado."}

    stages = db.query(SalesPipelineStage).filter(
        SalesPipelineStage.pipeline_id == pipeline_id
    ).order_by(SalesPipelineStage.order_index.asc()).all()

    if not stages:
        stages = create_default_stages(db, pipeline_id, client_id)

    won_stage = next((s for s in stages if s.stage_type == "won"), stages[-1])
    abandoned_stage = next((s for s in stages if s.webhook_event_trigger and "carrinho_abandonado" in s.webhook_event_trigger), stages[0])
    payment_stage = next((s for s in stages if s.webhook_event_trigger and ("pix_gerado" in s.webhook_event_trigger or "boleto" in s.webhook_event_trigger)), stages[0])
    initial_stage = stages[0]

    query = db.query(WebhookLead).filter(WebhookLead.client_id == client_id)

    if pipeline.product_name and pipeline.product_name.strip():
        pname = pipeline.product_name.strip().lower()
        query = query.filter(
            or_(
                func.lower(WebhookLead.product_name).ilike(f"%{pname}%"),
                func.lower(func.coalesce(WebhookLead.tags, "")).ilike(f"%{pname}%")
            )
        )
    elif pipeline.associated_tags and pipeline.associated_tags.strip():
        tag_list = [t.strip().lower() for t in pipeline.associated_tags.split(",") if t.strip()]
        if tag_list:
            conds = [func.lower(func.coalesce(WebhookLead.tags, "")).ilike(f"%{t}%") for t in tag_list]
            query = query.filter(or_(*conds))

    leads = query.all()
    created_count = 0
    updated_count = 0

    for lead in leads:
        if not lead.phone:
            continue

        digits = "".join(filter(str.isdigit, str(lead.phone)))
        if len(digits) < 8:
            continue

        lead_tags_set = {
            t.strip().lower()
            for t in (getattr(lead, "tags", None) or "").split(",")
            if t.strip()
        }
        tag_matched_stage = next(
            (
                s for s in stages
                if getattr(s, "contact_tag_trigger", None)
                and s.contact_tag_trigger.strip().lower() in lead_tags_set
            ),
            None
        )

        status_norm = (getattr(lead, "last_event_type", None) or getattr(lead, "status", None) or "").lower()
        target_stage = initial_stage
        deal_status = "open"

        if tag_matched_stage:
            target_stage = tag_matched_stage
            deal_status = "won" if tag_matched_stage.stage_type == "won" else ("lost" if tag_matched_stage.stage_type == "lost" else "open")
        elif status_norm in ["compra_aprovada", "approved", "pago", "aprovado"]:
            target_stage = won_stage
            deal_status = "won"
        elif "carrinho" in status_norm or "abandoned" in status_norm:
            target_stage = abandoned_stage
        elif "pix" in status_norm or "boleto" in status_norm:
            target_stage = payment_stage

        existing_deal = db.query(SalesDeal).filter(
            SalesDeal.pipeline_id == pipeline_id,
            SalesDeal.contact_phone == digits
        ).first()

        lead_value = 0.0
        try:
            val_raw = getattr(lead, "price", None) or getattr(lead, "value", None)
            if val_raw:
                val_clean = str(val_raw).replace("R$", "").replace(" ", "").strip()
                if "," in val_clean:
                    val_clean = val_clean.replace(".", "").replace(",", ".")
                lead_value = float(val_clean)
        except Exception:
            lead_value = 0.0

        if existing_deal:
            if deal_status == "won" and existing_deal.status != "won":
                existing_deal.stage_id = won_stage.id
                existing_deal.status = "won"
            if lead_value > 0 and (not existing_deal.value or existing_deal.value == 0):
                existing_deal.value = lead_value
            existing_deal.lead_id = lead.id
            updated_count += 1
        else:
            new_deal = SalesDeal(
                client_id=client_id,
                pipeline_id=pipeline_id,
                stage_id=target_stage.id,
                lead_id=lead.id,
                contact_phone=digits,
                contact_name=lead.name or "Sem Nome",
                contact_email=lead.email,
                title=f"Oportunidade - {lead.name or digits}",
                value=lead_value,
                status=deal_status,
                last_interaction_at=lead.updated_at or lead.created_at
            )
            db.add(new_deal)
            created_count += 1

        add_pipeline_private_note(
            db=db,
            client_id=client_id,
            phone=digits,
            pipeline_name=pipeline.name,
            stage_name=target_stage.name,
            user_id=None,
            action_type="moved" if existing_deal else "added",
            commit=False
        )

    db.commit()
    logger.info(f"Sincronização do Pipeline {pipeline_id} concluída: {created_count} criados, {updated_count} atualizados.")
    return {
        "total_synced": len(leads),
        "created_deals": created_count,
        "updated_deals": updated_count,
        "skipped": len(leads) - (created_count + updated_count),
        "message": f"Sincronização concluída! {created_count} novas oportunidades criadas e {updated_count} atualizadas."
    }


def check_and_forward_deal_if_configured(
    db: Session,
    deal: SalesDeal,
    stage: SalesPipelineStage
) -> Optional[SalesDeal]:
    """
    Avança automaticamente um contato para outro pipeline/etapa quando ele entra
    em uma coluna que possui forward_to_pipeline_id e forward_to_stage_id configurados.
    """
    if not stage or not getattr(stage, "forward_to_pipeline_id", None) or not getattr(stage, "forward_to_stage_id", None):
        return None

    if stage.forward_to_pipeline_id == deal.pipeline_id:
        logger.warning(f"⚠️ [CRM AUTO-FORWARD] Ignorado forward em loop para o mesmo pipeline {deal.pipeline_id}.")
        return None

    target_pipe = db.query(SalesPipeline).filter(
        SalesPipeline.id == stage.forward_to_pipeline_id,
        SalesPipeline.client_id == deal.client_id
    ).first()

    if not target_pipe:
        logger.warning(f"⚠️ [CRM AUTO-FORWARD] Pipeline destino {stage.forward_to_pipeline_id} não encontrado.")
        return None

    target_stg = db.query(SalesPipelineStage).filter(
        SalesPipelineStage.id == stage.forward_to_stage_id,
        SalesPipelineStage.pipeline_id == target_pipe.id,
        SalesPipelineStage.client_id == deal.client_id
    ).first()

    if not target_stg:
        logger.warning(f"⚠️ [CRM AUTO-FORWARD] Etapa destino {stage.forward_to_stage_id} não encontrada no pipeline {target_pipe.id}.")
        return None

    existing_target_deal = db.query(SalesDeal).filter(
        SalesDeal.pipeline_id == target_pipe.id,
        SalesDeal.contact_phone == deal.contact_phone,
        SalesDeal.client_id == deal.client_id
    ).first()

    target_deal_status = "won" if target_stg.stage_type == "won" else ("lost" if target_stg.stage_type == "lost" else "open")

    if existing_target_deal:
        existing_target_deal.stage_id = target_stg.id
        existing_target_deal.status = target_deal_status
        existing_target_deal.updated_at = datetime.now(timezone.utc)
        existing_target_deal.last_interaction_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(existing_target_deal)
        logger.info(
            f"⚡ [CRM AUTO-FORWARD] Contato {deal.contact_phone} ({deal.contact_name}) já possuía deal no pipeline "
            f"'{target_pipe.name}', movido para etapa '{target_stg.name}'."
        )
        return existing_target_deal
    else:
        new_val = target_pipe.default_value or 0.0
        new_deal = SalesDeal(
            client_id=deal.client_id,
            pipeline_id=target_pipe.id,
            stage_id=target_stg.id,
            lead_id=deal.lead_id,
            contact_phone=deal.contact_phone,
            contact_name=deal.contact_name,
            contact_email=deal.contact_email,
            title=f"Oportunidade - {deal.contact_name or deal.contact_phone}",
            product_id=None,
            product_name=target_pipe.product_name,
            channel=deal.channel,
            original_value=new_val,
            value=new_val,
            status=target_deal_status,
            notes=f"Avançado automaticamente da etapa '{stage.name}' do pipeline anterior.",
            last_interaction_at=datetime.now(timezone.utc)
        )
        db.add(new_deal)
        db.commit()
        db.refresh(new_deal)
        logger.info(
            f"⚡ [CRM AUTO-FORWARD] Novo deal criado para {deal.contact_phone} ({deal.contact_name}) no pipeline "
            f"'{target_pipe.name}' na etapa '{target_stg.name}' (R$ {new_val})."
        )
        return new_deal


def process_webhook_lead_for_crm(
    db: Session,
    client_id: int,
    phone: str,
    name: Optional[str] = None,
    email: Optional[str] = None,
    product_name: Optional[str] = None,
    event_type: Optional[str] = None,
    value: Optional[float] = 0.0,
    lead_id: Optional[int] = None,
    platform: Optional[str] = None,
    **kwargs
):
    """
    Hook chamado após processamento de webhook de venda. Cria ou move o deal no pipeline correspondente.
    """
    if not phone:
        return

    digits = "".join(filter(str.isdigit, str(phone)))
    if len(digits) < 8:
        return

    pipelines = []
    if product_name and product_name.strip():
        pname = product_name.strip().lower()
        pipelines = db.query(SalesPipeline).filter(
            SalesPipeline.client_id == client_id,
            func.lower(SalesPipeline.product_name).ilike(f"%{pname}%")
        ).all()

    if not pipelines:
        default_pipe = get_or_create_default_pipeline(db, client_id)
        pipelines = [default_pipe]

    event_norm = (event_type or "").lower().strip()

    for pipe in pipelines:
        stages = db.query(SalesPipelineStage).filter(
            SalesPipelineStage.pipeline_id == pipe.id
        ).order_by(SalesPipelineStage.order_index.asc()).all()

        if not stages:
            stages = create_default_stages(db, pipe.id, client_id)

        target_stage = stages[0]
        deal_status = "open"

        if event_norm in ["compra_aprovada", "approved", "pago", "aprovado"]:
            won_stage = next((s for s in stages if s.stage_type == "won"), stages[-1])
            target_stage = won_stage
            deal_status = "won"
        else:
            matching = next(
                (s for s in stages if s.webhook_event_trigger and event_norm in s.webhook_event_trigger.lower()),
                None
            )
            if matching:
                target_stage = matching

        existing = db.query(SalesDeal).filter(
            SalesDeal.pipeline_id == pipe.id,
            SalesDeal.contact_phone == digits
        ).first()

        if existing:
            existing.stage_id = target_stage.id
            if deal_status == "won":
                existing.status = "won"
            if value and value > 0:
                existing.value = float(value)
            if name:
                existing.contact_name = name
            if email:
                existing.contact_email = email
            if lead_id:
                existing.lead_id = lead_id
            if platform and not getattr(existing, "channel", None):
                existing.channel = platform
            existing.updated_at = datetime.now(timezone.utc)
        else:
            deal_val = float(value or 0.0) if (value and float(value) > 0) else float(pipe.default_value or 0.0)
            new_deal = SalesDeal(
                client_id=client_id,
                pipeline_id=pipe.id,
                stage_id=target_stage.id,
                lead_id=lead_id,
                contact_phone=digits,
                contact_name=name or "Sem Nome",
                contact_email=email,
                channel=platform,
                title=f"Oportunidade - {name or digits}",
                value=deal_val,
                status=deal_status,
                last_interaction_at=datetime.now(timezone.utc)
            )
            db.add(new_deal)

    db.commit()


def process_tag_applied_for_crm(
    db: Session,
    client_id: int,
    phone: str,
    name: Optional[str] = None,
    tag: Optional[str] = None
):
    """
    Hook chamado quando uma etiqueta é aplicada a um contato no Chat ou via Funil.
    """
    if not tag or not phone:
        return

    digits = "".join(filter(str.isdigit, str(phone)))
    if len(digits) < 8:
        return

    tag_norm = tag.strip().lower()

    pipelines = db.query(SalesPipeline).filter(
        SalesPipeline.client_id == client_id,
        SalesPipeline.associated_tags.isnot(None),
        func.lower(SalesPipeline.associated_tags).ilike(f"%{tag_norm}%")
    ).all()

    for pipe in pipelines:
        existing = db.query(SalesDeal).filter(
            SalesDeal.pipeline_id == pipe.id,
            SalesDeal.contact_phone == digits
        ).first()

        if not existing:
            stages = db.query(SalesPipelineStage).filter(
                SalesPipelineStage.pipeline_id == pipe.id
            ).order_by(SalesPipelineStage.order_index.asc()).all()

            if not stages:
                stages = create_default_stages(db, pipe.id, client_id)

            initial_stage = stages[0]
            new_deal = SalesDeal(
                client_id=client_id,
                pipeline_id=pipe.id,
                stage_id=initial_stage.id,
                contact_phone=digits,
                contact_name=name or "Sem Nome",
                title=f"Oportunidade - {name or digits}",
                value=float(pipe.default_value or 0.0),
                status="open",
                last_interaction_at=datetime.now(timezone.utc)
            )
            db.add(new_deal)

    # 2. Verifica colunas (estágios) que possuem gatilho direto por etiqueta da aba de Contatos
    matched_stages = db.query(SalesPipelineStage).filter(
        SalesPipelineStage.client_id == client_id,
        SalesPipelineStage.contact_tag_trigger.isnot(None),
        func.lower(func.trim(SalesPipelineStage.contact_tag_trigger)) == tag_norm
    ).all()

    now_dt = datetime.now(timezone.utc)
    for target_stg in matched_stages:
        pipe = db.query(SalesPipeline).filter(SalesPipeline.id == target_stg.pipeline_id).first()
        deal_status = "won" if target_stg.stage_type == "won" else ("lost" if target_stg.stage_type == "lost" else "open")

        existing = db.query(SalesDeal).filter(
            SalesDeal.pipeline_id == target_stg.pipeline_id,
            SalesDeal.contact_phone == digits
        ).first()

        if existing:
            if existing.stage_id != target_stg.id:
                existing.stage_id = target_stg.id
                existing.stage_entered_at = now_dt
            existing.status = deal_status
            if deal_status == "won" and not existing.won_at:
                existing.won_at = now_dt
            existing.last_interaction_at = now_dt
        else:
            new_deal = SalesDeal(
                client_id=client_id,
                pipeline_id=target_stg.pipeline_id,
                stage_id=target_stg.id,
                contact_phone=digits,
                contact_name=name or "Sem Nome",
                title=f"Oportunidade - {name or digits}",
                product_name=pipe.product_name if pipe else None,
                value=float(pipe.default_value or 0.0) if pipe else 0.0,
                status=deal_status,
                won_at=now_dt if deal_status == "won" else None,
                stage_entered_at=now_dt,
                last_interaction_at=now_dt
            )
            db.add(new_deal)

    db.commit()


def sync_stage_contacts_by_tag(db: Session, client_id: int, stage: SalesPipelineStage) -> dict:
    """
    Sincroniza contatos da aba Contatos (WebhookLead) que possuem a etiqueta configurada
    em `stage.contact_tag_trigger` diretamente para esta coluna do Kanban.
    """
    tag_val = (getattr(stage, "contact_tag_trigger", None) or "").strip()
    if not tag_val:
        return {"created": 0, "moved": 0}

    tag_norm = tag_val.lower()
    pipe = db.query(SalesPipeline).filter(
        SalesPipeline.id == stage.pipeline_id,
        SalesPipeline.client_id == client_id
    ).first()
    if not pipe:
        return {"created": 0, "moved": 0}

    leads = db.query(WebhookLead).filter(
        WebhookLead.client_id == client_id,
        WebhookLead.tags.isnot(None),
        func.lower(WebhookLead.tags).ilike(f"%{tag_norm}%")
    ).all()

    deal_status = "won" if stage.stage_type == "won" else ("lost" if stage.stage_type == "lost" else "open")
    now_dt = datetime.now(timezone.utc)
    created_cnt = 0
    moved_cnt = 0

    for lead in leads:
        lead_tags = {t.strip().lower() for t in (lead.tags or "").split(",") if t.strip()}
        if tag_norm not in lead_tags:
            continue

        digits = "".join(filter(str.isdigit, str(lead.phone or "")))
        if len(digits) < 8:
            continue

        existing = db.query(SalesDeal).filter(
            SalesDeal.pipeline_id == stage.pipeline_id,
            SalesDeal.contact_phone == digits
        ).first()

        if existing:
            if existing.stage_id != stage.id or existing.status != deal_status:
                existing.stage_id = stage.id
                existing.status = deal_status
                existing.stage_entered_at = now_dt
                if deal_status == "won" and not existing.won_at:
                    existing.won_at = now_dt
                moved_cnt += 1
        else:
            new_deal = SalesDeal(
                client_id=client_id,
                pipeline_id=stage.pipeline_id,
                stage_id=stage.id,
                lead_id=lead.id,
                contact_phone=digits,
                contact_name=lead.name or "Sem Nome",
                contact_email=lead.email,
                title=f"Oportunidade - {lead.name or digits}",
                product_name=lead.product_name or pipe.product_name,
                channel=lead.platform,
                value=float(pipe.default_value or 0.0),
                original_value=float(pipe.default_value or 0.0),
                status=deal_status,
                won_at=now_dt if deal_status == "won" else None,
                stage_entered_at=now_dt,
                last_interaction_at=now_dt
            )
            db.add(new_deal)
            created_cnt += 1

    db.commit()
    return {"created": created_cnt, "moved": moved_cnt}


def process_webhook_kanban_trigger(
    db: Session,
    client_id: int,
    mapping: Any,
    phone: str,
    name: Optional[str] = None,
    email: Optional[str] = None,
    platform: Optional[str] = None,
    payload_value: Optional[float] = 0.0,
    purchased_at: Optional[datetime] = None
) -> Optional[SalesDeal]:
    """
    Executa a ação de Kanban de Vendas para um gatilho de webhook configurado.
    Move o contato para a coluna especificada ou cria uma oportunidade se ela ainda não existir,
    utilizando o telefone para busca e desduplicação.
    """
    if not getattr(mapping, "kanban_active", False):
        return None

    if not phone:
        return None

    digits = "".join(filter(str.isdigit, str(phone)))
    if len(digits) < 8:
        return None

    stage_id = getattr(mapping, "kanban_stage_id", None)
    if not stage_id:
        logger.warning(f"⚠️ [CRM_WEBHOOK] Mapeamento #{getattr(mapping, 'id', None)} possui kanban_active=True mas não tem kanban_stage_id.")
        return None

    stage = db.query(SalesPipelineStage).filter(
        SalesPipelineStage.id == stage_id,
        SalesPipelineStage.client_id == client_id
    ).first()

    if not stage:
        logger.warning(f"⚠️ [CRM_WEBHOOK] Estágio {stage_id} não encontrado para client_id {client_id}.")
        return None

    actual_pipeline_id = stage.pipeline_id

    status = "open"
    if stage.stage_type == "won":
        status = "won"
    elif stage.stage_type == "lost" or "desist" in stage.name.lower() or "perdid" in stage.name.lower():
        status = "lost"

    prod_name = getattr(mapping, "kanban_product_name", None)
    cfg_val = getattr(mapping, "kanban_value", 0.0) or 0.0
    deal_val = float(cfg_val) if float(cfg_val) > 0.0 else float(payload_value or 0.0)

    if prod_name and deal_val <= 0.0:
        catalog_prod = db.query(CrmProduct).filter(
            CrmProduct.client_id == client_id,
            func.lower(CrmProduct.name) == prod_name.strip().lower()
        ).first()
        if catalog_prod and catalog_prod.price:
            deal_val = float(catalog_prod.price)

    lost_reason = getattr(mapping, "kanban_lost_reason", None) if status == "lost" else None

    deal = db.query(SalesDeal).filter(
        SalesDeal.client_id == client_id,
        SalesDeal.pipeline_id == actual_pipeline_id,
        or_(
            SalesDeal.contact_phone == digits,
            SalesDeal.contact_phone.like(f"%{digits[-8:]}")
        )
    ).first()

    clean_name = name.strip() if name and name.strip() else None
    clean_email = email.strip() if email and email.strip() else None

    if deal:
        deal.stage_id = stage.id
        deal.status = status
        if clean_name:
            deal.contact_name = clean_name
        if clean_email:
            deal.contact_email = clean_email
        if prod_name:
            deal.product_name = prod_name
        if deal_val > 0.0:
            deal.value = deal_val
        if status == "lost":
            if lost_reason:
                deal.lost_reason = lost_reason
        else:
            deal.lost_reason = None
        if purchased_at:
            deal.purchased_at = purchased_at
        deal.last_interaction_at = datetime.now(timezone.utc)
        deal.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(deal)
        logger.info(f"✅ [CRM_WEBHOOK] Lead {digits} atualizado/movido para estágio '{stage.name}' no pipeline {actual_pipeline_id}.")
        return deal
    else:
        new_deal = SalesDeal(
            client_id=client_id,
            pipeline_id=actual_pipeline_id,
            stage_id=stage.id,
            product_name=prod_name,
            original_value=deal_val,
            contact_phone=digits,
            contact_name=clean_name or digits,
            contact_email=clean_email,
            title=f"Oportunidade - {clean_name or digits}",
            channel=platform or "webhook",
            value=deal_val,
            status=status,
            lost_reason=lost_reason if status == "lost" else None,
            purchased_at=purchased_at,
            last_interaction_at=datetime.now(timezone.utc)
        )
        db.add(new_deal)
        db.commit()
        db.refresh(new_deal)
        logger.info(f"✅ [CRM_WEBHOOK] Novo lead criado no Kanban para {digits} no estágio '{stage.name}' do pipeline {actual_pipeline_id}.")
        return new_deal
