from fastapi import APIRouter

from .common import get_db, META_CATEGORY_PRICES_BRL
from .list_routes import router as list_router, list_dispatches, backfill_dispatch_costs
from .action_routes import (
    router as action_router,
    play_dispatch,
    cancel_dispatch,
    bulk_play_dispatches,
    bulk_delete_dispatches,
)
from .detail_routes import (
    router as detail_router,
    get_record_dispatch_status,
    get_dispatch_contacts,
)

router = APIRouter()
router.include_router(list_router)
router.include_router(action_router)
router.include_router(detail_router)

__all__ = [
    "router",
    "get_db",
    "META_CATEGORY_PRICES_BRL",
    "list_dispatches",
    "backfill_dispatch_costs",
    "play_dispatch",
    "cancel_dispatch",
    "bulk_play_dispatches",
    "bulk_delete_dispatches",
    "get_record_dispatch_status",
    "get_dispatch_contacts",
]
