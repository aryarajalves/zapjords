"""
Configurações do servidor MCP do ZapVoice (lidas do ambiente a cada uso,
para permitir ajuste sem reiniciar os testes e sem valores fixos no código).
"""
import os


def mcp_habilitado() -> bool:
    """Liga/desliga o endpoint /mcp (padrão: ligado)."""
    return os.getenv("MCP_ENABLED", "true").strip().lower() == "true"


def limite_leitura() -> str:
    """Limite por chave para ferramentas de leitura (formato do slowapi/limits)."""
    return os.getenv("MCP_RATE_LIMIT_READ", "120/minute").strip() or "120/minute"


def limite_escrita() -> str:
    """Limite por chave para ferramentas de criação."""
    return os.getenv("MCP_RATE_LIMIT_WRITE", "20/minute").strip() or "20/minute"


def rate_limit_habilitado() -> bool:
    """Permite desligar o rate limit do MCP (não recomendado em produção)."""
    return os.getenv("MCP_RATE_LIMIT_ENABLED", "true").strip().lower() == "true"


def storage_rate_limit() -> str:
    """
    Armazenamento do contador do rate limit.
    Padrão em memória (por réplica). Para várias réplicas, use redis://host:6379
    (requer o pacote 'redis' instalado).
    """
    return os.getenv("MCP_RATE_LIMIT_STORAGE_URI", "memory://").strip() or "memory://"


def max_linhas_exportacao() -> int:
    """Quantidade máxima de linhas devolvidas pela ferramenta exportar_contatos."""
    try:
        return max(1, int(os.getenv("MCP_EXPORT_MAX_ROWS", "5000")))
    except ValueError:
        return 5000


def url_publica_base() -> str:
    """URL pública da API, usada para montar links (ex: URL do webhook criado)."""
    base = os.getenv("WEBHOOK_BASE_URL") or os.getenv("VITE_API_URL") or "http://localhost:8000"
    base = base.strip().strip('"').strip("'").rstrip("/")
    # VITE_API_URL costuma terminar em /api: os links montados já incluem /api
    return base[:-4] if base.endswith("/api") else base


def limite_disparos() -> str:
    """Limite extra por chave para preparar/confirmar disparos em massa (padrão: 10/hour)."""
    return os.getenv("MCP_RATE_LIMIT_DISPATCH", "10/hour").strip() or "10/hour"


def validade_rascunho_horas() -> int:
    """Validade dos rascunhos de disparo criados via MCP (MCP_DISPATCH_DRAFT_TTL_HOURS, padrão 24, máx. 168)."""
    try:
        valor = int(os.getenv("MCP_DISPATCH_DRAFT_TTL_HOURS", "24"))
    except ValueError:
        valor = 24
    return max(1, min(valor, 168))


def max_contatos_disparo() -> int:
    """Teto absoluto de contatos por disparo criado via MCP (MCP_DISPATCH_MAX_CONTACTS, padrão 10000)."""
    try:
        return max(1, int(os.getenv("MCP_DISPATCH_MAX_CONTACTS", "10000")))
    except ValueError:
        return 10000
