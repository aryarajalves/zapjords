"""
Utilitários para descrever templates do WhatsApp de forma legível (texto do corpo,
cabeçalho com tipo de mídia e link, rodapé e botões). Mídias são sempre devolvidas
como LINK (URL baixável), nunca como arquivo.
"""
from typing import Any, Dict, List, Optional


def _tipo(componente: dict) -> str:
    return str(componente.get("type", "")).upper()


def resumir_estrutura(componentes: Optional[List[dict]]) -> Dict[str, Any]:
    """
    Resume os componentes estruturais do template (formato da Meta):
    HEADER (format + example.header_handle), BODY, FOOTER e BUTTONS.
    """
    resumo: Dict[str, Any] = {"cabecalho": None, "corpo": None, "rodape": None, "botoes": []}
    for comp in componentes or []:
        if not isinstance(comp, dict):
            continue
        tipo = _tipo(comp)
        if tipo == "HEADER":
            formato = str(comp.get("format") or "TEXT").upper()
            link = None
            exemplo = comp.get("example") or {}
            if isinstance(exemplo, dict):
                handles = exemplo.get("header_handle") or exemplo.get("header_url") or []
                if isinstance(handles, list) and handles:
                    link = handles[0]
            resumo["cabecalho"] = {
                "tipo": formato,
                "texto": comp.get("text") if formato == "TEXT" else None,
                "link_midia_exemplo": link,
            }
        elif tipo == "BODY":
            resumo["corpo"] = comp.get("text")
        elif tipo == "FOOTER":
            resumo["rodape"] = comp.get("text")
        elif tipo == "BUTTONS":
            for botao in comp.get("buttons") or []:
                if isinstance(botao, dict):
                    resumo["botoes"].append({
                        "tipo": botao.get("type"),
                        "texto": botao.get("text"),
                        "url": botao.get("url"),
                        "telefone": botao.get("phone_number"),
                    })
    return resumo


def extrair_parametros_envio(componentes: Optional[List[dict]]) -> Dict[str, Any]:
    """
    Lê os componentes usados NO ENVIO (formato de parâmetros da Cloud API):
    mídia do cabeçalho (link), variáveis do corpo e payloads dos botões.
    """
    resultado: Dict[str, Any] = {"midia_cabecalho": None, "variaveis_corpo": [], "botoes": []}
    for comp in componentes or []:
        if not isinstance(comp, dict):
            continue
        tipo = str(comp.get("type", "")).lower()
        parametros = comp.get("parameters") or []
        if tipo == "header":
            for param in parametros:
                ptipo = str(param.get("type", "")).lower()
                if ptipo in ("image", "video", "document"):
                    dados = param.get(ptipo) or {}
                    if isinstance(dados, dict):
                        resultado["midia_cabecalho"] = {
                            "tipo": ptipo.upper(),
                            "link": dados.get("link") or dados.get("url"),
                            "nome_arquivo": dados.get("filename"),
                        }
                elif ptipo == "text":
                    resultado["texto_cabecalho"] = param.get("text")
        elif tipo == "body":
            resultado["variaveis_corpo"] = [p.get("text") for p in parametros if isinstance(p, dict)]
        elif tipo == "button":
            resultado["botoes"].append({
                "indice": comp.get("index"),
                "subtipo": comp.get("sub_type"),
                "parametros": [p.get("payload") or p.get("text") for p in parametros if isinstance(p, dict)],
            })
    return resultado


def resumir_template(template: dict) -> dict:
    """Formato compacto de um template da listagem (dados + estrutura legível)."""
    return {
        "id": template.get("id"),
        "nome": template.get("name"),
        "idioma": template.get("language"),
        "categoria": template.get("category"),
        "status": template.get("status"),
        "arquivado": bool(template.get("is_archived")),
        "fixado": bool(template.get("is_pinned")),
        "etiquetas": template.get("tags") or [],
        "criado_em": template.get("created_at"),
        "estrutura": resumir_estrutura(template.get("components")),
    }
