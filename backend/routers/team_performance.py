"""
Router para análise e métricas de desempenho da equipe / vendedores e Agente de IA.
Acesso restrito exclusivamente para administradores (super_admin e admin).
"""
from datetime import datetime, timezone, timedelta, time
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import or_

from core.deps import get_db, get_validated_client_id
from core.permissions import require_admin
from core.logger import logger
from models.auth import User
from models.client import Client
from services.team_performance_service import (
    compute_performance_data,
    get_ai_label,
    list_conversation_labels,
    set_ai_label,
)

router = APIRouter(prefix="/team-performance", tags=["Team Performance"])

# Fuso horário padrão de Brasília (UTC-3)
TZ_BRASILIA = timezone(timedelta(hours=-3))


class AiLabelConfigPayload(BaseModel):
    ai_label: Optional[str] = Field(None, max_length=100, description="Etiqueta que identifica conversas respondidas pela IA")


def get_date_range_brasilia(
    period: str,
    start_date_str: Optional[str] = None,
    end_date_str: Optional[str] = None
) -> tuple[datetime, datetime]:
    """
    Retorna tupla (start_dt_utc, end_dt_utc) calculada com base no horário de Brasília.
    """
    now_bsb = datetime.now(TZ_BRASILIA)
    today_start_bsb = datetime.combine(now_bsb.date(), time.min).replace(tzinfo=TZ_BRASILIA)

    if period == "today":
        start_bsb = today_start_bsb
        end_bsb = now_bsb
    elif period == "7days":
        start_bsb = (now_bsb - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
        end_bsb = now_bsb
    elif period == "30days":
        start_bsb = (now_bsb - timedelta(days=29)).replace(hour=0, minute=0, second=0, microsecond=0)
        end_bsb = now_bsb
    elif period == "this_month":
        start_bsb = today_start_bsb.replace(day=1)
        end_bsb = now_bsb
    elif period == "custom" and start_date_str:
        try:
            parsed_start = datetime.strptime(start_date_str[:10], "%Y-%m-%d").date()
            start_bsb = datetime.combine(parsed_start, time.min).replace(tzinfo=TZ_BRASILIA)
            if end_date_str:
                parsed_end = datetime.strptime(end_date_str[:10], "%Y-%m-%d").date()
                end_bsb = datetime.combine(parsed_end, time.max).replace(tzinfo=TZ_BRASILIA)
            else:
                end_bsb = now_bsb
        except Exception as e:
            logger.warning(f"Erro ao parsear datas customizadas: {e}. Usando hoje como fallback.")
            start_bsb = today_start_bsb
            end_bsb = now_bsb
    else:
        start_bsb = today_start_bsb
        end_bsb = now_bsb

    return start_bsb.astimezone(timezone.utc), end_bsb.astimezone(timezone.utc)


@router.get("/ai-config", summary="Obter etiqueta configurada para o Agente de IA")
async def get_ai_performance_config(
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin),
):
    try:
        return {
            "ai_label": get_ai_label(db, client_id),
            "available_labels": list_conversation_labels(db, client_id),
        }
    except Exception as e:
        logger.error(f"Erro ao carregar configuração de etiqueta IA (client_id={client_id}): {e}")
        raise HTTPException(status_code=500, detail="Erro ao carregar configuração da etiqueta de IA.")


@router.put("/ai-config", summary="Salvar etiqueta que identifica conversas do Agente de IA")
async def update_ai_performance_config(
    payload: AiLabelConfigPayload,
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin),
):
    try:
        saved = set_ai_label(db, client_id, payload.ai_label)
        return {
            "status": "success",
            "ai_label": saved,
        }
    except Exception as e:
        logger.error(f"Erro ao salvar configuração de etiqueta IA (client_id={client_id}): {e}")
        raise HTTPException(status_code=500, detail="Erro ao salvar configuração da etiqueta de IA.")


@router.get("/sellers", summary="Listar vendedores/atendentes da equipe")
async def list_team_sellers(
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin)
):
    try:
        from sqlalchemy import case

        role_priority = case(
            (User.role == "super_admin", 0),
            (User.role == "admin", 1),
            else_=2,
        )
        users = (
            db.query(User)
            .filter(
                or_(
                    User.client_id == client_id,
                    User.accessible_clients.any(Client.id == client_id)
                )
            )
            .order_by(role_priority.asc(), User.full_name.asc(), User.email.asc(), User.id.asc())
            .all()
        )

        sellers = [
            {
                "id": u.id,
                "full_name": u.full_name or u.email.split("@")[0],
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active
            }
            for u in users
        ]
        return {"sellers": sellers}
    except Exception as e:
        logger.error(f"Erro ao listar membros da equipe (client_id={client_id}): {e}")
        raise HTTPException(status_code=500, detail="Erro ao carregar lista de atendentes.")


@router.get("/summary", summary="Métricas de desempenho da equipe e Agente de IA")
async def get_performance_summary(
    seller_id: Optional[int] = Query(None, description="Filtrar por vendedor específico"),
    actor_type: str = Query("all", description="all, human ou ai"),
    period: str = Query("today", description="today, 7days, 30days, this_month, custom"),
    start_date: Optional[str] = Query(None, description="Data início customizada (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="Data fim customizada (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin)
):
    try:
        norm_actor = actor_type if actor_type in ("all", "human", "ai") else "all"
        ai_label = get_ai_label(db, client_id)

        dt_today_start, dt_today_end = get_date_range_brasilia("today")
        dt_7d_start, dt_7d_end = get_date_range_brasilia("7days")
        dt_month_start, dt_month_end = get_date_range_brasilia("this_month")
        dt_selected_start, dt_selected_end = get_date_range_brasilia(period, start_date, end_date)

        def build_card(start_dt: datetime, end_dt: datetime):
            res = compute_performance_data(
                db=db,
                client_id=client_id,
                dt_start=start_dt,
                dt_end=end_dt,
                ai_label=ai_label,
                actor_type=norm_actor,
                seller_id=seller_id,
            )
            return {
                "unique_contacts": res["unique_contacts"],
                "total_messages": res["total_messages"],
                **res["time_metrics"],
            }

        selected_res = compute_performance_data(
            db=db,
            client_id=client_id,
            dt_start=dt_selected_start,
            dt_end=dt_selected_end,
            ai_label=ai_label,
            actor_type=norm_actor,
            seller_id=seller_id,
        )

        return {
            "period": period,
            "start_date": dt_selected_start.isoformat(),
            "end_date": dt_selected_end.isoformat(),
            "selected_seller_id": seller_id,
            "actor_type": norm_actor,
            "ai_label": ai_label,
            "metrics": {
                "today": build_card(dt_today_start, dt_today_end),
                "this_week": build_card(dt_7d_start, dt_7d_end),
                "this_month": build_card(dt_month_start, dt_month_end),
                "selected_period": {
                    "unique_contacts": selected_res["unique_contacts"],
                    "total_messages": selected_res["total_messages"],
                    **selected_res["time_metrics"],
                },
            },
            "response_comparison": {
                "human": selected_res["human_time_metrics"],
                "ai": selected_res["ai_time_metrics"],
            },
            "sellers_breakdown": selected_res["sellers_breakdown"],
        }
    except Exception as e:
        logger.error(f"Erro ao calcular resumo de desempenho da equipe: {e}")
        raise HTTPException(status_code=500, detail="Erro interno ao gerar métricas da equipe.")


@router.get("/contacts", summary="Listar contatos conversados no período com tempos de resposta")
async def list_attended_contacts(
    seller_id: Optional[int] = Query(None, description="Filtrar por vendedor"),
    actor_type: str = Query("all", description="all, human ou ai"),
    period: str = Query("today", description="today, 7days, 30days, this_month, custom"),
    start_date: Optional[str] = Query(None, description="Data início customizada (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="Data fim customizada (YYYY-MM-DD)"),
    search: Optional[str] = Query(None, description="Buscar por nome ou telefone do contato"),
    page: int = Query(1, ge=1, description="Número da página"),
    page_size: int = Query(15, ge=1, le=100, description="Itens por página"),
    db: Session = Depends(get_db),
    client_id: int = Depends(get_validated_client_id),
    current_user: User = Depends(require_admin)
):
    try:
        norm_actor = actor_type if actor_type in ("all", "human", "ai") else "all"
        ai_label = get_ai_label(db, client_id)
        dt_start, dt_end = get_date_range_brasilia(period, start_date, end_date)

        res = compute_performance_data(
            db=db,
            client_id=client_id,
            dt_start=dt_start,
            dt_end=dt_end,
            ai_label=ai_label,
            actor_type=norm_actor,
            seller_id=seller_id,
        )

        entries = res["contact_entries"]
        if search and search.strip():
            term = search.strip().lower()
            entries = [
                item for item in entries
                if term in (item["contact_name"] or "").lower()
                or term in (item["phone"] or "").lower()
            ]

        total_records = len(entries)
        start_idx = (page - 1) * page_size
        paged_items = entries[start_idx:start_idx + page_size]

        return {
            "total": total_records,
            "page": page,
            "page_size": page_size,
            "total_pages": (total_records + page_size - 1) // page_size if total_records > 0 else 1,
            "items": paged_items,
        }
    except Exception as e:
        logger.error(f"Erro ao listar contatos atendidos: {e}")
        raise HTTPException(status_code=500, detail="Erro interno ao listar contatos atendidos.")
