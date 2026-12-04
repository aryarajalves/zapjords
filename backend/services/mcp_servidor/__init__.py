"""
Servidor MCP do ZapVoice: expõe o ZapVoice para outros sistemas/IAs via
Model Context Protocol (Streamable HTTP em /mcp), autenticado por chave de API
com escopos. Não confundir com routers/mcp_servers.py, que CONSOME MCPs externos.
"""
from .asgi import McpAsgiApp
from .servidor import criar_servidor_mcp

_app_mcp = None


def obter_app_mcp() -> McpAsgiApp:
    """Retorna a aplicação ASGI única do /mcp (criada na primeira chamada)."""
    global _app_mcp
    if _app_mcp is None:
        _app_mcp = McpAsgiApp(criar_servidor_mcp())
    return _app_mcp


__all__ = ["McpAsgiApp", "criar_servidor_mcp", "obter_app_mcp"]
