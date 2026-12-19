"""
Camada ASGI do endpoint /mcp.

Antes de entregar a requisição ao SDK MCP, valida a chave de API. Nenhuma
mensagem MCP (initialize, tools/list, tools/call) é processada sem chave válida
com escopo MCP. A identidade fica em scope["state"]["mcp_auth"] para as ferramentas.
"""
import contextlib
import contextvars
import json
from typing import Optional

from core.logger import setup_logger
from core.api_key_auth import ApiKeyInvalida
from . import config
from .autenticacao import autenticar, extrair_token, extrair_ip

logger = setup_logger("mcp_asgi")

# Identidade da chave autenticada na requisição atual (usada em tools/list para filtrar por escopo)
mcp_auth_atual: contextvars.ContextVar[Optional[object]] = contextvars.ContextVar("mcp_auth_atual", default=None)


async def _responder_json(send, status: int, corpo: dict, extra_headers: Optional[list] = None) -> None:
    """Envia uma resposta JSON simples direto pelo protocolo ASGI."""
    payload = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
    headers = [
        (b"content-type", b"application/json; charset=utf-8"),
        (b"content-length", str(len(payload)).encode()),
    ] + (extra_headers or [])
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": payload})


class McpAsgiApp:
    """Aplicação ASGI montada em /mcp: autentica e repassa ao session manager do SDK."""

    def __init__(self, servidor_mcp):
        # O SlowAPIMiddleware identifica o endpoint por __module__ + __name__
        self.__name__ = "mcp_endpoint"
        self._servidor = servidor_mcp
        self._pilha: Optional[contextlib.AsyncExitStack] = None

    async def iniciar(self) -> None:
        """Inicia o session manager do SDK (chamar no startup da API)."""
        if self._pilha is not None:
            return
        from .servidor import preparar_transporte
        preparar_transporte(self._servidor)
        pilha = contextlib.AsyncExitStack()
        await pilha.enter_async_context(self._servidor.session_manager.run())
        self._pilha = pilha
        logger.info("🧩 [MCP] Servidor MCP do ZapVoice iniciado em /mcp")

    async def finalizar(self) -> None:
        """Encerra o session manager (chamar no shutdown da API)."""
        if self._pilha is None:
            return
        try:
            await self._pilha.aclose()
        finally:
            self._pilha = None

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            return

        if not config.mcp_habilitado():
            await _responder_json(send, 404, {"detail": "Servidor MCP desativado."})
            return

        if self._pilha is None:
            await _responder_json(send, 503, {"detail": "Servidor MCP ainda não foi iniciado."})
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        ip = extrair_ip(headers, scope.get("client"))

        import database
        db = database.SessionLocal()
        try:
            auth = autenticar(db, extrair_token(headers), ip)
        except ApiKeyInvalida as e:
            logger.warning(f"⛔ [MCP_AUTH] Requisição recusada ({e.status_code}) de {ip}: {e.motivo}")
            await _responder_json(
                send,
                e.status_code,
                {"detail": e.motivo},
                [(b"www-authenticate", b'Bearer realm="zapvoice-mcp"')],
            )
            return
        except Exception as e:
            logger.error(f"❌ [MCP_AUTH] Erro inesperado ao autenticar: {e}")
            await _responder_json(send, 500, {"detail": "Erro interno ao autenticar."})
            return
        finally:
            db.close()

        scope.setdefault("state", {})["mcp_auth"] = auth
        token_ctx = mcp_auth_atual.set(auth)
        try:
            await self._servidor.session_manager.handle_request(scope, receive, send)
        finally:
            mcp_auth_atual.reset(token_ctx)
