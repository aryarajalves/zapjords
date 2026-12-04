"""
Montagem do público, dos componentes do template e da prévia de um disparo em
massa criado via MCP (ferramenta preparar_disparo).

Reaproveita as mesmas regras do painel:
- normalização de telefone (services.utils.phone_utils.normalize_phone);
- filtros de etiquetas da aba Contatos (routers.leads.common_filters);
- bloqueio real e repouso herdados pelo projeto (mesmos helpers de /leads);
- montagem dos componentes igual ao BulkSender (frontend buildComponentsPayload);
- resolução das variáveis por contato no envio (sanitize_template_components).
Nada aqui envia mensagens.
"""
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from . import config

# Mesmas tarifas usadas no painel financeiro (services/financial_meta_service.py)
_TARIFAS_PADRAO = {"MARKETING": 0.35, "UTILITY": 0.035, "AUTHENTICATION": 0.035, "SERVICE": 0.035}
_FORMATOS_MIDIA = {"IMAGE": "image", "VIDEO": "video", "DOCUMENT": "document"}


def _tarifa(categoria: Optional[str]) -> float:
    try:
        from services import financial_meta_service as fin
        tabela = {
            "MARKETING": fin.RATE_MARKETING_BRL,
            "UTILITY": fin.RATE_UTILITY_BRL,
            "AUTHENTICATION": fin.RATE_UTILITY_BRL,
            "SERVICE": fin.RATE_SERVICE_BRL,
        }
    except Exception:
        tabela = _TARIFAS_PADRAO
    return float(tabela.get(str(categoria or "MARKETING").upper(), tabela["MARKETING"]))


# ── Template ────────────────────────────────────────────────────────────────

def buscar_template(db: Session, client_id: int, nome: str, idioma: Optional[str]):
    """Busca o template no cache local da empresa (nome + idioma, se informado)."""
    import models
    consulta = db.query(models.WhatsAppTemplateCache).filter(
        models.WhatsAppTemplateCache.client_id == client_id,
        models.WhatsAppTemplateCache.name == nome,
    )
    if idioma:
        consulta = consulta.filter(models.WhatsAppTemplateCache.language == idioma)
    template = consulta.first()
    if not template:
        raise ValueError(
            f"Template '{nome}'{f' ({idioma})' if idioma else ''} não encontrado nesta empresa. "
            "Use listar_templates para ver os nomes disponíveis."
        )
    if getattr(template, "is_archived", False):
        raise ValueError(f"O template '{nome}' está arquivado.")
    return template


def _numeros_variaveis(texto: Optional[str]) -> List[int]:
    vistos: List[int] = []
    for m in re.findall(r"\{\{(\d+)\}\}", texto or ""):
        n = int(m)
        if n > 0 and n not in vistos:
            vistos.append(n)
    return vistos


def montar_componentes(
    template,
    variaveis: Optional[List[str]],
    variaveis_cabecalho: Optional[List[str]],
    link_midia_cabecalho: Optional[str],
    variaveis_botao_url: Optional[List[str]],
) -> List[dict]:
    """
    Gera os componentes de envio no mesmo formato do BulkSender. Os valores podem
    conter {{nome}}, {{primeiro_nome}}, {{telefone}}, {{email}}, {{produto}} e {{valor}},
    resolvidos por contato no momento do envio.
    """
    componentes: List[dict] = []
    estrutura = template.components or []
    url_idx = 0
    for comp in estrutura:
        if not isinstance(comp, dict):
            continue
        tipo = str(comp.get("type") or "").upper()
        if tipo == "HEADER":
            formato = str(comp.get("format") or "TEXT").upper()
            if formato in _FORMATOS_MIDIA:
                if not link_midia_cabecalho:
                    raise ValueError(
                        f"O template tem cabeçalho de mídia ({formato}). Informe link_midia_cabecalho com uma URL pública."
                    )
                chave = _FORMATOS_MIDIA[formato]
                componentes.append({"type": "header", "parameters": [{"type": chave, chave: {"link": link_midia_cabecalho}}]})
            else:
                nums = _numeros_variaveis(comp.get("text"))
                if nums:
                    valores = list(variaveis_cabecalho or [])
                    if len(valores) < len(nums):
                        raise ValueError(f"O cabeçalho do template exige {len(nums)} variável(is) em variaveis_cabecalho.")
                    componentes.append({"type": "header", "parameters": [{"type": "text", "text": v} for v in valores[:len(nums)]]})
        elif tipo == "BODY":
            nums = _numeros_variaveis(comp.get("text") or template.body)
            if nums:
                valores = list(variaveis or [])
                if not valores:
                    valores = ["{{primeiro_nome}}"]  # mesmo padrão do painel para {{1}}
                if len(valores) < len(nums):
                    raise ValueError(
                        f"O corpo do template exige {len(nums)} variável(is) ({', '.join('{{%d}}' % n for n in nums)}); "
                        f"foram informadas {len(valores)} em 'variaveis'."
                    )
                componentes.append({"type": "body", "parameters": [{"type": "text", "text": v} for v in valores[:len(nums)]]})
        elif tipo == "BUTTONS":
            for idx, botao in enumerate(comp.get("buttons") or []):
                if isinstance(botao, dict) and str(botao.get("type")).upper() == "URL" and "{{1}}" in str(botao.get("url") or ""):
                    valores = list(variaveis_botao_url or [])
                    if url_idx >= len(valores):
                        raise ValueError("O template tem botão de URL dinâmica. Informe o valor em variaveis_botao_url.")
                    componentes.append({
                        "type": "button", "sub_type": "url", "index": idx,
                        "parameters": [{"type": "text", "text": valores[url_idx]}],
                    })
                    url_idx += 1
    return componentes


# ── Público ─────────────────────────────────────────────────────────────────

def _contato_de_lead(lead) -> dict:
    variaveis = {k: v for k, v in {
        "email": lead.email, "produto": lead.product_name, "valor": lead.price,
    }.items() if v}
    return {"phone": lead.phone, "name": lead.name or "", "vars": variaveis}


def _consulta_leads(db: Session, client_id: int):
    import models
    cliente = db.query(models.Client).filter(models.Client.id == client_id).first()
    if cliente and cliente.project_id:
        return db.query(models.WebhookLead).filter(models.WebhookLead.project_id == cliente.project_id)
    return db.query(models.WebhookLead).filter(models.WebhookLead.client_id == client_id)


def resolver_publico(db: Session, client_id: int, publico: dict) -> Tuple[List[dict], Dict[str, int]]:
    """
    Resolve o público em contatos válidos e conta os excluídos por motivo.
    publico = {"telefones": [{"telefone", "nome", "variaveis"}]} ou
              {"etiquetas": [...], "modo_etiquetas": "OR"|"AND", "excluir_etiquetas": [...]}
    """
    from routers.leads.common_filters import (
        _apply_common_lead_filters, _get_related_client_ids, _get_blocked_suffixes, _get_resting_suffix_map,
    )
    from services.utils.phone_utils import normalize_phone

    excluidos = {"invalido": 0, "duplicado": 0, "bloqueado": 0, "repouso": 0, "etiqueta_excluida": 0}
    brutos: List[dict] = []

    if publico.get("telefones"):
        for item in publico["telefones"]:
            brutos.append({"phone": item.get("telefone"), "name": item.get("nome") or "", "vars": item.get("variaveis") or {}})
    elif publico.get("etiquetas"):
        etiquetas = publico["etiquetas"]
        modo = publico.get("modo_etiquetas") or "OR"
        excluir = publico.get("excluir_etiquetas") or None
        base = _apply_common_lead_filters(
            _consulta_leads(db, client_id), None, None, None, etiquetas, modo,
            None, None, None, None, None, None,
        )
        consulta = base
        if excluir:
            consulta = _apply_common_lead_filters(
                _consulta_leads(db, client_id), None, None, None, etiquetas, modo,
                None, None, None, None, None, None, exclude_tag=excluir,
            )
            excluidos["etiqueta_excluida"] = max(0, base.count() - consulta.count())
        limite = config.max_contatos_disparo() + 1
        brutos = [_contato_de_lead(lead) for lead in consulta.limit(limite).all()]
    else:
        raise ValueError("Informe o público: 'telefones' ou 'etiquetas'.")

    relacionados = _get_related_client_ids(db, client_id)
    bloqueados = _get_blocked_suffixes(db, relacionados)
    repouso = _get_resting_suffix_map(db, relacionados)

    contatos: List[dict] = []
    vistos = set()
    for item in brutos:
        telefone = normalize_phone(str(item.get("phone") or ""))
        if not telefone or len(telefone) < 10:
            excluidos["invalido"] += 1
            continue
        if telefone in vistos:
            excluidos["duplicado"] += 1
            continue
        vistos.add(telefone)
        sufixo = telefone[-8:]
        if sufixo in bloqueados:
            excluidos["bloqueado"] += 1
            continue
        if sufixo in repouso:
            excluidos["repouso"] += 1
            continue
        contatos.append({"phone": telefone, "name": str(item.get("name") or "").strip(), "vars": item.get("vars") or {}})

    if len(contatos) > config.max_contatos_disparo():
        raise ValueError(
            f"O público tem mais de {config.max_contatos_disparo()} contatos válidos, acima do limite por disparo via MCP. "
            "Divida em disparos menores."
        )
    return contatos, excluidos


# ── Prévia ──────────────────────────────────────────────────────────────────

def renderizar_amostras(template, componentes: List[dict], contatos: List[dict], quantidade: int = 3) -> List[dict]:
    """Renderiza a mensagem final para os primeiros contatos (como o envio resolveria)."""
    from services.utils.bulk_helpers import sanitize_template_components, render_template_body
    amostras = []
    for contato in contatos[:quantidade]:
        resolvidos = sanitize_template_components(
            componentes, contact_name=contato.get("name"), contact_phone=contato.get("phone"),
            contact_vars=contato.get("vars"), template_body=template.body,
        )
        amostras.append({
            "telefone": contato.get("phone"),
            "nome": contato.get("name"),
            "mensagem": render_template_body(template.body or "", resolvidos, contact_name=contato.get("name")),
        })
    return amostras


def estimar_custo(categoria: Optional[str], total: int) -> Tuple[float, float]:
    """Retorna (custo_por_mensagem, custo_total) estimados em BRL pela tabela do painel."""
    unitario = _tarifa(categoria)
    return unitario, round(unitario * total, 2)


def mascarar_telefone(telefone: Optional[str]) -> str:
    """Telefone mascarado para a prévia (LGPD): mantém DDI/DDD e os 2 últimos dígitos."""
    digitos = re.sub(r"\D", "", telefone or "")
    if len(digitos) < 6:
        return "****"
    return f"{digitos[:4]}{'*' * (len(digitos) - 6)}{digitos[-2:]}"
