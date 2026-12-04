"""
Ferramentas MCP de templates do WhatsApp (templates:ler / templates:criar).
Reaproveitam routers/whatsapp_modules/template_routes.py.
"""
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, Field
from mcp.server.mcpserver import Context

from core.permissions import require_feature, require_premium
from ..executor import executar, chamar, carregar_usuario
from ..templates_util import resumir_template


class BotaoTemplate(BaseModel):
    """Botão de um template novo."""
    tipo: Literal["QUICK_REPLY", "URL", "PHONE_NUMBER"] = Field("QUICK_REPLY", description="Tipo do botão")
    texto: str = Field(..., min_length=1, max_length=25, description="Texto do botão (máx. 25 caracteres)")
    url: Optional[str] = Field(None, max_length=2000, description="URL (obrigatória se tipo=URL)")
    telefone: Optional[str] = Field(None, max_length=20, description="Telefone (obrigatório se tipo=PHONE_NUMBER)")


async def listar_templates(
    ctx: Context,
    busca: Annotated[Optional[str], Field(description="Filtrar pelo nome", max_length=200)] = None,
    status: Annotated[Optional[str], Field(description="Filtrar por status (APPROVED, PENDING, REJECTED, PAUSED)", max_length=30)] = None,
    incluir_arquivados: Annotated[bool, Field(description="Incluir templates arquivados")] = False,
    pagina: Annotated[int, Field(ge=1, description="Página")] = 1,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 50,
) -> dict:
    """Lista os templates do WhatsApp com corpo, cabeçalho (link da mídia) e botões. Escopo: templates:ler."""
    from routers.whatsapp_modules.template_routes import list_templates as listar_rota

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_feature("whatsapp")(current_user=user)
        templates = await chamar(
            listar_rota, db, auth, user,
            include_archived=incluir_arquivados, include_paused=True,
        )
        if busca:
            termo = busca.strip().lower()
            templates = [t for t in templates if termo in str(t.get("name") or "").lower()]
        if status:
            templates = [t for t in templates if str(t.get("status") or "").upper() == status.strip().upper()]
        total = len(templates)
        inicio = (pagina - 1) * limite
        return {
            "itens": [resumir_template(t) for t in templates[inicio:inicio + limite]],
            "total": total,
            "pagina": pagina,
            "limite": limite,
        }

    return await executar(ctx, "listar_templates", "templates:ler", acao)


async def criar_template(
    ctx: Context,
    nome: Annotated[str, Field(pattern=r"^[a-z0-9_]{1,512}$", description="Nome (minúsculas, números e _)")],
    corpo: Annotated[str, Field(min_length=1, max_length=1024, description="Texto do corpo (variáveis {{1}}, {{2}}...)")],
    categoria: Annotated[Literal["MARKETING", "UTILITY"], Field(description="Categoria do template")] = "MARKETING",
    idioma: Annotated[str, Field(max_length=10, description="Idioma (ex: pt_BR)")] = "pt_BR",
    tipo_cabecalho: Annotated[Literal["NONE", "TEXT", "IMAGE", "VIDEO", "DOCUMENT"], Field(description="Tipo do cabeçalho")] = "NONE",
    texto_cabecalho: Annotated[Optional[str], Field(max_length=60, description="Texto do cabeçalho (se TEXT)")] = None,
    link_midia_cabecalho: Annotated[Optional[str], Field(max_length=2000, description="Link de exemplo da mídia (IMAGE/VIDEO/DOCUMENT)")] = None,
    rodape: Annotated[Optional[str], Field(max_length=60, description="Texto do rodapé")] = None,
    botoes: Annotated[Optional[List[BotaoTemplate]], Field(max_length=10, description="Botões do template")] = None,
) -> dict:
    """
    Cria um template e envia para aprovação na Meta (não envia mensagens a contatos).
    Escopo: templates:criar.
    """
    import schemas
    from routers.whatsapp_modules.template_routes import create_template

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_premium(current_user=user)
        if tipo_cabecalho == "TEXT" and not texto_cabecalho:
            raise ValueError("Informe texto_cabecalho para cabeçalho do tipo TEXT.")
        if tipo_cabecalho in ("IMAGE", "VIDEO", "DOCUMENT") and not link_midia_cabecalho:
            raise ValueError("Informe link_midia_cabecalho para cabeçalho de mídia.")

        botoes_meta = []
        for b in botoes or []:
            if b.tipo == "URL" and not b.url:
                raise ValueError(f"O botão '{b.texto}' do tipo URL precisa de 'url'.")
            if b.tipo == "PHONE_NUMBER" and not b.telefone:
                raise ValueError(f"O botão '{b.texto}' do tipo PHONE_NUMBER precisa de 'telefone'.")
            item = {"type": b.tipo, "text": b.texto}
            if b.url:
                item["url"] = b.url
            if b.telefone:
                item["phone_number"] = b.telefone
            botoes_meta.append(item)

        payload = schemas.WhatsAppTemplateCreate(
            name=nome, category=categoria, language=idioma, header_type=tipo_cabecalho,
            header_text=texto_cabecalho, header_media_url=link_midia_cabecalho,
            body_text=corpo, footer_text=rodape, buttons=botoes_meta,
        )
        resultado = await chamar(create_template, db, auth, user, payload=payload)
        return {"status": "enviado_para_aprovacao", "nome": nome, "resposta_meta": resultado}

    return await executar(ctx, "criar_template", "templates:criar", acao)


FERRAMENTAS = [listar_templates, criar_template]
