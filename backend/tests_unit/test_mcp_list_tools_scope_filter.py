from types import SimpleNamespace

import pytest

from services.mcp_servidor.asgi import mcp_auth_atual
from services.mcp_servidor.ferramentas import todas_ferramentas
from services.mcp_servidor.servidor import ESCOPO_POR_FERRAMENTA, criar_servidor_mcp


def test_todas_ferramentas_mapeadas_no_filtro_de_escopo():
    nomes = {fn.__name__ for fn in todas_ferramentas()}
    faltando = nomes - set(ESCOPO_POR_FERRAMENTA.keys())
    assert not faltando, f"Ferramentas sem escopo mapeado em ESCOPO_POR_FERRAMENTA: {sorted(faltando)}"


@pytest.mark.asyncio
async def test_list_tools_filtra_por_escopo_crm():
    servidor = criar_servidor_mcp()
    auth = SimpleNamespace(escopos={"crm:ler"})
    token = mcp_auth_atual.set(auth)
    try:
        tools = await servidor.list_tools()
    finally:
        mcp_auth_atual.reset(token)

    nomes = {t.name for t in tools}
    assert nomes == {
        "listar_funis_venda_crm",
        "listar_etapas_crm",
        "listar_negocios_crm",
        "buscar_negocio_por_telefone",
        "listar_produtos_crm",
    }


@pytest.mark.asyncio
async def test_list_tools_filtra_multiplos_escopos_e_escopo_vazio():
    servidor = criar_servidor_mcp()

    token = mcp_auth_atual.set(SimpleNamespace(escopos={"crm:ler", "contatos:ler"}))
    try:
        tools = await servidor.list_tools()
    finally:
        mcp_auth_atual.reset(token)
    assert len(tools) == 8

    token = mcp_auth_atual.set(SimpleNamespace(escopos=set()))
    try:
        tools_empty = await servidor.list_tools()
    finally:
        mcp_auth_atual.reset(token)
    assert tools_empty == []


@pytest.mark.asyncio
async def test_list_tools_sem_contexto_retorna_todas():
    servidor = criar_servidor_mcp()
    tools = await servidor.list_tools()
    assert len(tools) == len(todas_ferramentas())


@pytest.mark.asyncio
async def test_list_tools_filtra_escopo_crm_escrever():
    servidor = criar_servidor_mcp()
    token = mcp_auth_atual.set(SimpleNamespace(escopos={"crm:escrever"}))
    try:
        tools = await servidor.list_tools()
    finally:
        mcp_auth_atual.reset(token)

    assert {t.name for t in tools} == {
        "mover_negocio_etapa_crm",
        "criar_ou_mover_negocio_crm",
    }


@pytest.mark.asyncio
async def test_list_tools_filtra_escopo_bloqueados_escrever():
    servidor = criar_servidor_mcp()
    token = mcp_auth_atual.set(SimpleNamespace(escopos={"bloqueados:escrever"}))
    try:
        tools = await servidor.list_tools()
    finally:
        mcp_auth_atual.reset(token)

    assert {t.name for t in tools} == {
        "bloquear_contato",
        "desbloquear_contato",
    }


@pytest.mark.asyncio
async def test_list_tools_filtra_escopo_funis_disparar():
    servidor = criar_servidor_mcp()
    token = mcp_auth_atual.set(SimpleNamespace(escopos={"funis:disparar"}))
    try:
        tools = await servidor.list_tools()
    finally:
        mcp_auth_atual.reset(token)

    assert {t.name for t in tools} == {
        "disparar_funil",
    }
