"""
Serviço auxiliar para cálculo de métricas de desempenho da equipe e Agente de IA.
Suporta classificação por etiqueta configurável na conversa e métricas de tempo
de resposta (tempo médio, 1ª resposta e pior tempo) sem corte de janelas longas.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from core.logger import logger
from models.auth import User
from models.chat import ChatConversation, ChatMessage
from models.client import AppConfig

AI_LABEL_CONFIG_KEY = "team_performance_ai_label"
OUTBOUND_SENDER_TYPES = ("user", "agent")
INBOUND_SENDER_TYPES = ("contact", "customer")


def _to_utc_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_ai_label(db: Session, client_id: int) -> Optional[str]:
    cfg = (
        db.query(AppConfig)
        .filter(
            AppConfig.client_id == client_id,
            AppConfig.key == AI_LABEL_CONFIG_KEY,
        )
        .first()
    )
    if not cfg or not cfg.value:
        return None
    cleaned = cfg.value.strip()
    return cleaned or None


def set_ai_label(db: Session, client_id: int, label: Optional[str]) -> Optional[str]:
    cleaned = (label or "").strip() or None
    cfg = (
        db.query(AppConfig)
        .filter(
            AppConfig.client_id == client_id,
            AppConfig.key == AI_LABEL_CONFIG_KEY,
        )
        .first()
    )
    if cfg:
        cfg.value = cleaned
    else:
        cfg = AppConfig(
            client_id=client_id,
            key=AI_LABEL_CONFIG_KEY,
            value=cleaned,
        )
        db.add(cfg)
    db.commit()
    logger.info(
        f"🤖 [TEAM_PERF] Etiqueta de IA atualizada para client_id={client_id}: {cleaned!r}"
    )
    return cleaned


def list_conversation_labels(db: Session, client_id: int) -> List[str]:
    rows = (
        db.query(ChatConversation.labels)
        .filter(ChatConversation.client_id == client_id)
        .all()
    )
    labels_set = set()
    for (raw_labels,) in rows:
        if isinstance(raw_labels, list):
            for lbl in raw_labels:
                if isinstance(lbl, str) and lbl.strip():
                    labels_set.add(lbl.strip())
    return sorted(labels_set, key=lambda s: s.lower())


def conversation_has_ai_label(labels: Any, ai_label: Optional[str]) -> bool:
    if not ai_label or not isinstance(labels, list):
        return False
    target = ai_label.strip().lower()
    if not target:
        return False
    return any(isinstance(lbl, str) and lbl.strip().lower() == target for lbl in labels)


def _avg(values: List[float]) -> Optional[float]:
    if not values:
        return None
    return round(sum(values) / len(values), 1)


def _max_val(values: List[float]) -> Optional[float]:
    if not values:
        return None
    return round(max(values), 1)


def _empty_time_stats() -> Dict[str, Any]:
    return {
        "avg_response_seconds": None,
        "first_response_seconds": None,
        "max_response_seconds": None,
        "response_samples": 0,
    }


def _build_time_summary(deltas: List[float], first_responses: List[float]) -> Dict[str, Any]:
    return {
        "avg_response_seconds": _avg(deltas),
        "first_response_seconds": _avg(first_responses),
        "max_response_seconds": _max_val(deltas),
        "response_samples": len(deltas),
    }


def compute_performance_data(
    db: Session,
    client_id: int,
    dt_start: datetime,
    dt_end: datetime,
    ai_label: Optional[str],
    actor_type: str = "all",
    seller_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Calcula métricas agregadas, breakdown por atendente (humanos + Agente IA)
    e estatísticas por conversa/atendente no intervalo [dt_start, dt_end].
    Regra confirmada:
    - Se a conversa possui a etiqueta configurada de IA, TODA mensagem enviada
      (sender_type in 'user'/'agent') conta como Agente de IA.
    - Caso contrário, apenas mensagens com sender_type == 'user' e user_id != None
      contam como equipe humana.
    """
    start_utc = _to_utc_aware(dt_start)
    end_utc = _to_utc_aware(dt_end)

    # 1. Buscar conversas que tiveram ao menos 1 mensagem outbound no período
    convo_rows = (
        db.query(
            ChatConversation.id,
            ChatConversation.contact_name,
            ChatConversation.phone,
            ChatConversation.status,
            ChatConversation.labels,
        )
        .join(ChatMessage, ChatMessage.conversation_id == ChatConversation.id)
        .filter(
            ChatConversation.client_id == client_id,
            ChatMessage.sender_type.in_(OUTBOUND_SENDER_TYPES),
            ChatMessage.timestamp >= start_utc,
            ChatMessage.timestamp <= end_utc,
        )
        .distinct()
        .all()
    )

    if not convo_rows:
        return {
            "unique_contacts": 0,
            "total_messages": 0,
            "time_metrics": _empty_time_stats(),
            "human_time_metrics": _empty_time_stats(),
            "ai_time_metrics": _empty_time_stats(),
            "sellers_breakdown": [],
            "contact_entries": [],
        }

    convo_meta: Dict[int, Dict[str, Any]] = {}
    for cid, cname, phone, cstatus, labels in convo_rows:
        convo_meta[cid] = {
            "conversation_id": cid,
            "contact_name": cname or "Sem Nome",
            "phone": phone,
            "conversation_status": cstatus or "open",
            "is_ai": conversation_has_ai_label(labels, ai_label),
        }

    convo_ids = list(convo_meta.keys())

    # 2. Carregar histórico de mensagens relevantes até end_utc para medir tempos de resposta
    messages = (
        db.query(
            ChatMessage.id,
            ChatMessage.conversation_id,
            ChatMessage.sender_type,
            ChatMessage.user_id,
            ChatMessage.timestamp,
        )
        .filter(
            ChatMessage.conversation_id.in_(convo_ids),
            ChatMessage.sender_type.in_(INBOUND_SENDER_TYPES + OUTBOUND_SENDER_TYPES),
            ChatMessage.timestamp <= end_utc,
        )
        .order_by(
            ChatMessage.conversation_id.asc(),
            ChatMessage.timestamp.asc(),
            ChatMessage.id.asc(),
        )
        .all()
    )

    # Estruturas de agregação
    all_deltas: List[float] = []
    all_first: List[float] = []
    human_deltas: List[float] = []
    human_first: List[float] = []
    ai_deltas: List[float] = []
    ai_first: List[float] = []

    selected_convo_ids = set()
    selected_total_messages = 0

    # Por ator (chave: "ai" ou "user:<id>")
    actor_stats: Dict[str, Dict[str, Any]] = {}
    # Por (conversa, ator)
    convo_actor_stats: Dict[Tuple[int, str], Dict[str, Any]] = {}

    last_contact_ts_by_convo: Dict[int, Optional[datetime]] = {}
    first_recorded_by_convo_actor: Dict[Tuple[int, str], bool] = {}

    for msg in messages:
        cid = msg.conversation_id
        msg_ts = _to_utc_aware(msg.timestamp)
        if not msg_ts:
            continue

        if msg.sender_type in INBOUND_SENDER_TYPES:
            last_contact_ts_by_convo[cid] = msg_ts
            continue

        meta = convo_meta.get(cid)
        if not meta:
            continue

        is_ai_msg = meta["is_ai"]
        if not is_ai_msg:
            if msg.sender_type != "user" or msg.user_id is None:
                continue

        # Se a mensagem ocorreu antes do período, apenas consome a espera pendente do contato
        in_period = start_utc <= msg_ts <= end_utc
        pending_contact_ts = last_contact_ts_by_convo.get(cid)
        delta_sec: Optional[float] = None
        if pending_contact_ts is not None and msg_ts >= pending_contact_ts:
            delta_sec = (msg_ts - pending_contact_ts).total_seconds()
            last_contact_ts_by_convo[cid] = None

        if not in_period:
            continue

        msg_actor_type = "ai" if is_ai_msg else "human"
        actor_key = "ai" if is_ai_msg else f"user:{msg.user_id}"

        # Atualiza comparativos separados (sempre calculados independente do filtro actor_type)
        if delta_sec is not None:
            if is_ai_msg:
                ai_deltas.append(delta_sec)
            else:
                human_deltas.append(delta_sec)

        # Estatísticas de 1ª resposta separadas para IA vs Humano
        first_flag_key = (cid, actor_key)
        is_first_for_pair = False
        if delta_sec is not None and not first_recorded_by_convo_actor.get(first_flag_key):
            first_recorded_by_convo_actor[first_flag_key] = True
            is_first_for_pair = True
            if is_ai_msg:
                ai_first.append(delta_sec)
            else:
                human_first.append(delta_sec)

        # Filtragem por actor_type e seller_id para métricas ativas / tabelas
        if actor_type == "ai" and not is_ai_msg:
            continue
        if actor_type == "human" and is_ai_msg:
            continue
        if seller_id is not None and (is_ai_msg or msg.user_id != seller_id):
            continue

        selected_convo_ids.add(cid)
        selected_total_messages += 1
        if delta_sec is not None:
            all_deltas.append(delta_sec)
        if is_first_for_pair and delta_sec is not None:
            all_first.append(delta_sec)

        # Agrupa por ator
        a_entry = actor_stats.get(actor_key)
        if not a_entry:
            a_entry = {
                "actor_key": actor_key,
                "actor_type": msg_actor_type,
                "is_ai": is_ai_msg,
                "seller_id": None if is_ai_msg else msg.user_id,
                "convo_ids": set(),
                "total_messages": 0,
                "deltas": [],
                "first_responses": [],
                "last_message_at": None,
            }
            actor_stats[actor_key] = a_entry

        a_entry["convo_ids"].add(cid)
        a_entry["total_messages"] += 1
        if delta_sec is not None:
            a_entry["deltas"].append(delta_sec)
        if is_first_for_pair and delta_sec is not None:
            a_entry["first_responses"].append(delta_sec)
        if a_entry["last_message_at"] is None or msg_ts > a_entry["last_message_at"]:
            a_entry["last_message_at"] = msg_ts

        # Agrupa por (conversa, ator)
        ca_key = (cid, actor_key)
        ca_entry = convo_actor_stats.get(ca_key)
        if not ca_entry:
            ca_entry = {
                "conversation_id": cid,
                "contact_name": meta["contact_name"],
                "phone": meta["phone"],
                "conversation_status": meta["conversation_status"],
                "actor_type": msg_actor_type,
                "is_ai": is_ai_msg,
                "seller_id": None if is_ai_msg else msg.user_id,
                "messages_count": 0,
                "deltas": [],
                "first_response_seconds": None,
                "last_message_at": None,
            }
            convo_actor_stats[ca_key] = ca_entry

        ca_entry["messages_count"] += 1
        if delta_sec is not None:
            ca_entry["deltas"].append(delta_sec)
        if ca_entry["first_response_seconds"] is None and delta_sec is not None:
            ca_entry["first_response_seconds"] = round(delta_sec, 1)
        if ca_entry["last_message_at"] is None or msg_ts > ca_entry["last_message_at"]:
            ca_entry["last_message_at"] = msg_ts

    # 3. Mapear nomes dos usuários humanos
    human_user_ids = {
        entry["seller_id"]
        for entry in actor_stats.values()
        if not entry["is_ai"] and entry["seller_id"] is not None
    }
    users_map: Dict[int, Dict[str, str]] = {}
    if human_user_ids:
        found_users = db.query(User).filter(User.id.in_(human_user_ids)).all()
        for u in found_users:
            users_map[u.id] = {
                "name": u.full_name or u.email.split("@")[0],
                "email": u.email,
                "role": u.role,
            }

    # 4. Montar ranking de atendentes (IA + humanos)
    sellers_breakdown: List[Dict[str, Any]] = []
    for entry in actor_stats.values():
        contacts_cnt = len(entry["convo_ids"])
        msgs_cnt = entry["total_messages"]
        avg_msgs = round(msgs_cnt / contacts_cnt, 1) if contacts_cnt > 0 else 0

        if entry["is_ai"]:
            name = "Agente IA"
            email = f"Etiqueta: {ai_label}" if ai_label else ""
            role = "ia"
        else:
            uid = entry["seller_id"]
            u_info = users_map.get(uid, {"name": f"Vendedor #{uid}", "email": "", "role": "vendedor"})
            name = u_info["name"]
            email = u_info["email"]
            role = u_info["role"]

        sellers_breakdown.append({
            "actor_key": entry["actor_key"],
            "actor_type": entry["actor_type"],
            "is_ai": entry["is_ai"],
            "seller_id": entry["seller_id"],
            "name": name,
            "email": email,
            "role": role,
            "unique_contacts": contacts_cnt,
            "total_messages": msgs_cnt,
            "avg_messages_per_contact": avg_msgs,
            "avg_response_seconds": _avg(entry["deltas"]),
            "first_response_seconds": _avg(entry["first_responses"]),
            "max_response_seconds": _max_val(entry["deltas"]),
            "response_samples": len(entry["deltas"]),
            "last_message_at": entry["last_message_at"].isoformat() if entry["last_message_at"] else None,
        })

    sellers_breakdown.sort(
        key=lambda x: (-x["unique_contacts"], 0 if not x["is_ai"] else 1, x["seller_id"] or 0)
    )

    # 5. Montar lista de contatos atendidos
    contact_entries: List[Dict[str, Any]] = []
    for entry in convo_actor_stats.values():
        if entry["is_ai"]:
            s_name = "Agente IA"
        else:
            uid = entry["seller_id"]
            s_name = users_map.get(uid, {"name": f"Vendedor #{uid}"})["name"]

        contact_entries.append({
            "conversation_id": entry["conversation_id"],
            "contact_name": entry["contact_name"],
            "phone": entry["phone"],
            "conversation_status": entry["conversation_status"],
            "actor_type": entry["actor_type"],
            "is_ai": entry["is_ai"],
            "seller_id": entry["seller_id"],
            "seller_name": s_name,
            "messages_count": entry["messages_count"],
            "avg_response_seconds": _avg(entry["deltas"]),
            "first_response_seconds": entry["first_response_seconds"],
            "max_response_seconds": _max_val(entry["deltas"]),
            "last_message_at": entry["last_message_at"].isoformat() if entry["last_message_at"] else None,
        })

    contact_entries.sort(
        key=lambda x: (x["last_message_at"] or "", x["conversation_id"], x["seller_id"] or 0),
        reverse=True,
    )

    return {
        "unique_contacts": len(selected_convo_ids),
        "total_messages": selected_total_messages,
        "time_metrics": _build_time_summary(all_deltas, all_first),
        "human_time_metrics": _build_time_summary(human_deltas, human_first),
        "ai_time_metrics": _build_time_summary(ai_deltas, ai_first),
        "sellers_breakdown": sellers_breakdown,
        "contact_entries": contact_entries,
    }
