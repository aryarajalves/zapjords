import math

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from core.deps import get_db
from core.logger import logger
from core.permissions import require_super_admin
import models
from schemas_domain.system_audit import UiAuditReportPayload
from services.system_health_audit_service import (
    attach_ui_audit_report,
    run_platform_audit,
    serialize_audit,
)

router = APIRouter(prefix="/system-audit", tags=["System Health Audit"])


@router.post("/run", summary="Executar auditoria completa de backend da plataforma")
def run_audit(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_super_admin),
):
    return run_platform_audit(db, triggered_by_user_id=current_user.id, trigger_type="manual")


@router.patch("/history/{audit_id}/ui-audit", summary="Anexar relatório de varredura de telas e botões (UI)")
def attach_ui_audit(
    audit_id: int,
    payload: UiAuditReportPayload,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_super_admin),
):
    audit = db.query(models.SystemHealthAudit).filter(models.SystemHealthAudit.id == audit_id).first()
    if not audit:
        raise HTTPException(status_code=404, detail="Registro de auditoria não encontrado.")
    return attach_ui_audit_report(db, audit, payload)


@router.get("/history", summary="Listar histórico paginado de auditorias da plataforma")
def list_audit_history(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_super_admin),
):
    base_q = db.query(models.SystemHealthAudit)
    total = int(base_q.count() or 0)
    total_pages = max(1, math.ceil(total / limit)) if total else 1
    items = (
        base_q.order_by(models.SystemHealthAudit.created_at.desc(), models.SystemHealthAudit.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return {
        "items": [serialize_audit(item) for item in items],
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.delete("/history/{audit_id}", summary="Excluir registro do histórico de auditorias")
def delete_audit_history(
    audit_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_super_admin),
):
    audit = db.query(models.SystemHealthAudit).filter(models.SystemHealthAudit.id == audit_id).first()
    if not audit:
        raise HTTPException(status_code=404, detail="Registro de auditoria não encontrado.")
    db.delete(audit)
    db.commit()
    logger.info(f"🗑️ [SYSTEM_AUDIT] Registro de auditoria #{audit_id} excluído por user_id={current_user.id}")
    return {"status": "deleted", "id": audit_id}
