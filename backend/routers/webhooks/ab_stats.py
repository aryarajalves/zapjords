import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

import models
from core.deps import get_current_user, get_db, get_validated_client_id
from services.webhook_automation.ab_test import compute_webhook_mapping_ab_stats
from services.webhook_automation.stress_ab_report import compute_stress_ab_report

router = APIRouter()


@router.get("/mappings/{mapping_id}/ab-stats", summary="Placar Comparativo do Teste A/B de um Gatilho de Webhook")
async def get_webhook_mapping_ab_stats(
    mapping_id: int,
    days: Optional[int] = Query(None, ge=1, le=365),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    mapping = (
        db.query(models.WebhookEventMapping)
        .join(models.WebhookIntegration, models.WebhookIntegration.id == models.WebhookEventMapping.integration_id)
        .filter(
            models.WebhookEventMapping.id == mapping_id,
            models.WebhookIntegration.client_id == client_id,
        )
        .first()
    )
    if not mapping:
        raise HTTPException(status_code=404, detail="Gatilho de webhook não encontrado")

    return compute_webhook_mapping_ab_stats(db, mapping, client_id, days=days)


@router.get("/{integration_id}/stress-ab-report", summary="Distribuição A/B dos disparos simulados do Teste de Escala")
async def get_stress_ab_report(
    integration_id: str,
    since: Optional[datetime] = Query(None, description="Início do teste (ISO 8601). Padrão: última 1h"),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    try:
        integration_uuid = uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID de integração inválido")

    integration = (
        db.query(models.WebhookIntegration)
        .filter(models.WebhookIntegration.id == integration_uuid, models.WebhookIntegration.client_id == client_id)
        .first()
    )
    if not integration:
        raise HTTPException(status_code=404, detail="Integração não encontrada")

    now = datetime.now(timezone.utc)
    if since is None:
        since = now - timedelta(hours=1)
    elif since.tzinfo is None:
        since = since.replace(tzinfo=timezone.utc)
    if since < now - timedelta(days=7):
        since = now - timedelta(days=7)

    return compute_stress_ab_report(db, integration, client_id, since)
