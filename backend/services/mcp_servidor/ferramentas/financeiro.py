"""
Ferramentas MCP financeiras (escopo financeiro:ler).
Reaproveitam routers/financial.py (custos da Meta, resumo de disparos e vendas).
"""
from typing import Annotated, Literal, Optional

from pydantic import Field
from mcp.server.mcpserver import Context

from ..executor import executar, chamar, carregar_usuario

ESCOPO = "financeiro:ler"
_Mes = Annotated[Optional[str], Field(pattern=r"^\d{4}-\d{2}$", description="Mês no formato YYYY-MM (padrão: atual)")]
_Periodo = Literal["daily", "weekly", "monthly", "yearly"]


async def custos_meta(ctx: Context, mes: _Mes = None) -> dict:
    """Custos detalhados da Meta por categoria (marketing, utilidade, serviço). Escopo: financeiro:ler."""
    from routers.financial import get_meta_costs_endpoint

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        return await chamar(get_meta_costs_endpoint, db, auth, user, month=mes)

    return await executar(ctx, "custos_meta", ESCOPO, acao)


async def resumo_disparos(
    ctx: Context,
    periodo: Annotated[_Periodo, Field(description="Agrupamento do resumo")] = "monthly",
    origem: Annotated[Literal["all", "bulk", "webhook", "other"], Field(description="Origem dos disparos")] = "all",
    mes: _Mes = None,
) -> dict:
    """Resumo financeiro dos disparos (quantidade e custo) por período e origem. Escopo: financeiro:ler."""
    from routers.financial import get_financial_summary

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        return await chamar(get_financial_summary, db, auth, user, period=periodo, source=origem, month=mes)

    return await executar(ctx, "resumo_disparos", ESCOPO, acao)


async def vendas_por_produto(
    ctx: Context,
    periodo: Annotated[_Periodo, Field(description="Agrupamento")] = "monthly",
    status: Annotated[Literal["all", "approved", "pending", "refunded", "canceled"], Field(description="Status da venda")] = "all",
    plataforma: Annotated[str, Field(max_length=60, description="all ou nome da plataforma (hotmart, kiwify...)")] = "all",
    produto: Annotated[str, Field(max_length=500, description="all ou nomes separados por vírgula")] = "all",
    etiqueta: Annotated[Optional[str], Field(max_length=200, description="Filtrar por etiqueta de contato")] = None,
    data_inicio: Annotated[Optional[str], Field(description="Data inicial (YYYY-MM-DD)")] = None,
    data_fim: Annotated[Optional[str], Field(description="Data final (YYYY-MM-DD)")] = None,
) -> dict:
    """Métricas de vendas recebidas pelos webhooks, por produto e período. Escopo: financeiro:ler."""
    from routers.financial import get_financial_sales

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        return await chamar(
            get_financial_sales, db, auth, user,
            period=periodo, status=status, platform=plataforma, product=produto,
            label=etiqueta, start_date=data_inicio, end_date=data_fim,
        )

    return await executar(ctx, "vendas_por_produto", ESCOPO, acao)


FERRAMENTAS = [custos_meta, resumo_disparos, vendas_por_produto]
