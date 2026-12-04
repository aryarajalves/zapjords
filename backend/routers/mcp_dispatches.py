"""
Aprovação humana (opção A) dos disparos em massa preparados via MCP.

Somente usuários logados (JWT) — chaves de API são recusadas para que nenhuma
chave aprove o próprio disparo. Montado dentro do router de /api-keys.
"""
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

import models
from core.deps import get_db, get_current_user, get_validated_client_id
from core.api_key_auth import exigir_sessao_de_usuario
from services.mcp_servidor import disparo_rascunho as rascunhos

router = APIRouter(prefix="/mcp/dispatches", dependencies=[Depends(exigir_sessao_de_usuario)])


def _buscar(db: Session, client_id: int, draft_id: int):
    rascunho = db.query(models.McpDispatchDraft).filter(
        models.McpDispatchDraft.id == draft_id,
        models.McpDispatchDraft.client_id == client_id,
    ).first()
    if not rascunho:
        raise HTTPException(status_code=404, detail="Rascunho de disparo não encontrado.")
    return rascunho


def _erro(e: ValueError):
    status = 403 if isinstance(e, rascunhos.SemPermissaoDisparo) else 400
    return HTTPException(status_code=status, detail=str(e))


@router.get("", summary="Listar disparos preparados via MCP")
def list_mcp_dispatches(
    status: Optional[str] = Query("pending_approval", description="pending_approval, approved, rejected, cancelled, expired ou all"),
    limit: int = Query(50, ge=1, le=100),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    consulta = db.query(models.McpDispatchDraft).filter(models.McpDispatchDraft.client_id == client_id)
    if status in ("pending_approval", "expired"):
        consulta = consulta.filter(models.McpDispatchDraft.status.in_(["pending_approval", "expired"]))
    elif status and status != "all":
        consulta = consulta.filter(models.McpDispatchDraft.status == status)
    itens = []
    for r in consulta.order_by(models.McpDispatchDraft.created_at.desc(), models.McpDispatchDraft.id.desc()).limit(limit).all():
        rascunhos.expirar_se_preciso(db, r)
        if status not in (None, "all") and r.status != status:
            continue
        itens.append(rascunhos.resumo(r, completo=True))
    return itens


@router.get("/pending-count", summary="Quantidade de disparos aguardando aprovação")
def count_pending_mcp_dispatches(
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    pendentes = db.query(models.McpDispatchDraft).filter(
        models.McpDispatchDraft.client_id == client_id,
        models.McpDispatchDraft.status == rascunhos.PENDENTE,
    ).all()
    total = sum(0 if rascunhos.expirar_se_preciso(db, r) else 1 for r in pendentes)
    return {"pending": total}


@router.post("/{draft_id}/approve", summary="Aprovar disparo preparado via MCP")
def approve_mcp_dispatch(
    draft_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    rascunho = _buscar(db, client_id, draft_id)
    try:
        disparo = rascunhos.aprovar_humano(db, rascunho, current_user)
    except ValueError as e:
        raise _erro(e)
    return {**rascunhos.resumo(rascunho, completo=True), "status_disparo": disparo.status}


@router.post("/{draft_id}/reject", summary="Rejeitar disparo preparado via MCP")
def reject_mcp_dispatch(
    draft_id: int,
    payload: Optional[dict] = Body(None),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    rascunho = _buscar(db, client_id, draft_id)
    try:
        rascunhos.rejeitar_humano(db, rascunho, current_user, (payload or {}).get("reason"))
    except ValueError as e:
        raise _erro(e)
    return rascunhos.resumo(rascunho, completo=True)
