"""
Ferramentas MCP de conversas do chat (escopo conversas:ler - dados sensíveis LGPD).
Reaproveitam as rotas de routers/chat (mesmos filtros e formatação do painel).
"""
from typing import Annotated, Literal, Optional

from pydantic import Field
from mcp.server.mcpserver import Context

from ..executor import executar, chamar, carregar_usuario

ESCOPO = "conversas:ler"


async def listar_conversas(
    ctx: Context,
    status: Annotated[Literal["open", "resolved", "pending", "all"], Field(description="Status da conversa")] = "open",
    busca: Annotated[Optional[str], Field(description="Busca por nome ou telefone", max_length=200)] = None,
    etiqueta: Annotated[Optional[str], Field(description="Filtrar por etiqueta", max_length=100)] = None,
    somente_nao_lidas: Annotated[Optional[bool], Field(description="Somente conversas com mensagens não lidas")] = None,
    somente_janela_aberta: Annotated[Optional[bool], Field(description="Somente conversas com janela de 24h aberta")] = None,
    data_inicio: Annotated[Optional[str], Field(description="Data inicial (YYYY-MM-DD)")] = None,
    data_fim: Annotated[Optional[str], Field(description="Data final (YYYY-MM-DD)")] = None,
    pagina: Annotated[int, Field(ge=1, description="Página")] = 1,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 20,
) -> dict:
    """Lista as conversas do chat da empresa, com filtros e paginação. Escopo: conversas:ler."""
    from routers.chat.conversation_modules.list_routes import list_conversations

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        return await chamar(
            list_conversations, db, auth, user,
            tab="todos", status=status, search=busca, label=etiqueta,
            unread_only=somente_nao_lidas, window_open_only=somente_janela_aberta,
            start_date=data_inicio, end_date=data_fim, page=pagina, limit=limite,
        )

    return await executar(ctx, "listar_conversas", ESCOPO, acao)


async def ver_conversa(
    ctx: Context,
    conversa_id: Annotated[int, Field(ge=1, description="ID da conversa")],
    limite_mensagens: Annotated[int, Field(ge=1, le=100, description="Quantidade de mensagens (máx. 100)")] = 50,
    antes_do_id: Annotated[Optional[int], Field(description="Paginação: mensagens anteriores a este ID")] = None,
) -> dict:
    """Mostra os detalhes de uma conversa e suas mensagens mais recentes. Escopo: conversas:ler."""
    from routers.chat.conversation_modules.list_routes import get_conversation_by_id
    from routers.chat.message_routes import list_messages

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        conversa = await chamar(get_conversation_by_id, db, auth, user, conversation_id=conversa_id)
        mensagens = await chamar(
            list_messages, db, auth, user,
            conversation_id=conversa_id, account_id=None, limit=limite_mensagens, before_id=antes_do_id,
        )
        return {"conversa": conversa, "mensagens": mensagens, "total_mensagens_retornadas": len(mensagens)}

    return await executar(ctx, "ver_conversa", ESCOPO, acao)


async def buscar_mensagens(
    ctx: Context,
    conversa_id: Annotated[int, Field(ge=1, description="ID da conversa")],
    texto: Annotated[Optional[str], Field(description="Texto a procurar", max_length=200)] = None,
    data: Annotated[Optional[str], Field(description="Data específica (YYYY-MM-DD)")] = None,
    limite: Annotated[int, Field(ge=1, le=100, description="Máximo de mensagens (máx. 100)")] = 50,
) -> dict:
    """Busca mensagens dentro de uma conversa por texto ou data. Escopo: conversas:ler."""
    from routers.chat.message_search_routes import search_conversation_messages

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        resultado = await chamar(
            search_conversation_messages, db, auth, user,
            conversation_id=conversa_id, query=texto, date=data, limit=limite,
        )
        return resultado if isinstance(resultado, dict) else {"mensagens": resultado}

    return await executar(ctx, "buscar_mensagens", ESCOPO, acao)


FERRAMENTAS = [listar_conversas, ver_conversa, buscar_mensagens]
