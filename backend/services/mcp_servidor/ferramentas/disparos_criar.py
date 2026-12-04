"""
Ferramentas MCP de disparo em massa (escopo disparos:criar; listagem com disparos:ler).

Fluxo seguro: preparar_disparo NUNCA envia — cria um rascunho com prévia (contatos,
excluídos, custo estimado, amostras). O envio só acontece quando:
  A) um usuário aprova o rascunho no ZapVoice (padrão), ou
  B) a própria chave confirma com o código da prévia (confirmar_disparo), se a
     confirmação automática estiver ligada na chave e o público couber no teto.
"""
from datetime import datetime
from typing import Annotated, Dict, List, Literal, Optional

from pydantic import BaseModel, Field
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError

from ..executor import executar, carregar_usuario
from .. import rate_limit, config
from .. import disparo_rascunho as rascunhos

ESCOPO = "disparos:criar"


class ContatoDisparo(BaseModel):
    telefone: str = Field(..., min_length=1, max_length=30, description="Telefone com DDI/DDD (ex: 5511999998888)")
    nome: Optional[str] = Field(None, max_length=120, description="Nome do contato (usado em {{nome}}/{{primeiro_nome}})")
    variaveis: Optional[Dict[str, str]] = Field(None, description="Valores extras: email, produto, valor")


def _carregar_chave(db, auth):
    import models
    chave = db.query(models.ApiKey).filter(
        models.ApiKey.id == auth.key_id, models.ApiKey.client_id == auth.client_id,
    ).first()
    if not chave:
        raise ToolError("Chave não encontrada.")
    return chave


def _carregar_rascunho(db, auth, rascunho_id: int, mesma_chave: bool = False):
    import models
    consulta = db.query(models.McpDispatchDraft).filter(
        models.McpDispatchDraft.id == rascunho_id,
        models.McpDispatchDraft.client_id == auth.client_id,
    )
    if mesma_chave:
        consulta = consulta.filter(models.McpDispatchDraft.api_key_id == auth.key_id)
    rascunho = consulta.first()
    if not rascunho:
        raise ToolError("Rascunho de disparo não encontrado.")
    return rascunho


def _limite_disparo(auth) -> None:
    permitido, espera = rate_limit.consumir_disparo(auth.chave_ref or str(auth.key_id))
    if not permitido:
        raise ToolError(f"Limite de disparos via MCP atingido para esta chave. Tente novamente em {espera}s.")


async def preparar_disparo(
    ctx: Context,
    nome_template: Annotated[str, Field(min_length=1, max_length=255, description="Nome do template aprovado")],
    idioma: Annotated[Optional[str], Field(max_length=20, description="Idioma do template (ex: pt_BR)")] = None,
    telefones: Annotated[Optional[List[ContatoDisparo]], Field(description="Público por lista de contatos (máx. 10000)", max_length=10000)] = None,
    etiquetas: Annotated[Optional[List[str]], Field(description="Público por etiquetas da aba Contatos", max_length=50)] = None,
    modo_etiquetas: Annotated[Literal["OR", "AND"], Field(description="OR = qualquer etiqueta; AND = todas")] = "OR",
    excluir_etiquetas: Annotated[Optional[List[str]], Field(description="Remove contatos com qualquer destas etiquetas", max_length=50)] = None,
    variaveis: Annotated[Optional[List[str]], Field(description="Valores de {{1}}, {{2}}... do corpo. Aceita {{nome}}, {{primeiro_nome}}, {{telefone}}, {{email}}, {{produto}}, {{valor}}", max_length=20)] = None,
    variaveis_cabecalho: Annotated[Optional[List[str]], Field(description="Valores das variáveis do cabeçalho de texto", max_length=5)] = None,
    link_midia_cabecalho: Annotated[Optional[str], Field(pattern=r"^https?://", max_length=2000, description="URL pública da mídia (templates com cabeçalho de imagem/vídeo/documento)")] = None,
    variaveis_botao_url: Annotated[Optional[List[str]], Field(description="Valores dos botões de URL dinâmica, na ordem", max_length=5)] = None,
    agendar_para: Annotated[Optional[datetime], Field(description="Data/hora ISO 8601 com fuso (vazio = assim que aprovado)")] = None,
    intervalo_segundos: Annotated[int, Field(ge=1, le=3600, description="Intervalo entre lotes (segundos)")] = 5,
    concorrencia: Annotated[int, Field(ge=1, le=50, description="Mensagens simultâneas por lote")] = 1,
) -> dict:
    """
    Prepara um disparo em massa de template SEM ENVIAR: valida o template, monta o público
    (exclui inválidos, duplicados, bloqueados e em repouso), estima o custo e mostra amostras.
    Gera um rascunho que precisa ser aprovado no ZapVoice; se a chave tiver confirmação
    automática ligada, devolve também um código para confirmar_disparo. Escopo: disparos:criar.
    """
    async def acao(db, auth):
        if bool(telefones) == bool(etiquetas):
            raise ToolError("Informe o público por 'telefones' OU por 'etiquetas' (apenas um dos dois).")
        _limite_disparo(auth)
        user = carregar_usuario(db, auth)
        chave = _carregar_chave(db, auth)
        publico = (
            {"telefones": [c.model_dump(exclude_none=True) for c in telefones]}
            if telefones else
            {"etiquetas": etiquetas, "modo_etiquetas": modo_etiquetas, "excluir_etiquetas": excluir_etiquetas or []}
        )
        rascunho, codigo = rascunhos.preparar(db, chave, user, {
            "nome_template": nome_template, "idioma": idioma, "publico": publico,
            "variaveis": variaveis, "variaveis_cabecalho": variaveis_cabecalho,
            "link_midia_cabecalho": link_midia_cabecalho, "variaveis_botao_url": variaveis_botao_url,
            "agendar_para": agendar_para, "intervalo_segundos": intervalo_segundos, "concorrencia": concorrencia,
        })
        resultado = rascunhos.resumo(rascunho)
        if codigo:
            resultado["codigo_confirmacao"] = codigo
            resultado["proximo_passo"] = (
                f"Revise a prévia. Para enviar, chame confirmar_disparo com rascunho_id={rascunho.id} e este código "
                f"(uso único, vale até {resultado['expira_em']}). Teto da chave: {chave.dispatch_max_contacts} contatos."
            )
        else:
            resultado["proximo_passo"] = (
                "Nada foi enviado. O rascunho aguarda aprovação de um usuário no ZapVoice "
                "(Configurações > MCP > Acesso via MCP > Aprovações)."
            )
        return resultado

    return await executar(ctx, "preparar_disparo", ESCOPO, acao)


async def confirmar_disparo(
    ctx: Context,
    rascunho_id: Annotated[int, Field(ge=1, description="ID do rascunho retornado por preparar_disparo")],
    codigo: Annotated[str, Field(min_length=6, max_length=64, description="Código de confirmação da prévia")],
) -> dict:
    """
    Confirma e coloca na fila um rascunho criado por esta chave. Só funciona com a
    confirmação automática ligada na chave, código válido, rascunho dentro da validade
    e público dentro do teto de contatos. Caso contrário, a aprovação deve ser feita
    no ZapVoice. Escopo: disparos:criar.
    """
    async def acao(db, auth):
        _limite_disparo(auth)
        user = carregar_usuario(db, auth)
        chave = _carregar_chave(db, auth)
        rascunho = _carregar_rascunho(db, auth, rascunho_id)
        disparo = rascunhos.confirmar_pela_chave(db, rascunho, chave, user, codigo)
        resultado = rascunhos.resumo(rascunho, disparo=disparo)
        resultado["mensagem"] = f"Disparo #{disparo.id} colocado na fila. Acompanhe com ver_disparo."
        return resultado

    return await executar(ctx, "confirmar_disparo", ESCOPO, acao)


async def cancelar_disparo(
    ctx: Context,
    rascunho_id: Annotated[int, Field(ge=1, description="ID do rascunho (preparar_disparo)")],
) -> dict:
    """
    Cancela um rascunho pendente criado por esta chave ou o disparo gerado por ele,
    enquanto ainda estiver na fila (em andamento, para no próximo lote). Escopo: disparos:criar.
    """
    async def acao(db, auth):
        rascunho = _carregar_rascunho(db, auth, rascunho_id, mesma_chave=True)
        situacao = rascunhos.cancelar(db, rascunho, quem="chave")
        return {"rascunho_id": rascunho.id, "resultado": situacao, "disparo_id": rascunho.trigger_id}

    return await executar(ctx, "cancelar_disparo", ESCOPO, acao)


async def listar_rascunhos_disparo(
    ctx: Context,
    status: Annotated[Optional[Literal["pending_approval", "approved", "rejected", "cancelled", "expired"]], Field(description="Filtrar por status")] = None,
    rascunho_id: Annotated[Optional[int], Field(ge=1, description="Ver um rascunho específico")] = None,
    limite: Annotated[int, Field(ge=1, le=100, description="Máximo de itens (máx. 100)")] = 20,
) -> dict:
    """Lista os rascunhos de disparo criados via MCP e o status da aprovação. Escopo: disparos:ler."""
    import models

    async def acao(db, auth):
        consulta = db.query(models.McpDispatchDraft).filter(models.McpDispatchDraft.client_id == auth.client_id)
        if rascunho_id:
            consulta = consulta.filter(models.McpDispatchDraft.id == rascunho_id)
        if status in ("pending_approval", "expired"):
            # pendentes vencidos viram 'expired' na leitura (expiração preguiçosa)
            consulta = consulta.filter(models.McpDispatchDraft.status.in_(["pending_approval", "expired"]))
        elif status:
            consulta = consulta.filter(models.McpDispatchDraft.status == status)
        itens = consulta.order_by(models.McpDispatchDraft.created_at.desc(), models.McpDispatchDraft.id.desc()).limit(limite * 2).all()
        resultado = []
        for r in itens:
            rascunhos.expirar_se_preciso(db, r)
            if status and r.status != status:
                continue
            disparo = None
            if r.trigger_id:
                disparo = db.query(models.ScheduledTrigger).filter(
                    models.ScheduledTrigger.id == r.trigger_id, models.ScheduledTrigger.client_id == auth.client_id,
                ).first()
            resultado.append(rascunhos.resumo(r, disparo=disparo))
            if len(resultado) >= limite:
                break
        return {"itens": resultado, "validade_rascunho_horas": config.validade_rascunho_horas()}

    return await executar(ctx, "listar_rascunhos_disparo", "disparos:ler", acao)


FERRAMENTAS = [preparar_disparo, confirmar_disparo, cancelar_disparo, listar_rascunhos_disparo]
