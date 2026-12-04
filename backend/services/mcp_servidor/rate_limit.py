"""
Rate limit por chave de API para as ferramentas MCP.

O slowapi não enxerga as chamadas de ferramenta (todas chegam como POST /mcp),
então o limite é aplicado aqui, por ferramenta chamada, usando a mesma
biblioteca 'limits' do slowapi. Leitura e escrita têm limites separados.
"""
from typing import Tuple

from limits import parse
from limits.storage import storage_from_string
from limits.strategies import MovingWindowRateLimiter

from core.logger import setup_logger
from . import config

logger = setup_logger("mcp_rate_limit")

_storage = None
_limiter = None


def _obter_limiter() -> MovingWindowRateLimiter:
    """Cria o limitador sob demanda (permite trocar o storage via env)."""
    global _storage, _limiter
    if _limiter is None:
        uri = config.storage_rate_limit()
        try:
            _storage = storage_from_string(uri)
        except Exception as e:
            logger.error(f"❌ [MCP_RATE_LIMIT] Storage '{uri.split('@')[-1]}' indisponível ({e}). Usando memória.")
            _storage = storage_from_string("memory://")
        _limiter = MovingWindowRateLimiter(_storage)
    return _limiter


def consumir(chave_id: str, escrita: bool) -> Tuple[bool, int]:
    """
    Registra uma chamada para a chave. Retorna (permitido, segundos_para_liberar).
    'chave_id' deve ser um identificador estável e não sensível (ex: prefixo do hash).
    """
    if not config.rate_limit_habilitado():
        return True, 0

    limiter = _obter_limiter()
    tipo = "escrita" if escrita else "leitura"
    item = parse(config.limite_escrita() if escrita else config.limite_leitura())
    if limiter.hit(item, "mcp", tipo, chave_id):
        return True, 0

    import time
    stats = limiter.get_window_stats(item, "mcp", tipo, chave_id)
    espera = max(1, int(stats.reset_time - time.time()))
    return False, espera


def consumir_disparo(chave_id: str) -> Tuple[bool, int]:
    """Limite extra (MCP_RATE_LIMIT_DISPATCH) para preparar/confirmar disparos em massa."""
    if not config.rate_limit_habilitado():
        return True, 0
    limiter = _obter_limiter()
    item = parse(config.limite_disparos())
    if limiter.hit(item, "mcp", "disparo", chave_id):
        return True, 0
    import time
    stats = limiter.get_window_stats(item, "mcp", "disparo", chave_id)
    return False, max(1, int(stats.reset_time - time.time()))


def resetar() -> None:
    """Zera os contadores (usado nos testes)."""
    global _storage, _limiter
    if _storage is not None:
        try:
            _storage.reset()
        except Exception:
            pass
    _storage = None
    _limiter = None
