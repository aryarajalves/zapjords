"""
Execução padronizada das ferramentas MCP.

Toda ferramenta passa por 'executar', que:
  1. Recupera a identidade (chave) validada na camada ASGI.
  2. Confere o escopo exigido pela ferramenta.
  3. Aplica o rate limit por chave (leitura x escrita).
  4. Abre uma sessão de banco, roda a ação e serializa o resultado.
  5. Registra o uso (sucesso/erro, IP, duração) na tabela api_key_usage_logs.

'chamar_endpoint' permite reaproveitar as funções dos routers existentes
(mesma regra de negócio da API REST), preenchendo os parâmetros Query/defaults.
"""
import inspect
import time
from functools import partial
from typing import Any, Awaitable, Callable, Optional

import anyio
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.params import Depends as DependsParam
from pydantic import TypeAdapter
from pydantic.fields import FieldInfo
from pydantic_core import PydanticUndefined
from sqlalchemy.orm import Session

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError

from core.logger import setup_logger
from core.api_key_auth import ApiKeyInvalida
from core.mcp_scopes import escopo_e_escrita
from . import rate_limit
from .autenticacao import McpAuth, autenticar, extrair_token, extrair_ip

logger = setup_logger("mcp_executor")

# Tamanho máximo da mensagem de erro gravada no registro de uso
_MAX_ERRO = 500


def _nova_sessao() -> Session:
    """Abre sessão pelo atributo do módulo (permite a troca feita pelos testes)."""
    import database
    return database.SessionLocal()


def _auth_do_contexto(ctx: Context) -> McpAuth:
    """Lê a identidade guardada pela camada ASGI; se ausente, autentica pelo header."""
    request = None
    try:
        request = ctx.request_context.request
    except Exception:
        request = None

    auth = None
    if request is not None:
        auth = getattr(getattr(request, "state", None), "mcp_auth", None)
    if isinstance(auth, McpAuth):
        return auth

    headers = ctx.headers or {}
    cliente = getattr(request, "client", None) if request is not None else None
    db = _nova_sessao()
    try:
        return autenticar(db, extrair_token(headers), extrair_ip(headers, cliente))
    except ApiKeyInvalida as e:
        raise ToolError(e.motivo)
    finally:
        db.close()


def registrar_uso(auth: McpAuth, ferramenta: str, sucesso: bool, erro: Optional[str], duracao_ms: int) -> None:
    """Grava a chamada no registro de uso (falha aqui nunca derruba a ferramenta)."""
    import models
    db = _nova_sessao()
    try:
        db.add(models.ApiKeyUsageLog(
            api_key_id=auth.key_id,
            client_id=auth.client_id,
            tool=ferramenta[:120],
            success=sucesso,
            error=(erro or None) and str(erro)[:_MAX_ERRO],
            ip=auth.ip,
            duration_ms=duracao_ms,
        ))
        db.commit()
    except Exception as e:
        db.rollback()
        logger.warning(f"⚠️ [MCP_USO] Falha ao registrar uso da chave {auth.key_id} em '{ferramenta}': {e}")
    finally:
        db.close()


def carregar_usuario(db: Session, auth: McpAuth):
    """Carrega o usuário dono da chave na sessão da ferramenta."""
    import models
    user = db.query(models.User).filter(models.User.id == auth.user_id).first()
    if not user or not user.is_active:
        raise ToolError("Usuário dono da chave está inativo.")
    return user


async def executar(
    ctx: Context,
    ferramenta: str,
    escopo: str,
    acao: Callable[[Session, McpAuth], Awaitable[Any]],
) -> Any:
    """Pipeline comum de todas as ferramentas (ver docstring do módulo)."""
    auth = _auth_do_contexto(ctx)
    inicio = time.monotonic()

    def _duracao() -> int:
        return int((time.monotonic() - inicio) * 1000)

    if escopo not in auth.escopos:
        msg = f"Acesso negado: a chave não possui o escopo '{escopo}'."
        registrar_uso(auth, ferramenta, False, msg, _duracao())
        logger.warning(f"⛔ [MCP] Chave {auth.key_id} sem escopo '{escopo}' para '{ferramenta}'")
        raise ToolError(msg)

    permitido, espera = rate_limit.consumir(auth.chave_ref or str(auth.key_id), escopo_e_escrita(escopo))
    if not permitido:
        msg = f"Limite de requisições excedido. Tente novamente em {espera}s."
        registrar_uso(auth, ferramenta, False, msg, _duracao())
        logger.warning(f"🚦 [MCP] Rate limit atingido pela chave {auth.key_id} em '{ferramenta}'")
        raise ToolError(msg)

    db = _nova_sessao()
    erro: Optional[str] = None
    try:
        resultado = await acao(db, auth)
        return jsonable_encoder(resultado)
    except ToolError as e:
        erro = str(e)
        raise
    except HTTPException as e:
        erro = f"{e.status_code}: {e.detail}"
        raise ToolError(erro)
    except ValueError as e:
        erro = str(e)
        raise ToolError(erro)
    except Exception as e:
        erro = f"{type(e).__name__}: {e}"
        logger.error(f"❌ [MCP] Erro inesperado em '{ferramenta}' (chave {auth.key_id}, cliente {auth.client_id}): {e}")
        raise ToolError("Erro interno ao executar a ferramenta. Tente novamente.")
    finally:
        # close() descarta alterações não confirmadas (ferramentas de leitura nunca fazem commit)
        db.close()
        registrar_uso(auth, ferramenta, erro is None, erro, _duracao())


def _resolver_padroes(fn: Callable, kwargs: dict) -> dict:
    """
    Preenche os parâmetros não informados com o valor padrão real.
    Query(...)/Path(...) viram o seu 'default'; dependências (Depends) precisam
    ser passadas explicitamente (ex: db, client_id, current_user).
    """
    argumentos = dict(kwargs)
    for nome, param in inspect.signature(fn).parameters.items():
        if nome in argumentos:
            continue
        padrao = param.default
        if padrao is inspect.Parameter.empty:
            raise TypeError(f"Parâmetro obrigatório '{nome}' não informado para {fn.__name__}")
        if isinstance(padrao, DependsParam):
            raise TypeError(f"Dependência '{nome}' não informada para {fn.__name__}")
        if isinstance(padrao, FieldInfo):
            if padrao.default is not PydanticUndefined:
                argumentos[nome] = padrao.default
            elif padrao.default_factory is not None:
                argumentos[nome] = padrao.default_factory()
            else:
                argumentos[nome] = None
        else:
            argumentos[nome] = padrao
    return argumentos


async def chamar_endpoint(fn: Callable, **kwargs) -> Any:
    """
    Chama a função de um router existente reaproveitando sua regra de negócio.
    Funções síncronas rodam em thread (como o FastAPI faria) para não travar o loop.
    """
    argumentos = _resolver_padroes(fn, kwargs)
    if inspect.iscoroutinefunction(fn):
        return await fn(**argumentos)
    return await anyio.to_thread.run_sync(partial(fn, **argumentos))


async def chamar(fn: Callable, db: Session, auth: McpAuth, user, **kwargs) -> Any:
    """
    Atalho de chamar_endpoint que injeta as dependências comuns dos routers
    (db, client_id/x_client_id e current_user) a partir da chave autenticada.
    O client_id vem SEMPRE da chave: qualquer valor vindo do chamador é ignorado.
    """
    nomes = inspect.signature(fn).parameters
    injetados = {}
    if "db" in nomes:
        injetados["db"] = db
    if "client_id" in nomes:
        injetados["client_id"] = auth.client_id
    if "x_client_id" in nomes:
        injetados["x_client_id"] = auth.client_id
    if "current_user" in nomes:
        injetados["current_user"] = user
    return await chamar_endpoint(fn, **{**kwargs, **injetados})


def serializar(valor: Any, modelo: Any = None) -> Any:
    """
    Converte o retorno de um endpoint em JSON puro.
    Quando o endpoint usa response_model (objetos ORM), informe 'modelo'.
    """
    if modelo is not None:
        adaptador = TypeAdapter(modelo)
        return adaptador.dump_python(adaptador.validate_python(valor, from_attributes=True), mode="json")
    return jsonable_encoder(valor)
