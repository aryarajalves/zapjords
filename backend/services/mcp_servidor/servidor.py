"""
Criação do servidor MCP do ZapVoice (SDK oficial 'mcp', MCPServer - antigo FastMCP)
com transporte Streamable HTTP em modo stateless + respostas JSON.

Stateless: cada requisição é independente (funciona com várias réplicas da API
no Docker Swarm, sem sessão presa a um container).
"""
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from .ferramentas import todas_ferramentas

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
    servidor = MCPServer(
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
