"""
Monta o histórico completo de um disparo (ferramenta historico_disparo_completo):
dados do disparo + template (corpo, cabeçalho com link da mídia, botões) +
parâmetros usados no envio + estatísticas e principais motivos de falha.
"""
from typing import Any, Dict, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

import models
from .templates_util import resumir_estrutura, extrair_parametros_envio
from .funil_resumo import resumir_passos

# Campos volumosos removidos do retorno (listas de contatos/telefones)
CAMPOS_VOLUMOSOS = ("contacts_list", "processed_contacts", "pending_contacts", "execution_history")


def compactar_disparo(dados: Dict[str, Any]) -> Dict[str, Any]:
    """Remove listas de contatos e reduz funis aninhados a {id, nome}."""
    compacto = {}
    for chave, valor in (dados or {}).items():
        if chave in CAMPOS_VOLUMOSOS:
            if isinstance(valor, list):
                compacto[f"{chave}_total"] = len(valor)
            continue
        if chave in ("funnel", "interaction_funnel", "block_funnel") and isinstance(valor, dict):
            compacto[chave] = {"id": valor.get("id"), "nome": valor.get("name")}
            continue
        compacto[chave] = valor
    return compacto


def _template_do_cache(db: Session, client_id: int, nome: str, idioma: Optional[str]):
    query = db.query(models.WhatsAppTemplateCache).filter(
        models.WhatsAppTemplateCache.client_id == client_id,
        models.WhatsAppTemplateCache.name == nome,
    )
    if idioma:
        com_idioma = query.filter(models.WhatsAppTemplateCache.language == idioma).first()
        if com_idioma:
            return com_idioma
    return query.first()


def _motivos_de_falha(db: Session, trigger_ids: list) -> list:
    """Top 10 motivos de falha (inclui disparos filhos)."""
    linhas = db.query(
        models.MessageStatus.failure_reason, func.count(models.MessageStatus.id)
    ).filter(
        models.MessageStatus.trigger_id.in_(trigger_ids),
        models.MessageStatus.status == "failed",
    ).group_by(models.MessageStatus.failure_reason).order_by(
        func.count(models.MessageStatus.id).desc()
    ).limit(10).all()
    return [{"motivo": motivo or "Erro desconhecido (sem detalhe registrado)", "quantidade": qtd} for motivo, qtd in linhas]


def montar_historico(db: Session, client_id: int, trigger: "models.ScheduledTrigger", dados_disparo: dict) -> dict:
    """Combina os dados do disparo (já serializados) com template, envio e estatísticas."""
    template = None
    if trigger.template_name:
        cache = _template_do_cache(db, client_id, trigger.template_name, trigger.template_language)
        template = {
            "nome": trigger.template_name,
            "idioma": trigger.template_language,
            "categoria": cache.category if cache else None,
            "encontrado_no_cache": cache is not None,
            "estrutura": resumir_estrutura(cache.components if cache else None),
        }
        if cache and not template["estrutura"].get("corpo") and cache.body:
            template["estrutura"]["corpo"] = cache.body

    filhos = [r[0] for r in db.query(models.ScheduledTrigger.id).filter(
        models.ScheduledTrigger.parent_id == trigger.id
    ).all()]

    funil = None
    if trigger.funnel_snapshot or trigger.funnel_id:
        passos = trigger.funnel_snapshot
        nome_funil = None
        if trigger.funnel_id:
            funil_db = db.query(models.Funnel).filter(
                models.Funnel.id == trigger.funnel_id, models.Funnel.client_id == client_id
            ).first()
            if funil_db:
                nome_funil = funil_db.name
                passos = passos or funil_db.steps
        funil = {"id": trigger.funnel_id, "nome": nome_funil, "resumo": resumir_passos(passos)}

    return {
        "disparo": compactar_disparo(dados_disparo),
        "template": template,
        "envio": {
            "parametros_template": extrair_parametros_envio(trigger.template_components),
            "mensagem_direta": trigger.direct_message,
            "mensagem_privada": trigger.private_message,
            "enviado_como": trigger.sent_as,
        },
        "funil": funil,
        "estatisticas": {
            "total_contatos": trigger.total_contacts or 0,
            "enviados": trigger.total_sent or 0,
            "entregues": trigger.total_delivered or 0,
            "lidos": trigger.total_read or 0,
            "falhas": trigger.total_failed or 0,
            "interacoes": trigger.total_interactions or 0,
            "bloqueados": trigger.total_blocked or 0,
            "pulados_janela_24h": trigger.total_skipped or 0,
            "templates_pagos": trigger.total_paid_templates or 0,
            "custo_unitario": trigger.cost_per_unit or 0.0,
            "custo_total": trigger.total_cost or 0.0,
            "disparos_filhos": len(filhos),
        },
        "principais_motivos_de_falha": _motivos_de_falha(db, [trigger.id] + filhos),
    }
