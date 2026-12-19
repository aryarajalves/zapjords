"""
Ferramentas MCP de contatos (contatos:ler), leitura de bloqueados (bloqueados:ler)
e bloqueio/desbloqueio (bloqueados:escrever).
Reaproveitam routers/leads/query_routes.py e routers/blocked.py.
"""
from typing import Annotated, List, Literal, Optional

from pydantic import Field
from mcp.server.mcpserver import Context

from core.permissions import require_feature, require_premium, require_user
from ..executor import executar, chamar, carregar_usuario, serializar
from .. import config

ESCOPO_CONTATOS = "contatos:ler"
ESCOPO_BLOQUEADOS = "bloqueados:ler"
ESCOPO_BLOQUEADOS_ESCRITA = "bloqueados:escrever"

_FiltroBloqueio = Optional[Literal["blocked", "resting", "normal", "not_blocked"]]


async def listar_contatos(
    ctx: Context,
    busca: Annotated[Optional[str], Field(description="Busca por nome, telefone ou e-mail", max_length=200)] = None,
    etiquetas: Annotated[Optional[List[str]], Field(description="Etiquetas que o contato deve ter")] = None,
    modo_etiquetas: Annotated[Literal["OR", "AND"], Field(description="OR = qualquer etiqueta, AND = todas")] = "OR",
    excluir_etiquetas: Annotated[Optional[List[str]], Field(description="Remove contatos com estas etiquetas")] = None,
    produto: Annotated[Optional[str], Field(description="Nome do produto", max_length=200)] = None,
    tipo_evento: Annotated[Optional[str], Field(description="Último evento (ex: compra_aprovada)", max_length=120)] = None,
    data_inicio: Annotated[Optional[str], Field(description="Data inicial (YYYY-MM-DD)")] = None,
    data_fim: Annotated[Optional[str], Field(description="Data final (YYYY-MM-DD)")] = None,
    situacao_bloqueio: Annotated[_FiltroBloqueio, Field(description="blocked, resting, normal ou not_blocked")] = None,
    ddi: Annotated[Optional[str], Field(description="Filtrar por DDI (ex: 55)", max_length=4)] = None,
    ddd: Annotated[Optional[str], Field(description="Filtrar por DDD (ex: 11)", max_length=3)] = None,
    pular: Annotated[int, Field(ge=0, description="Quantidade de registros a pular (paginação)")] = 0,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 50,
) -> dict:
    """Lista os contatos (aba Contatos) com filtros e paginação. Escopo: contatos:ler."""
    import schemas
    from routers.leads.query_routes import list_leads

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_feature("leads")(current_user=user)
        resultado = await chamar(
            list_leads, db, auth, user,
            skip=pular, limit=limite, search=busca, event_type=tipo_evento, product_name=produto,
            tag=etiquetas, tag_mode=modo_etiquetas, exclude_tag=excluir_etiquetas,
            date_from=data_inicio, date_to=data_fim, block_status=situacao_bloqueio,
            filter_ddi=ddi, filter_ddd=ddd,
        )
        return serializar(resultado, schemas.WebhookLeadListResponse)

    return await executar(ctx, "listar_contatos", ESCOPO_CONTATOS, acao)


async def exportar_contatos(
    ctx: Context,
    busca: Annotated[Optional[str], Field(description="Busca por nome, telefone ou e-mail", max_length=200)] = None,
    etiquetas: Annotated[Optional[List[str]], Field(description="Etiquetas que o contato deve ter")] = None,
    modo_etiquetas: Annotated[Literal["OR", "AND"], Field(description="OR = qualquer etiqueta, AND = todas")] = "OR",
    excluir_etiquetas: Annotated[Optional[List[str]], Field(description="Remove contatos com estas etiquetas")] = None,
    produto: Annotated[Optional[str], Field(description="Nome do produto", max_length=200)] = None,
    data_inicio: Annotated[Optional[str], Field(description="Data inicial (YYYY-MM-DD)")] = None,
    data_fim: Annotated[Optional[str], Field(description="Data final (YYYY-MM-DD)")] = None,
    situacao_bloqueio: Annotated[_FiltroBloqueio, Field(description="blocked, resting, normal ou not_blocked")] = None,
) -> dict:
    """
    Exporta os contatos filtrados em CSV (separador ';') e devolve o conteúdo como texto.
    O número de linhas é limitado por MCP_EXPORT_MAX_ROWS. Escopo: contatos:ler.
    """
    from routers.leads.query_routes import export_leads_csv

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        resposta = await chamar(
            export_leads_csv, db, auth, user,
            search=busca, tag=etiquetas, tag_mode=modo_etiquetas, exclude_tag=excluir_etiquetas,
            product_name=produto, date_from=data_inicio, date_to=data_fim, block_status=situacao_bloqueio,
        )
        maximo = config.max_linhas_exportacao()
        linhas: List[str] = []
        truncado = False
        pendente = ""
        iterador = resposta.body_iterator
        async for pedaco in iterador:
            texto = pedaco.decode("utf-8") if isinstance(pedaco, bytes) else str(pedaco)
            partes = (pendente + texto).split("\n")
            pendente = partes.pop()
            linhas.extend(partes)
            # +1 por causa da linha de cabeçalho
            if len(linhas) > maximo + 1:
                truncado = True
                break
        if not truncado and pendente:
            linhas.append(pendente)
        if hasattr(iterador, "aclose"):
            try:
                await iterador.aclose()
            except Exception:
                pass
        linhas = [l.rstrip("\r") for l in linhas if l.strip()]
        if len(linhas) > maximo + 1:
            linhas = linhas[: maximo + 1]
            truncado = True
        csv_texto = "\n".join(linhas).lstrip("﻿")
        return {
            "formato": "csv",
            "separador": ";",
            "total_linhas": max(0, len(linhas) - 1),
            "truncado": truncado,
            "limite_linhas": maximo,
            "csv": csv_texto,
        }

    return await executar(ctx, "exportar_contatos", ESCOPO_CONTATOS, acao)


async def consultar_contato_por_telefone(
    ctx: Context,
    telefone: Annotated[str, Field(description="Telefone com DDI e DDD (ex: 5511999998888)", min_length=8, max_length=30)],
) -> dict:
    """
    Retorna os dados do contato, etiquetas, se está bloqueado, se está em repouso
    e se a janela de 24h do WhatsApp está aberta. Escopo: contatos:ler.
    """
    from ..contato_telefone import consultar_contato

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        return await consultar_contato(db, auth.client_id, telefone)

    return await executar(ctx, "consultar_contato_por_telefone", ESCOPO_CONTATOS, acao)


async def listar_bloqueados(
    ctx: Context,
    busca: Annotated[Optional[str], Field(description="Busca por telefone, nome ou e-mail", max_length=200)] = None,
    motivo: Annotated[Optional[str], Field(description="Filtrar por motivo do bloqueio", max_length=200)] = None,
    pagina: Annotated[int, Field(ge=1, description="Página")] = 1,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 50,
) -> dict:
    """Lista os contatos bloqueados da empresa. Escopo: bloqueados:ler."""
    from routers.blocked import list_blocked_contacts, BlockedContactPaginatedResponse

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        resultado = await chamar(
            list_blocked_contacts, db, auth, user,
            page=pagina, limit=limite, search=busca, reason=motivo,
        )
        return serializar(resultado, BlockedContactPaginatedResponse)

    return await executar(ctx, "listar_bloqueados", ESCOPO_BLOQUEADOS, acao)


async def bloquear_contato(
    ctx: Context,
    telefone: Annotated[Optional[str], Field(description="Telefone com DDI e DDD (ex: 5511999998888)", max_length=30)] = None,
    email: Annotated[Optional[str], Field(description="E-mail opcional para bloquear", max_length=255)] = None,
    nome: Annotated[Optional[str], Field(description="Nome do contato", max_length=200)] = None,
    motivo: Annotated[Optional[str], Field(description="Motivo do bloqueio (ex: Botão de bloqueio no AgentFlow)", max_length=300)] = "Bloqueio via MCP",
) -> dict:
    """Envia um contato (telefone e/ou e-mail) para a aba Contatos Bloqueados. Escopo: bloqueados:escrever."""
    from routers.blocked import block_contact, BlockedContactCreate, BlockedContactResponse

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_premium(current_user=user)
        dados = BlockedContactCreate(
            phone=telefone,
            email=email,
            name=nome,
            reason=(motivo or "Bloqueio via MCP").strip(),
        )
        criado = await chamar(block_contact, db, auth, user, data=dados)
        return {"bloqueado": serializar(criado, BlockedContactResponse)}

    return await executar(ctx, "bloquear_contato", ESCOPO_BLOQUEADOS_ESCRITA, acao)


async def desbloquear_contato(
    ctx: Context,
    telefone: Annotated[str, Field(description="Telefone do contato para remover do bloqueio ou repouso", min_length=8, max_length=30)],
) -> dict:
    """Remove um contato da aba Contatos Bloqueados (ou repouso) pelo telefone. Escopo: bloqueados:escrever."""
    from routers.blocked import unblock_contact_by_phone

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_premium(current_user=user)
        await chamar(unblock_contact_by_phone, db, auth, user, phone=telefone)
        return {"ok": True, "telefone": telefone, "mensagem": "Contato removido da lista de bloqueio/repouso."}

    return await executar(ctx, "desbloquear_contato", ESCOPO_BLOQUEADOS_ESCRITA, acao)


FERRAMENTAS = [
    listar_contatos,
    exportar_contatos,
    consultar_contato_por_telefone,
    listar_bloqueados,
    bloquear_contato,
    desbloquear_contato,
]
