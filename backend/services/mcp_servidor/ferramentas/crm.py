"""
Ferramentas MCP do CRM, somente leitura (escopo crm:ler).
Reaproveitam routers/crm.py e routers/crm_products.py.
"""
from typing import Annotated, List, Optional

from pydantic import Field
from mcp.server.mcpserver import Context

from core.permissions import require_user
from ..executor import executar, chamar, carregar_usuario, serializar

ESCOPO = "crm:ler"


async def listar_funis_venda_crm(ctx: Context) -> dict:
    """Lista os funis de venda (pipelines) do CRM. Escopo: crm:ler."""
    from schemas_domain import crm as schemas_crm
    from routers.crm import list_pipelines

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        itens = await chamar(list_pipelines, db, auth, user)
        return {"itens": serializar(itens, List[schemas_crm.SalesPipelineResponse])}

    return await executar(ctx, "listar_funis_venda_crm", ESCOPO, acao)


async def listar_etapas_crm(
    ctx: Context,
    funil_venda_id: Annotated[int, Field(ge=1, description="ID do funil de venda (pipeline)")],
) -> dict:
    """Lista as etapas (colunas) de um funil de venda do CRM. Escopo: crm:ler."""
    from schemas_domain import crm as schemas_crm
    from routers.crm import list_stages

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        itens = await chamar(list_stages, db, auth, user, pipeline_id=funil_venda_id)
        return {"itens": serializar(itens, List[schemas_crm.SalesPipelineStageResponse])}

    return await executar(ctx, "listar_etapas_crm", ESCOPO, acao)


async def listar_negocios_crm(
    ctx: Context,
    funil_venda_id: Annotated[int, Field(ge=1, description="ID do funil de venda (pipeline)")],
    negocios_por_etapa: Annotated[int, Field(ge=1, le=100, description="Máximo de negócios por etapa (máx. 100)")] = 20,
) -> dict:
    """Quadro do CRM: etapas com seus negócios (cards), valores e totais. Escopo: crm:ler."""
    from schemas_domain import crm as schemas_crm
    from routers.crm import get_pipeline_board

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        quadro = await chamar(get_pipeline_board, db, auth, user, pipeline_id=funil_venda_id, stage_limit=negocios_por_etapa)
        return serializar(quadro, schemas_crm.SalesPipelineBoardResponse)

    return await executar(ctx, "listar_negocios_crm", ESCOPO, acao)


async def buscar_negocio_por_telefone(
    ctx: Context,
    telefone: Annotated[str, Field(min_length=8, max_length=30, description="Telefone do contato")],
    funil_venda_id: Annotated[Optional[int], Field(description="Restringir a um funil de venda")] = None,
) -> dict:
    """Busca o negócio (card) do CRM de um contato pelo telefone. Escopo: crm:ler."""
    from schemas_domain import crm as schemas_crm
    from routers.crm import get_deal_by_phone

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        negocio = await chamar(get_deal_by_phone, db, auth, user, phone=telefone, pipeline_id=funil_venda_id)
        return {"negocio": serializar(negocio, Optional[schemas_crm.SalesDealResponse])}

    return await executar(ctx, "buscar_negocio_por_telefone", ESCOPO, acao)


async def listar_produtos_crm(
    ctx: Context,
    incluir_inativos: Annotated[bool, Field(description="Incluir produtos inativos")] = False,
) -> dict:
    """Lista o catálogo de produtos do CRM. Escopo: crm:ler."""
    from schemas_domain import crm as schemas_crm
    from routers.crm_products import list_products

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        itens = await chamar(list_products, db, auth, user, include_inactive=incluir_inativos)
        return {"itens": serializar(itens, List[schemas_crm.CRMProductResponse])}

    return await executar(ctx, "listar_produtos_crm", ESCOPO, acao)


FERRAMENTAS = [listar_funis_venda_crm, listar_etapas_crm, listar_negocios_crm, buscar_negocio_por_telefone, listar_produtos_crm]
