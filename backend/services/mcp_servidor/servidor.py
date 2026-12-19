"""
Criação do servidor MCP do ZapVoice (SDK oficial 'mcp', MCPServer - antigo FastMCP)
com transporte Streamable HTTP em modo stateless + respostas JSON.

Stateless: cada requisição é independente (funciona com várias réplicas da API
no Docker Swarm, sem sessão presa a um container).
"""
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp_types import Tool as MCPTool

from .asgi import mcp_auth_atual
from .ferramentas import todas_ferramentas

# Mapa explícito ferramenta -> escopo exigido (usado para filtrar tools/list por chave)
ESCOPO_POR_FERRAMENTA = {
    # Conversas
    "listar_conversas": "conversas:ler",
    "ver_conversa": "conversas:ler",
    "buscar_mensagens": "conversas:ler",
    "listar_midias_conversa": "conversas:ler",
    # Contatos e bloqueados
    "listar_contatos": "contatos:ler",
    "exportar_contatos": "contatos:ler",
    "consultar_contato_por_telefone": "contatos:ler",
    "listar_bloqueados": "bloqueados:ler",
    "bloquear_contato": "bloqueados:escrever",
    "desbloquear_contato": "bloqueados:escrever",
    # Templates
    "listar_templates": "templates:ler",
    "criar_template": "templates:criar",
    # Disparos (leitura)
    "listar_disparos": "disparos:ler",
    "ver_disparo": "disparos:ler",
    "mensagens_disparo": "disparos:ler",
    "listar_falhas_disparo": "disparos:ler",
    "historico_disparo_completo": "disparos:ler",
    "listar_rascunhos_disparo": "disparos:ler",
    # Disparos (criação/gestão)
    "preparar_disparo": "disparos:criar",
    "confirmar_disparo": "disparos:criar",
    "cancelar_disparo": "disparos:criar",
    # Funis
    "listar_funis": "funis:ler",
    "ver_funil": "funis:ler",
    "criar_funil_simplificado": "funis:criar",
    "disparar_funil": "funis:disparar",
    # Webhooks
    "listar_webhooks": "webhooks:ler",
    "ver_webhook": "webhooks:ler",
    "historico_webhook": "webhooks:ler",
    "disparos_webhook": "webhooks:ler",
    "criar_webhook": "webhooks:criar",
    # Financeiro
    "custos_meta": "financeiro:ler",
    "resumo_disparos": "financeiro:ler",
    "vendas_por_produto": "financeiro:ler",
    # WABA
    "status_pagamento_waba": "waba:ler",
    "historico_pagamento_waba": "waba:ler",
    "saude_waba": "waba:ler",
    # CRM
    "listar_funis_venda_crm": "crm:ler",
    "listar_etapas_crm": "crm:ler",
    "listar_negocios_crm": "crm:ler",
    "buscar_negocio_por_telefone": "crm:ler",
    "listar_produtos_crm": "crm:ler",
    "mover_negocio_etapa_crm": "crm:escrever",
    "criar_ou_mover_negocio_crm": "crm:escrever",
}


class McpServidorComEscopo(MCPServer):
    """Filtra tools/list para exibir apenas as ferramentas permitidas pelos escopos da chave."""

    async def list_tools(self) -> list[MCPTool]:
        auth = mcp_auth_atual.get()
        tools = await super().list_tools()
        if auth is None:
            return tools
        escopos = getattr(auth, "escopos", None) or set()
        return [
            t for t in tools
            if ESCOPO_POR_FERRAMENTA.get(t.name) in escopos
        ]

INSTRUCOES = (
    "Servidor MCP do ZapVoice (automação de WhatsApp). Todas as ferramentas atuam apenas "
    "na empresa da chave de API usada. Cada ferramenta exige um escopo (ex: contatos:ler); "
    "chamadas sem o escopo são negadas. Listagens são paginadas (máx. 100 itens). "
    "Nenhuma ferramenta envia mensagens diretamente: disparos em massa (preparar_disparo) viram "
    "rascunhos que exigem aprovação no ZapVoice ou confirmação com código (se a chave permitir). Arquivos (fotos, vídeos, documentos) "
    "nunca são devolvidos: apenas o link para baixar (campo link_midia, temporário para mídias do WhatsApp)."
)


def criar_servidor_mcp() -> MCPServer:
    """Instancia o servidor, registra as ferramentas e prepara o session manager."""
    servidor = McpServidorComEscopo(
        name="zapvoice",
        title="ZapVoice",
        version="1.0.0",
        instructions=INSTRUCOES,
    )
    for funcao in todas_ferramentas():
        servidor.add_tool(funcao, name=funcao.__name__)
    return servidor


def preparar_transporte(servidor: MCPServer) -> None:
    """
    (Re)cria o session manager do Streamable HTTP. O SDK só permite um run() por
    session manager, então ele é recriado a cada startup da API (ex: nos testes).
    """
    # A autenticação é feita pela camada ASGI (asgi.py). A proteção contra DNS rebinding
    # do SDK é desligada porque a API fica atrás do proxy reverso e exige chave em toda chamada.
    servidor.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
