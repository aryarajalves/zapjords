from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import models
from core.deps import get_current_user, get_db, get_validated_client_id
from services.bulk_ab_test import compute_ab_test_stats

router = APIRouter()


@router.get("/{trigger_id}/ab-stats", summary="Placar Comparativo do Teste A/B de um Disparo")
async def get_trigger_ab_stats(
    trigger_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    trigger = (
        db.query(models.ScheduledTrigger)
        .filter(
            models.ScheduledTrigger.id == trigger_id,
            models.ScheduledTrigger.client_id == client_id,
        )
        .first()
    )
    if not trigger:
        raise HTTPException(status_code=404, detail="Disparo não encontrado")

    stats = compute_ab_test_stats(db, trigger.id, getattr(trigger, "ab_test_config", None))
    if not stats:
        return {"enabled": False, "trigger_id": trigger.id, "variants": []}
    return stats
