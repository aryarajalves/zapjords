"""
Ferramentas MCP da conta do WhatsApp Business (escopo waba:ler).
Reaproveitam routers/waba_payment.py e routers/whatsapp_profile.py.
"""
from typing import Annotated

from pydantic import Field
from mcp.server.mcpserver import Context

from core.permissions import require_user
from ..executor import executar, chamar, carregar_usuario

ESCOPO = "waba:ler"

# Campos de saúde extraídos do perfil (sem dados de configuração/token)
CAMPOS_SAUDE = (
    "display_phone_number", "verified_name", "quality_rating", "messaging_limit_tier",
    "name_status", "verification_status", "account_review_status", "current_usage",
)


async def status_pagamento_waba(ctx: Context) -> dict:
    """Status mais recente da forma de pagamento da conta WABA na Meta. Escopo: waba:ler."""
    from routers.waba_payment import get_payment_status

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        return await chamar(get_payment_status, db, auth, user)

    return await executar(ctx, "status_pagamento_waba", ESCOPO, acao)


async def historico_pagamento_waba(
    ctx: Context,
    pular: Annotated[int, Field(ge=0, description="Registros a pular (paginação)")] = 0,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 20,
) -> dict:
    """Histórico das verificações de pagamento da conta WABA. Escopo: waba:ler."""
    from routers.waba_payment import get_payment_history

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        itens = await chamar(get_payment_history, db, auth, user, limit=limite, offset=pular)
        return {"itens": itens, "pular": pular, "limite": limite}

    return await executar(ctx, "historico_pagamento_waba", ESCOPO, acao)


async def saude_waba(ctx: Context) -> dict:
    """
    Saúde do número do WhatsApp: classificação de qualidade, limite de mensagens,
    status do nome/verificação e envios do dia. Escopo: waba:ler.
    """
    from routers.whatsapp_profile import get_whatsapp_profile

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        perfil = await chamar(get_whatsapp_profile, db, auth, user)
        if isinstance(perfil, dict) and perfil.get("error"):
            raise ValueError(perfil["error"])
        return {campo: (perfil or {}).get(campo) for campo in CAMPOS_SAUDE}

    return await executar(ctx, "saude_waba", ESCOPO, acao)


FERRAMENTAS = [status_pagamento_waba, historico_pagamento_waba, saude_waba]
