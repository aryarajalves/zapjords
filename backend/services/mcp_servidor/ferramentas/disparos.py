"""
Ferramentas MCP de disparos (escopo disparos:ler).
Reaproveitam routers/triggers/management.py e routers/triggers/details.py.
Nenhuma ferramenta aqui inicia, retoma ou cancela disparos.
"""
from typing import Annotated, Literal, Optional

from pydantic import Field
from mcp.server.mcpserver import Context

from ..executor import executar, chamar, carregar_usuario, serializar
from ..historico_disparo import compactar_disparo, montar_historico

ESCOPO = "disparos:ler"


async def listar_disparos(
    ctx: Context,
    status: Annotated[Optional[str], Field(description="Filtrar por status (pending, processing, completed, failed, cancelled...)", max_length=40)] = None,
    nome_funil: Annotated[Optional[str], Field(description="Filtrar pelo nome do funil", max_length=200)] = None,
    tipo: Annotated[Optional[str], Field(description="Tipo do disparo (ex: bulk, funnel)", max_length=40)] = None,
    data_inicio: Annotated[Optional[str], Field(description="Data inicial (YYYY-MM-DD)")] = None,
    data_fim: Annotated[Optional[str], Field(description="Data final (YYYY-MM-DD)")] = None,
    incluir_webhooks: Annotated[bool, Field(description="Incluir disparos originados de webhooks")] = False,
    pular: Annotated[int, Field(ge=0, description="Registros a pular (paginação)")] = 0,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 20,
) -> dict:
    """Lista os disparos e agendamentos da empresa (sem as listas de contatos). Escopo: disparos:ler."""
    import schemas
    from routers.triggers.management import list_triggers

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        resultado = await chamar(
            list_triggers, db, auth, user,
            skip=pular, limit=limite, funnel_name=nome_funil, status=status,
            start_date=data_inicio, end_date=data_fim, trigger_type=tipo,
            exclude_webhooks=not incluir_webhooks,
        )
        dados = serializar(resultado, schemas.TriggerListResponse)
        dados["items"] = [compactar_disparo(item) for item in dados.get("items", [])]
        return dados

    return await executar(ctx, "listar_disparos", ESCOPO, acao)


async def ver_disparo(
    ctx: Context,
    disparo_id: Annotated[int, Field(ge=1, description="ID do disparo")],
) -> dict:
    """Mostra os detalhes de um disparo (estatísticas reconciliadas). Escopo: disparos:ler."""
    import schemas
    from routers.triggers.management import get_trigger

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        resultado = await chamar(get_trigger, db, auth, user, trigger_id=disparo_id)
        return compactar_disparo(serializar(resultado, schemas.ScheduledTrigger))

    return await executar(ctx, "ver_disparo", ESCOPO, acao)


async def mensagens_disparo(
    ctx: Context,
    disparo_id: Annotated[int, Field(ge=1, description="ID do disparo")],
    status: Annotated[Optional[Literal["sent", "delivered", "read", "failed", "blocked", "skipped", "interaction", "queue", "retrying", "remaining"]], Field(description="Filtrar por status")] = None,
    telefone: Annotated[Optional[str], Field(description="Buscar por telefone", max_length=30)] = None,
    pular: Annotated[int, Field(ge=0, description="Registros a pular (paginação)")] = 0,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 20,
) -> dict:
    """Lista as mensagens (contatos) de um disparo com status de entrega. Escopo: disparos:ler."""
    from routers.triggers.details import get_trigger_messages

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        return await chamar(
            get_trigger_messages, db, auth, user,
            trigger_id=disparo_id, status_filter=status, search_phone=telefone, skip=pular, limit=limite,
        )

    return await executar(ctx, "mensagens_disparo", ESCOPO, acao)


async def listar_falhas_disparo(
    ctx: Context,
    disparo_id: Annotated[int, Field(ge=1, description="ID do disparo")],
    pagina: Annotated[int, Field(ge=1, description="Página")] = 1,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 50,
) -> dict:
    """Lista as falhas de um disparo com telefone, motivo e horário. Escopo: disparos:ler."""
    from routers.triggers.details import list_failures_json

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        return await chamar(list_failures_json, db, auth, user, trigger_id=disparo_id, page=pagina, limit=limite)

    return await executar(ctx, "listar_falhas_disparo", ESCOPO, acao)


async def historico_disparo_completo(
    ctx: Context,
    disparo_id: Annotated[int, Field(ge=1, description="ID do disparo")],
) -> dict:
    """
    Histórico completo do disparo: dados, template (corpo, cabeçalho com LINK da mídia,
    botões), parâmetros usados no envio, funil, estatísticas e principais motivos de falha.
    Escopo: disparos:ler.
    """
    import models
    import schemas
    from routers.triggers.management import get_trigger

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        resultado = await chamar(get_trigger, db, auth, user, trigger_id=disparo_id)
        dados = serializar(resultado, schemas.ScheduledTrigger)
        trigger = db.query(models.ScheduledTrigger).filter(
            models.ScheduledTrigger.id == disparo_id,
            models.ScheduledTrigger.client_id == auth.client_id,
        ).first()
        return montar_historico(db, auth.client_id, trigger, dados)

    return await executar(ctx, "historico_disparo_completo", ESCOPO, acao)


FERRAMENTAS = [listar_disparos, ver_disparo, mensagens_disparo, listar_falhas_disparo, historico_disparo_completo]
