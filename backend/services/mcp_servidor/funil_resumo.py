"""
Resumo legível dos passos de um funil (formato legado em lista ou grafo do
construtor visual com 'nodes'/'edges'), usado pelas ferramentas MCP de leitura.
"""
from typing import Any, Dict, List, Optional

# Nomes amigáveis dos tipos de nó do construtor visual
NOMES_NOS = {
    "start": "Início",
    "message": "Mensagem", "messageNode": "Mensagem",
    "audioNode": "Áudio",
    "media": "Mídia", "mediaNode": "Mídia",
    "delay": "Espera", "delayNode": "Espera",
    "date": "Data", "dateNode": "Data",
    "condition": "Condição", "conditionNode": "Condição",
    "template": "Template", "templateNode": "Template",
    "sendTemplateNode": "Enviar template", "send_template": "Enviar template",
    "update_contact": "Atualizar contato", "updateContactNode": "Atualizar contato",
    "chatwoot_label": "Etiqueta", "labelNode": "Etiqueta",
    "randomizer": "Randomizador", "randomizerNode": "Randomizador",
    "link_funnel": "Ligar funil", "linkFunnelNode": "Ligar funil",
    "httpRequestNode": "Requisição HTTP", "http_request": "Requisição HTTP",
    "rouletteNode": "Roleta", "localSegmentNode": "Segmentação",
    "pixelNode": "Pixel", "crmActionsNode": "Ações de CRM",
    "businessHoursNode": "Horário comercial", "hotLeadsNode": "Leads quentes",
    "checkWindowNode": "Checar janela 24h", "waitEventNode": "Aguardar evento",
    "inputDataNode": "Coletar dado", "newConversationNode": "Nova conversa",
    "kanbanNode": "Kanban", "folderNode": "Pasta",
    "communityAccountNode": "Criar conta na Comunidade", "bussolaAccountNode": "Criar conta no App da Bússola",
}

_MAX_TEXTO = 300


def _cortar(texto: Any) -> Optional[str]:
    if texto is None:
        return None
    valor = str(texto)
    return valor if len(valor) <= _MAX_TEXTO else valor[:_MAX_TEXTO] + "…"


def _descrever_no(tipo: str, dados: dict) -> str:
    """Frase curta descrevendo o que o nó faz."""
    nome = NOMES_NOS.get(tipo, tipo or "Nó")
    if tipo in ("message", "messageNode"):
        botoes = [b for b in (dados.get("buttons") or []) if str(b).strip()]
        base = f"{nome}: {_cortar(dados.get('content')) or '(vazia)'}"
        return base + (f" | Botões: {', '.join(botoes)}" if botoes else "")
    if tipo in ("delay", "delayNode"):
        return f"{nome}: {dados.get('time') or dados.get('minTime') or 10} {dados.get('unit', 'seconds')}"
    if tipo in ("media", "mediaNode"):
        return f"{nome} ({dados.get('mediaType', 'image')}): {dados.get('mediaUrl') or dados.get('url') or '(sem link)'}"
    if tipo in ("template", "templateNode", "sendTemplateNode", "send_template"):
        return f"{nome}: {dados.get('templateName') or '(não definido)'} [{dados.get('language', 'pt_BR')}]"
    if tipo == "audioNode":
        return f"{nome}: {dados.get('mediaUrl') or dados.get('url') or '(sem link)'}"
    return nome


def _resumir_lista(passos: List[Any]) -> List[dict]:
    """Formato legado: lista sequencial de passos."""
    resultado = []
    for idx, passo in enumerate(passos, start=1):
        dados = passo if isinstance(passo, dict) else {}
        tipo = dados.get("type", "message")
        if tipo == "delay":
            descricao = f"Espera: {dados.get('delay', 0)} {dados.get('timeUnit', 'seconds')}"
        elif tipo == "message":
            descricao = f"Mensagem: {_cortar(dados.get('content'))}"
        else:
            descricao = f"{tipo}: {_cortar(dados.get('content'))}"
        resultado.append({"ordem": idx, "tipo": tipo, "descricao": descricao})
    return resultado


def _resumir_grafo(grafo: Dict[str, Any]) -> List[dict]:
    """Formato grafo: percorre a partir do nó inicial em largura, listando as saídas."""
    nos = {str(n.get("id")): n for n in grafo.get("nodes", []) if isinstance(n, dict)}
    arestas = [e for e in grafo.get("edges", []) if isinstance(e, dict)]
    if not nos:
        return []

    inicio = next(
        (n for n in nos.values() if n.get("type") == "start" or (n.get("data") or {}).get("isStart")),
        None,
    )
    alvos = {str(e.get("target")) for e in arestas}
    if inicio is None:
        inicio = next((n for n in nos.values() if str(n.get("id")) not in alvos), next(iter(nos.values())))

    ordem: List[str] = []
    fila = [str(inicio.get("id"))]
    while fila:
        atual = fila.pop(0)
        if atual in ordem or atual not in nos:
            continue
        ordem.append(atual)
        fila.extend(str(e.get("target")) for e in arestas if str(e.get("source")) == atual)
    # Nós soltos (sem ligação com o início) também aparecem no final
    ordem.extend(nid for nid in nos if nid not in ordem)

    resultado = []
    for idx, nid in enumerate(ordem, start=1):
        no = nos[nid]
        saidas = [
            {"saida": e.get("sourceHandle") or "padrão", "vai_para": str(e.get("target"))}
            for e in arestas if str(e.get("source")) == nid
        ]
        resultado.append({
            "ordem": idx,
            "id": nid,
            "tipo": no.get("type"),
            "inicio": nid == str(inicio.get("id")),
            "descricao": _descrever_no(no.get("type"), no.get("data") or {}),
            "saidas": saidas,
        })
    return resultado


def resumir_passos(passos: Any) -> Dict[str, Any]:
    """Retorna {'formato': 'grafo'|'lista', 'total_passos': n, 'passos': [...]}."""
    if isinstance(passos, dict) and "nodes" in passos:
        itens = _resumir_grafo(passos)
        return {"formato": "grafo", "total_passos": len(itens), "passos": itens}
    if isinstance(passos, list):
        itens = _resumir_lista(passos)
        return {"formato": "lista", "total_passos": len(itens), "passos": itens}
    return {"formato": "desconhecido", "total_passos": 0, "passos": []}
