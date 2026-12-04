"""Ferramentas expostas pelo servidor MCP do ZapVoice, agrupadas por domínio."""
from . import conversas, contatos, templates, disparos, disparos_criar, funis, webhooks, financeiro, waba, crm

# Ordem de registro = ordem exibida em tools/list
MODULOS = [conversas, contatos, templates, disparos, disparos_criar, funis, webhooks, financeiro, waba, crm]


def todas_ferramentas() -> list:
    """Retorna todas as funções de ferramenta registráveis."""
    funcoes = []
    for modulo in MODULOS:
        funcoes.extend(modulo.FERRAMENTAS)
    return funcoes
