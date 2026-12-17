import math
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

import models, schemas
from core.deps import get_current_user, get_validated_client_id
from core.logger import logger
from database import SessionLocal
from models.auth import User
from models.trigger import HotLead
from services.hot_leads_service import (
    MANUAL_FUNNEL_ID,
    MANUAL_NODE_ID,
    get_eligible_sellers,
    normalize_phone,
    pick_seller_id,
    publish_hot_lead_event,
    serialize_hot_lead,
)

router = APIRouter(prefix="/hot-leads", tags=["HotLeads"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/sellers")
def list_sellers(
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # Buscar vendedores que possuem o x_client_id associado em accessible_clients
    sellers = db.query(User).join(User.accessible_clients).filter(
        models.Client.id == x_client_id,
        User.role == "vendedor",
        User.is_active == True
    ).all()
    return [
        {
            "id": s.id,
            "email": s.email,
            "full_name": s.full_name or s.email
        }
        for s in sellers
    ]

@router.get("", response_model=schemas.HotLeadListResponse)
def list_hot_leads(
    page: int = Query(1, ge=1),
    limit: int = Query(18, ge=1, le=100),
    search: Optional[str] = Query(None, max_length=200),
    priority: Optional[str] = Query(None, max_length=50),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    page = max(1, page) if isinstance(page, int) else 1
    limit = max(1, min(limit, 100)) if isinstance(limit, int) else 18
    search = search if isinstance(search, str) else None
    priority = priority if isinstance(priority, str) else None

    query = db.query(HotLead).options(joinedload(HotLead.assigned_user)).filter(
        HotLead.client_id == x_client_id
    )

    # Regra de Segurança: Vendedores só enxergam seus próprios leads atribuídos ou não atribuídos
    if current_user.role == "vendedor":
        query = query.filter(
            or_(
                HotLead.assigned_user_id == current_user.id,
                HotLead.assigned_user_id.is_(None)
            )
        )

    if priority and priority.strip() and priority.strip().lower() != "all":
        query = query.filter(HotLead.priority == priority.strip())

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                HotLead.contact_name.ilike(term),
                HotLead.contact_phone.ilike(term),
                HotLead.alert_name.ilike(term),
            )
        )

    total = query.count()
    leads = (
        query.order_by(HotLead.created_at.desc(), HotLead.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    items = []
    for lead in leads:
        assigned_user_name = None
        if lead.assigned_user:
            assigned_user_name = lead.assigned_user.full_name or lead.assigned_user.email

        items.append(schemas.HotLead(
            id=lead.id,
            client_id=lead.client_id,
            contact_name=lead.contact_name,
            contact_phone=lead.contact_phone,
            alert_name=lead.alert_name,
            priority=lead.priority,
            context_message=lead.context_message,
            assigned_user_id=lead.assigned_user_id,
            assigned_user_name=assigned_user_name,
            created_at=lead.created_at,
            updated_at=lead.updated_at
        ))

    total_pages = max(1, math.ceil(total / limit)) if limit else 1
    return schemas.HotLeadListResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )

def _find_lead_by_phone(db: Session, client_id: int, phone: str) -> Optional[HotLead]:
    """Busca o lead quente mais recente do contato, comparando só os dígitos do telefone."""
    digits = normalize_phone(phone)
    if len(digits) < 8:
        return None
    candidates = (
        db.query(HotLead).options(joinedload(HotLead.assigned_user))
        .filter(HotLead.client_id == client_id, HotLead.contact_phone.ilike(f"%{digits[-8:]}%"))
        .order_by(HotLead.created_at.desc(), HotLead.id.desc())
        .limit(20)
        .all()
    )
    return next((c for c in candidates if normalize_phone(c.contact_phone) == digits), None)


@router.get("/by-phone")
def get_hot_lead_by_phone(
    phone: str = Query(..., min_length=8, max_length=30),
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Retorna o lead quente do contato (ou null) para o menu da conversa no Atendimento."""
    lead = _find_lead_by_phone(db, x_client_id, phone)
    if not lead:
        return {"lead": None}
    return {"lead": serialize_hot_lead(lead)}


@router.get("/phone-map")
def get_hot_lead_phone_map(
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Telefones (só dígitos) que são lead quente e sua prioridade, para o selo no Atendimento."""
    query = db.query(HotLead.contact_phone, HotLead.priority).filter(HotLead.client_id == x_client_id)
    if current_user.role == "vendedor":
        query = query.filter(or_(HotLead.assigned_user_id == current_user.id, HotLead.assigned_user_id.is_(None)))
    rows = query.order_by(HotLead.created_at.desc(), HotLead.id.desc()).limit(5000).all()

    items = {}
    for phone, priority in rows:
        digits = normalize_phone(phone)
        if digits and digits not in items:  # mantém o lead mais recente do contato
            items[digits] = priority
    return {"items": [{"phone": p, "priority": pr} for p, pr in items.items()]}


@router.post("/manual")
def mark_hot_lead_manually(
    data: schemas.HotLeadManualMark,
    background_tasks: BackgroundTasks,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Marca o contato como Lead Quente pelo menu da conversa (ou muda a prioridade se já for)."""
    phone = normalize_phone(data.contact_phone)
    if len(phone) < 8:
        raise HTTPException(status_code=400, detail="Telefone do contato inválido")

    existing = _find_lead_by_phone(db, x_client_id, phone)
    if existing:
        if current_user.role == "vendedor" and existing.assigned_user_id not in (None, current_user.id):
            raise HTTPException(status_code=403, detail="Este lead quente está atribuído a outro vendedor")
        existing.priority = data.priority
        db.commit()
        db.refresh(existing)
        payload = serialize_hot_lead(existing)
        logger.info(f"Lead Quente {existing.id} (cliente {x_client_id}) teve a prioridade alterada para {data.priority} pelo usuário {current_user.id}")
        background_tasks.add_task(publish_hot_lead_event, "hot_lead_updated", payload)
        return {"lead": payload, "created": False}

    # Vendedor que marca fica com o lead; admin distribui no rodízio dos vendedores ativos
    if current_user.role == "vendedor":
        assigned_user_id = current_user.id
    else:
        sellers = get_eligible_sellers(db, x_client_id)
        assigned_user_id = pick_seller_id(db, x_client_id, MANUAL_FUNNEL_ID, MANUAL_NODE_ID, sellers)

    lead = HotLead(
        client_id=x_client_id,
        contact_name=(data.contact_name or "").strip() or phone,
        contact_phone=phone,
        alert_name="Marcado no Atendimento",
        priority=data.priority,
        context_message=None,
        assigned_user_id=assigned_user_id,
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)
    payload = serialize_hot_lead(lead)
    logger.info(f"Lead Quente {lead.id} criado manualmente no Atendimento (cliente {x_client_id}, prioridade {data.priority}, vendedor {assigned_user_id})")
    background_tasks.add_task(publish_hot_lead_event, "new_hot_lead", payload)
    return {"lead": payload, "created": True}


@router.put("/{lead_id}", response_model=schemas.HotLead)
def update_hot_lead(
    lead_id: int,
    data: schemas.HotLeadUpdate,
    background_tasks: BackgroundTasks,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    lead = db.query(HotLead).filter(
        HotLead.id == lead_id,
        HotLead.client_id == x_client_id
    ).first()

    if not lead:
        raise HTTPException(status_code=404, detail="Lead Quente não encontrado")

    # Restringir que vendedor edite leads alheios ou altere atribuição
    if current_user.role == "vendedor" and lead.assigned_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Acesso negado para este lead")

    if data.priority is not None:
        lead.priority = data.priority

    if data.assigned_user_id is not None and current_user.role != "vendedor":
        # Validar se o vendedor atribuído pertence ao cliente
        seller = db.query(User).join(User.accessible_clients).filter(
            User.id == data.assigned_user_id,
            models.Client.id == x_client_id,
            User.role == "vendedor"
        ).first()
        if not seller:
            raise HTTPException(status_code=400, detail="Vendedor inválido para este cliente")
        lead.assigned_user_id = data.assigned_user_id

    db.commit()
    db.refresh(lead)
    background_tasks.add_task(publish_hot_lead_event, "hot_lead_updated", serialize_hot_lead(lead))

    assigned_user_name = None
    if lead.assigned_user:
        assigned_user_name = lead.assigned_user.full_name or lead.assigned_user.email

    return schemas.HotLead(
        id=lead.id,
        client_id=lead.client_id,
        contact_name=lead.contact_name,
        contact_phone=lead.contact_phone,
        alert_name=lead.alert_name,
        priority=lead.priority,
        context_message=lead.context_message,
        assigned_user_id=lead.assigned_user_id,
        assigned_user_name=assigned_user_name,
        created_at=lead.created_at,
        updated_at=lead.updated_at
    )

@router.delete("/{lead_id}")
def delete_hot_lead(
    lead_id: int,
    background_tasks: BackgroundTasks,
    x_client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    lead = db.query(HotLead).filter(
        HotLead.id == lead_id,
        HotLead.client_id == x_client_id
    ).first()

    if not lead:
        raise HTTPException(status_code=404, detail="Lead Quente não encontrado")

    # Apenas administradores ou usuários padrão (não vendedores) podem deletar leads
    if current_user.role == "vendedor":
        raise HTTPException(status_code=403, detail="Vendedores não possuem permissão para excluir leads")

    deleted_phone = normalize_phone(lead.contact_phone)
    db.delete(lead)
    db.commit()
    background_tasks.add_task(publish_hot_lead_event, "hot_lead_deleted", {"id": lead_id, "client_id": x_client_id, "contact_phone": deleted_phone})
    return {"message": "Lead Quente excluído com sucesso"}
