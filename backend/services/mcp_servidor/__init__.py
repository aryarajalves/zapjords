"""
Servidor MCP do ZapVoice: expõe o ZapVoice para outros sistemas/IAs via
Model Context Protocol (Streamable HTTP em /mcp), autenticado por chave de API
com escopos. Não confundir com routers/mcp_servers.py, que CONSOME MCPs externos.
"""
_app_mcp = None


def obter_app_mcp():
    """
    Retorna a aplicação ASGI única do /mcp (criada na primeira chamada).
    O SDK 'mcp' só é importado aqui: assim os módulos de regra de negócio do pacote
    (ex: disparo_rascunho, usado pela API REST) funcionam mesmo sem o SDK instalado.
    """
    global _app_mcp
    if _app_mcp is None:
        from .asgi import McpAsgiApp
        from .servidor import criar_servidor_mcp
        _app_mcp = McpAsgiApp(criar_servidor_mcp())
    return _app_mcp


__all__ = ["obter_app_mcp"]
