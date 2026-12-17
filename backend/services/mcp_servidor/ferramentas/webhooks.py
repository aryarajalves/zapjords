"""
Ferramentas MCP de integrações de webhook (webhooks:ler / webhooks:criar).
Reaproveitam routers/webhooks/*. A criação via MCP NÃO cadastra regras de envio
(mapeamentos de evento -> template/funil): elas são configuradas pelo painel.
"""
from typing import Annotated, List, Literal, Optional

from pydantic import Field
from mcp.server.mcpserver import Context

from ..executor import executar, chamar, carregar_usuario, serializar
from ..historico_disparo import compactar_disparo
from .. import config
from services.unified_labels.helpers import merge_mapping_labels


def url_publica_webhook(integracao: dict) -> str:
    """URL pública que a plataforma externa deve chamar (mesmo formato do painel)."""
    identificador = integracao.get("custom_slug") or integracao.get("id")
    return f"{config.url_publica_base()}/api/webhooks/{identificador}"


def _resumo_integracao(dados: dict, detalhado: bool = False) -> dict:
    item = {
        "id": dados.get("id"),
        "nome": dados.get("name"),
        "plataforma": dados.get("platform"),
        "status": dados.get("status"),
        "slug": dados.get("custom_slug"),
        "url_publica": url_publica_webhook(dados),
        "criado_em": dados.get("created_at"),
        "total_recebimentos": dados.get("history_count"),
        "total_regras": len(dados.get("mappings") or []),
    }
    if detalhado:
        item["regras"] = [
            {
                "evento": m.get("event_type"),
                "template": m.get("template_name"),
                "funil_id": m.get("funnel_id"),
                "atraso_minutos": m.get("delay_minutes"),
                "etiquetas": merge_mapping_labels(m.get("chatwoot_label"), m.get("internal_tags")),
            }
            for m in dados.get("mappings") or []
        ]
        item["filtro_produtos"] = dados.get("product_filtering")
        item["produtos_permitidos"] = dados.get("product_whitelist")
        item["mapeamento_campos"] = dados.get("custom_fields_mapping")
    return item


async def listar_webhooks(
    ctx: Context,
    pular: Annotated[int, Field(ge=0, description="Registros a pular (paginação)")] = 0,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 50,
) -> dict:
    """Lista as integrações de webhook com a URL pública de cada uma. Escopo: webhooks:ler."""
    import schemas
    from routers.webhooks.integrations import list_webhook_integrations

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        itens = await chamar(list_webhook_integrations, db, auth, user, skip=pular, limit=limite)
        dados = serializar(itens, List[schemas.WebhookIntegration])
        return {"itens": [_resumo_integracao(d) for d in dados], "pular": pular, "limite": limite}

    return await executar(ctx, "listar_webhooks", "webhooks:ler", acao)


async def ver_webhook(
    ctx: Context,
    webhook_id: Annotated[str, Field(min_length=36, max_length=36, description="ID (UUID) da integração")],
) -> dict:
    """Mostra uma integração de webhook com suas regras e a URL pública. Escopo: webhooks:ler."""
    import schemas
    from routers.webhooks.integrations import read_webhook_integration

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        item = await chamar(read_webhook_integration, db, auth, user, integration_id=webhook_id)
        return _resumo_integracao(serializar(item, schemas.WebhookIntegration), detalhado=True)

    return await executar(ctx, "ver_webhook", "webhooks:ler", acao)


async def historico_webhook(
    ctx: Context,
    webhook_id: Annotated[str, Field(min_length=36, max_length=36, description="ID (UUID) da integração")],
    busca: Annotated[Optional[str], Field(description="Buscar por nome, telefone ou e-mail", max_length=200)] = None,
    status: Annotated[Optional[str], Field(description="Filtrar por status do processamento", max_length=120)] = None,
    tipo_evento: Annotated[Optional[str], Field(description="Filtrar por tipo de evento", max_length=120)] = None,
    data: Annotated[Optional[str], Field(description="Data (YYYY-MM-DD, fuso de São Paulo)")] = None,
    entrega: Annotated[Optional[Literal["delivered", "pending", "failed"]], Field(description="Status de entrega no WhatsApp")] = None,
    pular: Annotated[int, Field(ge=0, description="Registros a pular (paginação)")] = 0,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 20,
) -> dict:
    """Lista os recebimentos (payloads) de uma integração de webhook. Escopo: webhooks:ler."""
    import schemas
    from routers.webhooks.history import list_webhook_history

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        resultado = await chamar(
            list_webhook_history, db, auth, user,
            integration_id=webhook_id, skip=pular, limit=limite, search=busca, status=status,
            event_type=tipo_evento, date=data, delivery_status=entrega,
        )
        return serializar(resultado, schemas.WebhookHistoryPaginatedResponse)

    return await executar(ctx, "historico_webhook", "webhooks:ler", acao)


async def disparos_webhook(
    ctx: Context,
    webhook_id: Annotated[str, Field(min_length=36, max_length=36, description="ID (UUID) da integração")],
    status: Annotated[Optional[str], Field(description="Filtrar por status do disparo", max_length=40)] = None,
    busca: Annotated[Optional[str], Field(description="Buscar por nome ou telefone", max_length=200)] = None,
    tipo_evento: Annotated[Optional[str], Field(description="Filtrar por tipo de evento", max_length=120)] = None,
    data_inicio: Annotated[Optional[str], Field(description="Data inicial (YYYY-MM-DD)")] = None,
    data_fim: Annotated[Optional[str], Field(description="Data final (YYYY-MM-DD)")] = None,
    pular: Annotated[int, Field(ge=0, description="Registros a pular (paginação)")] = 0,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 50,
) -> dict:
    """Lista os disparos e agendamentos gerados por uma integração de webhook. Escopo: webhooks:ler."""
    import schemas
    from routers.webhooks.dispatches.list_routes import list_dispatches

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        resultado = await chamar(
            list_dispatches, db, auth, user,
            integration_id=webhook_id, skip=pular, limit=limite, status=status, search=busca,
            event_type=tipo_evento, start_date=data_inicio, end_date=data_fim,
        )
        dados = serializar(resultado, schemas.TriggerListResponse)
        dados["items"] = [compactar_disparo(item) for item in dados.get("items", [])]
        return dados

    return await executar(ctx, "disparos_webhook", "webhooks:ler", acao)


async def criar_webhook(
    ctx: Context,
    nome: Annotated[str, Field(min_length=1, max_length=120, description="Nome da integração")],
    plataforma: Annotated[str, Field(min_length=1, max_length=60, description="Plataforma (hotmart, kiwify, eduzz, elementor, outra...)")],
    slug: Annotated[Optional[str], Field(pattern=r"^[a-z0-9][a-z0-9-]{2,60}$", description="Slug opcional da URL (minúsculas, números e hífen)")] = None,
) -> dict:
    """
    Cria uma integração de webhook e devolve a URL pública para cadastrar na plataforma.
    Não cria regras de envio: configure eventos/templates pelo painel. Escopo: webhooks:criar.
    """
    import schemas
    from routers.webhooks.integrations import create_webhook_integration

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        payload = schemas.WebhookIntegrationCreate(
            name=nome.strip(), platform=plataforma.strip().lower(), status="active",
            custom_slug=slug, mappings=[],
        )
        criado = await chamar(create_webhook_integration, db, auth, user, integration=payload)
        dados = serializar(criado, schemas.WebhookIntegration)
        item = _resumo_integracao(dados, detalhado=True)
        item["observacao"] = "Integração criada sem regras de envio. Configure os eventos pelo painel do ZapVoice."
        return item

    return await executar(ctx, "criar_webhook", "webhooks:criar", acao)


FERRAMENTAS = [listar_webhooks, ver_webhook, historico_webhook, disparos_webhook, criar_webhook]
