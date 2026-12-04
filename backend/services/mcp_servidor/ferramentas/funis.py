"""
Ferramentas MCP de funis (funis:ler / funis:criar).
Reaproveitam routers/funnels.py. O funil criado pelo MCP nasce SEM gatilhos
(palavra-chave / nova conversa) para não disparar mensagens automaticamente:
o usuário ativa os gatilhos pelo painel depois de revisar.
"""
from typing import Annotated, List, Optional

from pydantic import Field
from mcp.server.mcpserver import Context

from core.permissions import require_feature, require_premium, require_user
from ..executor import executar, chamar, carregar_usuario, serializar
from ..funil_resumo import resumir_passos
from ..funil_simplificado import Passo, converter_para_grafo, templates_usados


def _resumo_funil(dados: dict, incluir_passos: bool) -> dict:
    """Formato enxuto do funil + resumo legível dos passos."""
    resumo = resumir_passos(dados.get("steps"))
    item = {
        "id": dados.get("id"),
        "nome": dados.get("name"),
        "descricao": dados.get("description"),
        "etiqueta": dados.get("tag"),
        "ativo": dados.get("is_active"),
        "arquivado": dados.get("is_archived"),
        "gatilho_palavra_chave": dados.get("trigger_phrase"),
        "gatilho_ativo": dados.get("is_trigger_active"),
        "gatilho_nova_conversa": dados.get("trigger_on_new_conversation"),
        "criado_em": dados.get("created_at"),
        "atualizado_em": dados.get("updated_at"),
        "formato": resumo["formato"],
        "total_passos": resumo["total_passos"],
    }
    if incluir_passos:
        item["passos"] = resumo["passos"]
    return item


async def listar_funis(
    ctx: Context,
    arquivados: Annotated[bool, Field(description="Listar os funis arquivados em vez dos ativos")] = False,
    pular: Annotated[int, Field(ge=0, description="Registros a pular (paginação)")] = 0,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 50,
) -> dict:
    """Lista os funis com nome, gatilhos e quantidade de passos. Escopo: funis:ler."""
    import schemas
    from routers.funnels import list_funnels

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_feature("funnels")(current_user=user)
        funis = await chamar(list_funnels, db, auth, user, skip=pular, limit=limite, is_archived=arquivados)
        dados = serializar(funis, List[schemas.Funnel])
        return {"itens": [_resumo_funil(f, incluir_passos=False) for f in dados], "pular": pular, "limite": limite}

    return await executar(ctx, "listar_funis", "funis:ler", acao)


async def ver_funil(
    ctx: Context,
    funil_id: Annotated[int, Field(ge=1, description="ID do funil")],
    incluir_grafo_bruto: Annotated[bool, Field(description="Também devolver o JSON original dos passos")] = False,
) -> dict:
    """Mostra um funil com o resumo legível de cada passo e suas saídas. Escopo: funis:ler."""
    import schemas
    from routers.funnels import read_funnel

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        funil = await chamar(read_funnel, db, auth, user, funnel_id=funil_id)
        dados = serializar(funil, schemas.Funnel)
        item = _resumo_funil(dados, incluir_passos=True)
        if incluir_grafo_bruto:
            item["passos_brutos"] = dados.get("steps")
        return item

    return await executar(ctx, "ver_funil", "funis:ler", acao)


async def criar_funil_simplificado(
    ctx: Context,
    nome: Annotated[str, Field(min_length=1, max_length=120, description="Nome do funil (único na empresa)")],
    passos: Annotated[List[Passo], Field(min_length=1, max_length=50, description=(
        "Lista linear de passos. Tipos: mensagem {texto}, espera {quantidade, unidade}, "
        "template {nome_template, idioma}, midia {url, tipo_midia, legenda}, "
        "botoes {texto, botoes:[{texto, passos}], passos_se_responder_texto} (sempre o último da lista)."
    ))],
    descricao: Annotated[Optional[str], Field(max_length=500, description="Descrição interna")] = None,
    etiqueta: Annotated[Optional[str], Field(max_length=60, description="Etiqueta para organizar o funil")] = None,
) -> dict:
    """
    Cria um funil a partir de uma lista simples de passos, convertendo para o grafo
    do construtor visual. O funil é criado sem gatilhos automáticos. Escopo: funis:criar.
    """
    import models
    import schemas
    from routers.funnels import create_funnel

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_premium(current_user=user)
        await require_feature("funnels")(current_user=user)

        grafo = converter_para_grafo(passos)

        avisos = []
        for nome_tpl in templates_usados(passos):
            existe = db.query(models.WhatsAppTemplateCache.id).filter(
                models.WhatsAppTemplateCache.client_id == auth.client_id,
                models.WhatsAppTemplateCache.name == nome_tpl,
            ).first()
            if not existe:
                avisos.append(f"Template '{nome_tpl}' não encontrado no cache local: confirme o nome antes de usar o funil.")

        payload = schemas.FunnelCreate(
            name=nome.strip(), description=descricao, steps=grafo, tag=etiqueta,
            trigger_phrase=None, is_trigger_active=False, trigger_on_new_conversation=False,
            is_active=True, is_archived=False,
        )
        funil = await chamar(create_funnel, db, auth, user, funnel=payload)
        dados = serializar(funil, schemas.Funnel)
        item = _resumo_funil(dados, incluir_passos=True)
        item["avisos"] = avisos
        item["observacao"] = "Funil criado sem gatilhos automáticos. Revise no construtor visual e ative pelo painel."
        return item

    return await executar(ctx, "criar_funil_simplificado", "funis:criar", acao)


FERRAMENTAS = [listar_funis, ver_funil, criar_funil_simplificado]
