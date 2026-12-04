"""
Catálogo de escopos das chaves de API usadas no servidor MCP do ZapVoice.

Cada ferramenta MCP exige exatamente um escopo. A chave só acessa as ferramentas
cujos escopos foram marcados na criação. Escopos de escrita ("criar") usam o
limite de requisições de escrita; os demais usam o limite de leitura.
"""
from typing import Dict, List, Optional

# Estrutura: escopo -> metadados exibidos no frontend e usados na validação
MCP_SCOPES: Dict[str, dict] = {
    "conversas:ler": {
        "grupo": "Conversas",
        "descricao": "Ler conversas e mensagens do chat (dados pessoais sensíveis - LGPD).",
        "sensivel": True,
        "escrita": False,
    },
    "contatos:ler": {
        "grupo": "Contatos",
        "descricao": "Listar, exportar e consultar contatos por telefone.",
        "sensivel": False,
        "escrita": False,
    },
    "bloqueados:ler": {
        "grupo": "Contatos",
        "descricao": "Listar contatos bloqueados.",
        "sensivel": False,
        "escrita": False,
    },
    "templates:ler": {
        "grupo": "Templates",
        "descricao": "Listar templates do WhatsApp.",
        "sensivel": False,
        "escrita": False,
    },
    "templates:criar": {
        "grupo": "Templates",
        "descricao": "Criar templates e enviá-los para aprovação na Meta.",
        "sensivel": False,
        "escrita": True,
    },
    "disparos:ler": {
        "grupo": "Disparos",
        "descricao": "Ver disparos, mensagens, falhas e histórico completo.",
        "sensivel": False,
        "escrita": False,
    },
    "disparos:criar": {
        "grupo": "Disparos",
        "descricao": "Preparar disparos em massa de template (gera custo). Cada disparo exige aprovação no ZapVoice, salvo se a confirmação automática estiver ligada na chave.",
        "sensivel": False,
        "escrita": True,
        "custo": True,
    },
    "funis:ler": {
        "grupo": "Funis",
        "descricao": "Listar e ver funis com resumo dos passos.",
        "sensivel": False,
        "escrita": False,
    },
    "funis:criar": {
        "grupo": "Funis",
        "descricao": "Criar funis a partir de uma lista simples de passos.",
        "sensivel": False,
        "escrita": True,
    },
    "webhooks:ler": {
        "grupo": "Webhooks",
        "descricao": "Ver integrações de webhook, histórico e disparos.",
        "sensivel": False,
        "escrita": False,
    },
    "webhooks:criar": {
        "grupo": "Webhooks",
        "descricao": "Criar integrações de webhook (sem regras de envio).",
        "sensivel": False,
        "escrita": True,
    },
    "financeiro:ler": {
        "grupo": "Financeiro",
        "descricao": "Custos da Meta, resumo de disparos e vendas por produto.",
        "sensivel": False,
        "escrita": False,
    },
    "waba:ler": {
        "grupo": "WhatsApp (WABA)",
        "descricao": "Status de pagamento, histórico e saúde do número.",
        "sensivel": False,
        "escrita": False,
    },
    "crm:ler": {
        "grupo": "CRM",
        "descricao": "Ver funis de venda, etapas, negócios e produtos do CRM.",
        "sensivel": False,
        "escrita": False,
    },
}

# Validade máxima permitida para uma chave MCP (em dias)
MCP_KEY_MAX_DAYS = 365


def normalizar_escopos(escopos: Optional[List[str]]) -> List[str]:
    """
    Remove duplicados/espaços e valida os escopos informados.
    Lança ValueError se algum escopo não existir no catálogo.
    """
    resultado: List[str] = []
    for escopo in escopos or []:
        valor = str(escopo or "").strip().lower()
        if not valor:
            continue
        if valor not in MCP_SCOPES:
            raise ValueError(f"Escopo desconhecido: '{valor}'")
        if valor not in resultado:
            resultado.append(valor)
    return resultado


def chave_tem_escopo_mcp(escopos: Optional[List[str]]) -> bool:
    """Retorna True se a lista contém ao menos um escopo MCP válido."""
    return any(e in MCP_SCOPES for e in (escopos or []))


def escopo_e_escrita(escopo: str) -> bool:
    """Indica se o escopo é de escrita (usa o limite de escrita do rate limit)."""
    return bool(MCP_SCOPES.get(escopo, {}).get("escrita"))


def listar_catalogo() -> List[dict]:
    """Retorna o catálogo em formato de lista para o frontend."""
    return [{"escopo": nome, **meta} for nome, meta in MCP_SCOPES.items()]
