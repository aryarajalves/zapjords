from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from core.deps import get_db, get_current_user, get_validated_client_id
from core.permissions import require_premium, require_user
from models import BlockedContact, RestingContact, User
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import math
import re

router = APIRouter(prefix="/blocked", tags=["Blocked Contacts"])

# Schemas
class BlockedContactCreate(BaseModel):
    phone: Optional[str] = None
    email: Optional[str] = None
    name: Optional[str] = None
    reason: Optional[str] = None

class BlockedContactResponse(BaseModel):
    id: int
    phone: Optional[str] = None
    email: Optional[str] = None
    name: Optional[str] = None
    reason: Optional[str] = None
    created_at: datetime
    blocked_by_client_name: Optional[str] = None
    
    class Config:
        from_attributes = True

class BulkCheckRequest(BaseModel):
    phones: List[str]

class BulkCheckResponse(BaseModel):
    blocked_phones: List[str]
    resting_phones: List[str] = []

class BulkUnblockRequest(BaseModel):
    ids: List[int]

class BulkBlockRequest(BaseModel):
    contacts: List[BlockedContactCreate]

class BlockedContactPaginatedResponse(BaseModel):
    items: List[BlockedContactResponse]
    total: int
    page: int
    limit: int
    total_pages: int
    reasons: List[str] = []

@router.get("/", response_model=BlockedContactPaginatedResponse)
def list_blocked_contacts(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    search: Optional[str] = Query(None, max_length=2000),
    reason: Optional[str] = Query(None, max_length=200),
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id)
):
    """
    List blocked contacts for the active client (inherited if in a project) with pagination and filters.
    """
    page = max(1, page) if isinstance(page, int) else 1
    limit = max(1, min(limit, 100)) if isinstance(limit, int) else 50
    search = search if isinstance(search, str) else None
    reason = reason if isinstance(reason, str) else None

    from models import Client
    client = db.query(Client).filter(Client.id == client_id).first()

    if client and client.project_id:
        sibling_clients = db.query(Client.id).filter(Client.project_id == client.project_id).all()
        client_ids = [c.id for c in sibling_clients]
        base_filter = BlockedContact.client_id.in_(client_ids)
    else:
        base_filter = BlockedContact.client_id == client_id

    query = db.query(BlockedContact).filter(base_filter)

    if reason and reason.strip():
        query = query.filter(BlockedContact.reason.ilike(f"%{reason.strip()}%"))

    if search and search.strip():
        clean_search = search.strip()
        if re.search(r"[\n, ]", clean_search):
            tokens = [re.sub(r"\D", "", t) for t in re.split(r"[\n, ]+", clean_search) if t.strip()]
            tokens = [t for t in tokens if t][:50]
            if tokens:
                phone_conds = []
                for t in tokens:
                    suf = t[-8:] if len(t) >= 8 else t
                    phone_conds.append(BlockedContact.phone.like(f"%{suf}"))
                query = query.filter(or_(*phone_conds))
        else:
            term = f"%{clean_search}%"
            conds = [
                BlockedContact.reason.ilike(term),
                BlockedContact.name.ilike(term),
                BlockedContact.email.ilike(term),
                BlockedContact.phone.ilike(term),
            ]
            digits = re.sub(r"\D", "", clean_search)
            if len(digits) >= 8:
                conds.append(BlockedContact.phone.like(f"%{digits[-8:]}"))
            query = query.filter(or_(*conds))

    total = query.count()
    items = (
        query.order_by(BlockedContact.created_at.desc(), BlockedContact.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    reason_rows = (
        db.query(BlockedContact.reason)
        .filter(base_filter, BlockedContact.reason.isnot(None), BlockedContact.reason != "")
        .distinct()
        .all()
    )
    reasons = sorted({r[0].strip() for r in reason_rows if r and r[0] and r[0].strip()})
    total_pages = max(1, math.ceil(total / limit)) if limit else 1

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "reasons": reasons,
    }

@router.post("/", response_model=BlockedContactResponse, status_code=status.HTTP_201_CREATED)
def block_contact(
    data: BlockedContactCreate,
    current_user: User = Depends(require_premium),
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id)
):
    """
    Block a phone number or email address with strict channel isolation.
    """
    from models import Client
    client = db.query(Client).filter(Client.id == client_id).first()
    client_ids = [client_id]
    if client and client.project_id:
        sibling_clients = db.query(Client.id).filter(Client.project_id == client.project_id).all()
        client_ids = [c.id for c in sibling_clients]

    clean_phone = None
    clean_email = None

    if data.email:
        clean_email = data.email.strip().lower()
        if "@" not in clean_email or len(clean_email) < 5:
            raise HTTPException(status_code=400, detail="E-mail inválido informado.")
        
        exists_email = db.query(BlockedContact).filter(
            BlockedContact.client_id.in_(client_ids),
            func.lower(BlockedContact.email) == clean_email
        ).first()
        if exists_email:
            raise HTTPException(status_code=400, detail=f"O e-mail '{clean_email}' já está bloqueado na blacklist.")

    if data.phone:
        clean_phone = "".join(filter(str.isdigit, data.phone))
        if clean_phone:
            suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
            exists_phone = db.query(BlockedContact).filter(
                BlockedContact.client_id.in_(client_ids),
                BlockedContact.phone.like(f"%{suffix}")
            ).first()
            if exists_phone:
                raise HTTPException(status_code=400, detail=f"Este número (ou final {suffix}) já está bloqueado.")

    if not clean_phone and not clean_email:
        raise HTTPException(status_code=400, detail="Informe pelo menos um telefone ou um e-mail para bloquear.")

    new_block = BlockedContact(
        client_id=client_id,
        phone=clean_phone,
        email=clean_email,
        name=data.name,
        reason=data.reason or "Manual"
    )
    db.add(new_block)
    db.commit()
    db.refresh(new_block)
    return new_block

@router.post("/check_bulk", response_model=BulkCheckResponse)
def check_bulk_blocked(
    data: BulkCheckRequest,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id)
):
    """
    Receives a list of phone numbers and returns which ones are blocked (inherited if in a project).
    Uses 'last 8 digits' comparison logic.
    """
    from models import Client
    client = db.query(Client).filter(Client.id == client_id).first()
    client_ids = [client_id]
    if client and client.project_id:
        sibling_clients = db.query(Client.id).filter(Client.project_id == client.project_id).all()
        client_ids = [c.id for c in sibling_clients]

    # 1. Fetch ALL blocked contacts for this client / project siblings
    blocked_entries = db.query(BlockedContact.phone).filter(
        BlockedContact.client_id.in_(client_ids)
    ).all()
    
    # 2. Fetch active resting contacts
    now = datetime.utcnow()
    resting_entries = db.query(RestingContact.phone).filter(
        RestingContact.client_id.in_(client_ids),
        RestingContact.expires_at > now
    ).all()

    # 3. Create sets of suffixes (last 8 digits) from the DB
    permanent_suffixes = {b.phone[-8:] for b in blocked_entries if len(b.phone) >= 8}
    resting_only_suffixes = {
        r.phone[-8:] for r in resting_entries
        if len(r.phone) >= 8 and r.phone[-8:] not in permanent_suffixes
    }
    blocked_suffixes = permanent_suffixes | resting_only_suffixes

    blocked_found = []
    resting_found = []

    # 4. Check input phones
    for original_phone in data.phones:
        # Normalize to get digits
        digits = "".join(filter(str.isdigit, original_phone))

        if len(digits) >= 8:
            suffix = digits[-8:]
            if suffix in blocked_suffixes:
                blocked_found.append(original_phone)
                if suffix in resting_only_suffixes:
                    resting_found.append(original_phone)

    # Return the ORIGINAL strings sent by frontend so it can identify and remove them
    return {"blocked_phones": blocked_found, "resting_phones": resting_found}

@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def unblock_contact(
    contact_id: int,
    current_user: User = Depends(require_premium),
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id)
):
    """
    Unblock a contact.
    """
    contact = db.query(BlockedContact).filter(
        BlockedContact.id == contact_id,
        BlockedContact.client_id == client_id # Security/Context check
    ).first()
    
    if not contact:
        raise HTTPException(status_code=404, detail="Contato não encontrado na lista de bloqueio.")
    
    db.delete(contact)
    db.commit()
    return None

@router.delete("/by_phone/{phone}", status_code=status.HTTP_204_NO_CONTENT)
def unblock_contact_by_phone(
    phone: str,
    current_user: User = Depends(require_premium),
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id)
):
    """
    Unblock a contact by phone number.
    """
    clean_phone = "".join(filter(str.isdigit, phone))
    if not clean_phone:
        raise HTTPException(status_code=400, detail="Número de telefone inválido.")
        
    suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone
    
    from models import Client
    client = db.query(Client).filter(Client.id == client_id).first()
    client_ids = [client_id]
    if client and client.project_id:
        sibling_clients = db.query(Client.id).filter(Client.project_id == client.project_id).all()
        client_ids = [c.id for c in sibling_clients]

    contacts = db.query(BlockedContact).filter(
        BlockedContact.client_id.in_(client_ids),
        BlockedContact.phone.like(f"%{suffix}")
    ).all()

    resting_contacts = db.query(RestingContact).filter(
        RestingContact.client_id.in_(client_ids),
        RestingContact.phone.like(f"%{suffix}")
    ).all()

    if not contacts and not resting_contacts:
        raise HTTPException(status_code=404, detail="Contato não encontrado na lista de bloqueio.")

    for c in contacts:
        db.delete(c)
    for r in resting_contacts:
        db.delete(r)
    db.commit()
    return None

@router.post("/unblock_bulk")
def unblock_bulk(
    data: BulkUnblockRequest,
    current_user: User = Depends(require_premium),
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id)
):
    """
    Unblock multiple contacts at once.
    """
    deleted_count = db.query(BlockedContact).filter(
        BlockedContact.id.in_(data.ids),
        BlockedContact.client_id == client_id
    ).delete(synchronize_session=False)
    
    db.commit()
    return {"deleted_count": deleted_count}

@router.post("/block_bulk")
def block_bulk(
    data: BulkBlockRequest,
    current_user: User = Depends(require_premium),
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id)
):
    """
    Block multiple contacts at once. Includes cleaning and suffix deduplication.
    """

    
    # Get current suffixes to prevent duplicates
    existing = db.query(BlockedContact.phone).filter(BlockedContact.client_id == client_id).all()
    existing_suffixes = {p.phone[-8:] for p in existing if len(p.phone) >= 8}
    
    success_count = 0
    already_count = 0
    
    new_entries = []
    seen_in_batch = set()
    
    for c in data.contacts:
        clean_phone = "".join(filter(str.isdigit, c.phone))
        if not clean_phone or len(clean_phone) < 8:
            continue
            
        suffix = clean_phone[-8:]
        if suffix in existing_suffixes or suffix in seen_in_batch:
            already_count += 1
            continue
            
        seen_in_batch.add(suffix)
        new_entries.append(BlockedContact(
            client_id=client_id,
            phone=clean_phone,
            name=c.name,
            reason=c.reason or "Importação"
        ))
        success_count += 1
        
    if new_entries:
        db.bulk_save_objects(new_entries)

        # Marca (em vez de apagar) as mensagens com falha desses telefones agora bloqueados —
        # o relatório de falhas continua mostrando o contato normalmente, só que travado
        # (failure_resolution='blocked'), sem poder repetir a ação nele. Os contadores do
        # trigger (total_failed/total_contacts) não são mais alterados: a falha aconteceu
        # de verdade e continua contando no histórico.
        from models.trigger import MessageStatus

        now = datetime.utcnow()
        for entry in new_entries:
            clean_phone = entry.phone
            suffix = clean_phone[-8:] if len(clean_phone) >= 8 else clean_phone

            db.query(MessageStatus).filter(
                MessageStatus.status == 'failed',
                MessageStatus.phone_number.like(f"%{suffix}")
            ).update({
                MessageStatus.failure_resolution: 'blocked',
                MessageStatus.failure_resolved_at: now
            }, synchronize_session=False)

        db.commit()
        
    return {
        "success_count": success_count,
        "already_blocked_count": already_count
    }
