"""
Ciclo de vida dos rascunhos de disparo em massa criados via MCP.

    preparar  -> rascunho 'pending_approval' (nada é enviado)
    aprovar   -> humano no ZapVoice (opção A, padrão)
    confirmar -> a própria chave com código de uso único (opção B, desligada por padrão,
                 só dentro do teto de contatos configurado na chave)
    rejeitar / cancelar / expirar

O rascunho fica em mcp_dispatch_drafts. Só na aprovação/confirmação é criado o
ScheduledTrigger 'queued' (mesmo formato do agendamento do painel), que segue
pela fila normal com delays, concorrência e horários.
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from core.logger import setup_logger
from . import config
from .disparo_publico import (
    buscar_template, montar_componentes, resolver_publico, renderizar_amostras,
    estimar_custo, mascarar_telefone,
)

logger = setup_logger("mcp_disparo")

PENDENTE = "pending_approval"


class SemPermissaoDisparo(ValueError):
    """Usuário sem acesso ao Disparo em Massa (vira 403 na API e erro na ferramenta MCP)."""

PAPEIS_COM_DISPARO = {"super_admin", "admin", "premium", "vendedor"}


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _aware(valor: Optional[datetime]) -> Optional[datetime]:
    if valor is None:
        return None
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


def _hash_codigo(rascunho_id: int, codigo: str) -> str:
    return hashlib.sha256(f"mcp-disparo:{rascunho_id}:{codigo}".encode("utf-8")).hexdigest()


def verificar_permissao_disparo(user) -> None:
    """Mesma regra do painel: papel com Disparo em Massa e recurso não bloqueado."""
    import json
    if user.role == "super_admin":
        return
    try:
        bloqueados = json.loads(user.blocked_features or "[]")
    except Exception:
        bloqueados = []
    if user.role not in PAPEIS_COM_DISPARO or "bulk_sender" in bloqueados:
        raise SemPermissaoDisparo("O usuário não tem acesso ao Disparo em Massa.")


def expirar_se_preciso(db: Session, rascunho) -> bool:
    """Marca como expirado o rascunho pendente vencido. Retorna True se expirou."""
    if rascunho.status == PENDENTE and _aware(rascunho.expires_at) <= _agora():
        rascunho.status = "expired"
        rascunho.confirmation_hash = None
        rascunho.decided_at = _agora()
        db.commit()
        return True
    return False


# ── Preparar ────────────────────────────────────────────────────────────────

def preparar(db: Session, api_key, user, dados: dict) -> Tuple[object, Optional[str]]:
    """
    Valida template e público, monta componentes e prévia e salva o rascunho.
    Retorna (rascunho, codigo_confirmacao|None). O código só existe com a opção B ligada.
    """
    import models
    verificar_permissao_disparo(user)
    client_id = api_key.client_id

    template = buscar_template(db, client_id, dados["nome_template"], dados.get("idioma"))
    componentes = montar_componentes(
        template, dados.get("variaveis"), dados.get("variaveis_cabecalho"),
        dados.get("link_midia_cabecalho"), dados.get("variaveis_botao_url"),
    )
    publico = dados["publico"]
    contatos, excluidos = resolver_publico(db, client_id, publico)
    if not contatos:
        raise ValueError(f"Nenhum contato válido para o disparo. Excluídos por motivo: {excluidos}")

    agendar = _aware(dados.get("agendar_para"))
    if agendar and agendar > _agora() + timedelta(days=30):
        raise ValueError("O agendamento pode ser de no máximo 30 dias à frente.")
    if agendar and agendar <= _agora():
        agendar = None  # no passado = enviar assim que aprovado

    unitario, total_custo = estimar_custo(template.category, len(contatos))
    amostras = renderizar_amostras(template, componentes, contatos)

    rascunho = models.McpDispatchDraft(
        client_id=client_id,
        api_key_id=api_key.id,
        status=PENDENTE,
        template_name=template.name,
        template_language=template.language or dados.get("idioma") or "pt_BR",
        template_category=(template.category or "MARKETING").upper(),
        components=componentes,
        audience=publico,
        contacts=contatos,
        total_contacts=len(contatos),
        excluded=excluidos,
        estimated_cost=total_custo,
        cost_per_unit=unitario,
        preview={"amostras": amostras, "corpo_template": template.body},
        schedule_at=agendar,
        delay_seconds=int(dados.get("intervalo_segundos") or 5),
        concurrency_limit=int(dados.get("concorrencia") or 1),
        expires_at=_agora() + timedelta(hours=config.validade_rascunho_horas()),
    )
    db.add(rascunho)
    db.flush()

    codigo = None
    if api_key.dispatch_auto_confirm:
        codigo = secrets.token_urlsafe(9)
        rascunho.confirmation_hash = _hash_codigo(rascunho.id, codigo)
    db.commit()
    db.refresh(rascunho)
    logger.info(
        f"📝 [MCP_DISPARO] Rascunho #{rascunho.id} criado pela chave {api_key.id} (cliente {client_id}): "
        f"{rascunho.total_contacts} contatos, template '{rascunho.template_name}'"
    )
    return rascunho, codigo


# ── Revalidação e criação do disparo ───────────────────────────────────────

def _revalidar(db: Session, rascunho) -> list:
    """Recalcula o público no momento da aprovação (pega bloqueios/repousos novos)."""
    contatos, excluidos = resolver_publico(db, rascunho.client_id, rascunho.audience or {})
    rascunho.excluded = excluidos
    return contatos


def _criar_disparo(db: Session, rascunho, contatos: list):
    """Cria o ScheduledTrigger 'queued' no mesmo formato do agendamento do painel."""
    import models
    disparo = models.ScheduledTrigger(
        client_id=rascunho.client_id,
        template_name=rascunho.template_name,
        template_language=rascunho.template_language,
        status="queued",
        is_bulk=True,
        contacts_list=contatos,
        total_contacts=len(contatos),
        scheduled_time=_aware(rascunho.schedule_at) or _agora(),
        delay_seconds=rascunho.delay_seconds,
        concurrency_limit=rascunho.concurrency_limit,
        template_components=rascunho.components,
        cost_per_unit=rascunho.cost_per_unit or 0.0,
    )
    db.add(disparo)
    db.flush()
    rascunho.trigger_id = disparo.id
    rascunho.total_contacts = len(contatos)
    rascunho.contacts = contatos
    return disparo


def aprovar_humano(db: Session, rascunho, user):
    """Opção A: aprovação com um clique no ZapVoice (usuário logado)."""
    verificar_permissao_disparo(user)
    if expirar_se_preciso(db, rascunho):
        raise ValueError("O rascunho expirou. Peça uma nova prévia pelo MCP.")
    if rascunho.status != PENDENTE:
        raise ValueError(f"O rascunho não está aguardando aprovação (status: {rascunho.status}).")
    contatos = _revalidar(db, rascunho)
    if not contatos:
        raise ValueError("Nenhum contato válido restante (todos bloqueados, em repouso ou inválidos).")
    disparo = _criar_disparo(db, rascunho, contatos)
    rascunho.status = "approved"
    rascunho.decided_via = "humano"
    rascunho.decided_by_user_id = user.id
    rascunho.decided_at = _agora()
    rascunho.confirmation_hash = None
    db.commit()
    logger.info(f"✅ [MCP_DISPARO] Rascunho #{rascunho.id} aprovado por usuário {user.id} → disparo #{disparo.id}")
    return disparo


def rejeitar_humano(db: Session, rascunho, user, motivo: Optional[str] = None) -> None:
    if expirar_se_preciso(db, rascunho):
        raise ValueError("O rascunho já expirou.")
    if rascunho.status != PENDENTE:
        raise ValueError(f"O rascunho não está aguardando aprovação (status: {rascunho.status}).")
    rascunho.status = "rejected"
    rascunho.decided_via = "humano"
    rascunho.decided_by_user_id = user.id
    rascunho.decided_at = _agora()
    rascunho.decision_note = (motivo or "").strip()[:500] or None
    rascunho.confirmation_hash = None
    db.commit()


def _contatos_confirmados_24h(db: Session, api_key_id: int) -> int:
    import models
    desde = _agora() - timedelta(hours=24)
    total = db.query(func.coalesce(func.sum(models.McpDispatchDraft.total_contacts), 0)).filter(
        models.McpDispatchDraft.api_key_id == api_key_id,
        models.McpDispatchDraft.status == "approved",
        models.McpDispatchDraft.decided_via == "chave",
        models.McpDispatchDraft.decided_at >= desde,
    ).scalar()
    return int(total or 0)


def confirmar_pela_chave(db: Session, rascunho, api_key, user, codigo: str):
    """
    Opção B: confirmação automática pela própria chave. Exige o toggle ligado na
    chave, o código de uso único da prévia, rascunho válido e dentro dos tetos.
    """
    verificar_permissao_disparo(user)
    msg_painel = "Este disparo precisa ser aprovado no ZapVoice (Configurações > MCP > Acesso via MCP > Aprovações)."
    if not api_key.dispatch_auto_confirm:
        raise ValueError(f"A confirmação automática está desligada nesta chave. {msg_painel}")
    if rascunho.api_key_id != api_key.id:
        raise ValueError("Este rascunho foi criado por outra chave.")
    if expirar_se_preciso(db, rascunho):
        raise ValueError("O rascunho expirou. Gere uma nova prévia com preparar_disparo.")
    if rascunho.status != PENDENTE:
        raise ValueError(f"O rascunho não está aguardando confirmação (status: {rascunho.status}).")
    if not rascunho.confirmation_hash or not codigo or not hmac.compare_digest(
        rascunho.confirmation_hash, _hash_codigo(rascunho.id, codigo.strip())
    ):
        raise ValueError(f"Código de confirmação inválido. {msg_painel}")

    teto = api_key.dispatch_max_contacts or 0
    if teto <= 0:
        raise ValueError(f"A chave não tem teto de contatos configurado. {msg_painel}")

    contatos = _revalidar(db, rascunho)
    if not contatos:
        raise ValueError("Nenhum contato válido restante (todos bloqueados, em repouso ou inválidos).")
    if len(contatos) > rascunho.total_contacts:
        db.commit()
        raise ValueError(
            f"O público mudou desde a prévia ({rascunho.total_contacts} → {len(contatos)} contatos). "
            "Gere uma nova prévia com preparar_disparo."
        )
    if len(contatos) > teto:
        raise ValueError(f"O disparo tem {len(contatos)} contatos, acima do teto de {teto} desta chave. {msg_painel}")
    teto_dia = api_key.dispatch_daily_max_contacts or 0
    if teto_dia > 0:
        usados = _contatos_confirmados_24h(db, api_key.id)
        if usados + len(contatos) > teto_dia:
            raise ValueError(
                f"Teto de {teto_dia} contatos em 24h desta chave seria ultrapassado (já usados: {usados}). {msg_painel}"
            )

    disparo = _criar_disparo(db, rascunho, contatos)
    rascunho.status = "approved"
    rascunho.decided_via = "chave"
    rascunho.decided_at = _agora()
    rascunho.confirmation_hash = None  # uso único
    db.commit()
    logger.info(f"✅ [MCP_DISPARO] Rascunho #{rascunho.id} confirmado automaticamente pela chave {api_key.id} → disparo #{disparo.id}")
    return disparo


def cancelar(db: Session, rascunho, quem: str = "chave", user_id: Optional[int] = None) -> str:
    """
    Cancela o rascunho pendente ou o disparo ainda não iniciado/em andamento
    (mesma regra do botão Cancelar: em processamento vira 'cancelling' e para no próximo lote).
    """
    import models
    expirar_se_preciso(db, rascunho)
    if rascunho.status == PENDENTE:
        rascunho.status = "cancelled"
        rascunho.decided_via = quem
        rascunho.decided_by_user_id = user_id
        rascunho.decided_at = _agora()
        rascunho.confirmation_hash = None
        db.commit()
        return "rascunho_cancelado"
    if rascunho.status == "approved" and rascunho.trigger_id:
        disparo = db.query(models.ScheduledTrigger).filter(
            models.ScheduledTrigger.id == rascunho.trigger_id,
            models.ScheduledTrigger.client_id == rascunho.client_id,
        ).first()
        if not disparo:
            raise ValueError("Disparo não encontrado.")
        if disparo.status in ("completed", "failed", "cancelled", "cancelling"):
            raise ValueError(f"O disparo já terminou ou está sendo cancelado (status: {disparo.status}).")
        disparo.status = "cancelling" if disparo.status == "processing" else "cancelled"
        if disparo.status == "cancelled":
            disparo.failure_reason = "Cancelado via MCP" if quem == "chave" else "Cancelado pelo usuário"
        db.commit()
        return "disparo_" + disparo.status
    raise ValueError(f"Nada a cancelar (status do rascunho: {rascunho.status}).")


# ── Serialização ────────────────────────────────────────────────────────────

def resumo(rascunho, completo: bool = False, disparo=None) -> dict:
    """Resumo do rascunho. 'completo' (painel) mostra telefones; no MCP eles vão mascarados."""
    preview = rascunho.preview or {}
    amostras = []
    for a in preview.get("amostras") or []:
        item = dict(a)
        if not completo:
            item["telefone"] = mascarar_telefone(item.get("telefone"))
            item["nome"] = (str(item.get("nome") or "").split() or [""])[0]
        amostras.append(item)
    dados = {
        "rascunho_id": rascunho.id,
        "status": rascunho.status,
        "template": rascunho.template_name,
        "idioma": rascunho.template_language,
        "categoria": rascunho.template_category,
        "total_contatos": rascunho.total_contacts,
        "excluidos": rascunho.excluded or {},
        "custo_estimado_brl": rascunho.estimated_cost,
        "custo_por_mensagem_brl": rascunho.cost_per_unit,
        "amostras": amostras,
        "agendar_para": _aware(rascunho.schedule_at).isoformat() if rascunho.schedule_at else None,
        "intervalo_segundos": rascunho.delay_seconds,
        "concorrencia": rascunho.concurrency_limit,
        "expira_em": _aware(rascunho.expires_at).isoformat() if rascunho.expires_at else None,
        "criado_em": _aware(rascunho.created_at).isoformat() if rascunho.created_at else None,
        "decidido_em": _aware(rascunho.decided_at).isoformat() if rascunho.decided_at else None,
        "decidido_por": rascunho.decided_via,
        "motivo_decisao": rascunho.decision_note,
        "disparo_id": rascunho.trigger_id,
    }
    if disparo is not None:
        dados["status_disparo"] = disparo.status
    if completo:
        dados["chave"] = {"id": rascunho.api_key_id, "nome": rascunho.api_key.name if rascunho.api_key else None}
        dados["corpo_template"] = preview.get("corpo_template")
        dados["publico"] = _resumo_publico(rascunho.audience or {})
    return dados


def _resumo_publico(publico: dict) -> dict:
    if publico.get("etiquetas"):
        return {
            "tipo": "etiquetas",
            "etiquetas": publico.get("etiquetas"),
            "modo": publico.get("modo_etiquetas") or "OR",
            "excluir_etiquetas": publico.get("excluir_etiquetas") or [],
        }
    return {"tipo": "telefones", "quantidade_informada": len(publico.get("telefones") or [])}
