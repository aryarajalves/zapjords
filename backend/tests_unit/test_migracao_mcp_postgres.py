"""
Teste de integração das migrações do servidor MCP contra um PostgreSQL real.

Cobre a criação automática de tabelas/colunas (auto_migrate do startup e Alembic):
  a) banco limpo: auto_migrate cria todo o schema do MCP e o Alembic roda por cima;
  b) banco existente no estado anterior ao MCP (Alembic em 0009): as colunas/tabelas
     novas entram sem perder dados e a chave REST antiga continua funcionando;
  c) idempotência: rodar auto_migrate e o Alembic duas vezes não falha;
  d) Alembic e auto_migrate chegam ao mesmo schema nas tabelas do MCP.

Só roda com MCP_MIGRATION_PG_URL apontando para um Postgres descartável, com permissão
de criar bancos. Exemplo:
  docker run -d --rm --name zv_migtest -e POSTGRES_USER=migtest -e POSTGRES_PASSWORD=migtest \
    -p 127.0.0.1:55439:5432 postgres:16-alpine
  MCP_MIGRATION_PG_URL=postgresql://migtest:migtest@127.0.0.1:55439/migtest pytest tests_unit/test_migracao_mcp_postgres.py
"""
import os
import secrets
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker

PG_URL = os.getenv("MCP_MIGRATION_PG_URL")
pytestmark = pytest.mark.skipif(not PG_URL, reason="Defina MCP_MIGRATION_PG_URL (Postgres descartável) para rodar")

BACKEND = Path(__file__).resolve().parent.parent
ANTES_DO_MCP = "0009_tune_autovacuum"

COLUNAS_API_KEYS = {
    "scopes", "expires_at", "last_used_at", "revoked_at",
    "dispatch_auto_confirm", "dispatch_max_contacts", "dispatch_daily_max_contacts",
}
TABELAS_MCP = ("api_keys", "api_key_usage_logs", "mcp_dispatch_drafts")


# ── Infra ────────────────────────────────────────────────────────────────────

@pytest.fixture
def novo_banco():
    """Cria bancos descartáveis no Postgres de teste e remove ao final."""
    base = sa.engine.make_url(PG_URL)
    admin = sa.create_engine(base, isolation_level="AUTOCOMMIT")
    criados, engines = [], []

    def criar():
        nome = f"zv_mig_{uuid.uuid4().hex[:10]}"
        with admin.connect() as conn:
            conn.execute(sa.text(f'CREATE DATABASE "{nome}"'))
        criados.append(nome)
        url = base.set(database=nome)
        engine = sa.create_engine(url)
        engines.append(engine)
        return url.render_as_string(hide_password=False), engine

    yield criar

    for engine in engines:
        engine.dispose()
    with admin.connect() as conn:
        for nome in criados:
            conn.execute(sa.text(f'DROP DATABASE IF EXISTS "{nome}" WITH (FORCE)'))
    admin.dispose()


def _alembic(url, monkeypatch, *comando):
    """Roda um comando do Alembic contra a URL (o env.py lê DATABASE_URL)."""
    from alembic import command
    from alembic.config import Config

    monkeypatch.setenv("DATABASE_URL", url)
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic_migrations"))
    getattr(command, comando[0])(cfg, *comando[1:])


def _auto_migrate(engine):
    from database import auto_migrate
    auto_migrate(engine)


def _schema_mcp(engine) -> dict:
    """Retrato das tabelas do MCP: colunas (tipo), índices e FKs."""
    insp = sa.inspect(engine)
    retrato = {}
    for tabela in TABELAS_MCP:
        if tabela not in insp.get_table_names():
            retrato[tabela] = None
            continue
        retrato[tabela] = {
            "colunas": {c["name"]: str(c["type"]).upper() for c in insp.get_columns(tabela)},
            "nulos": {c["name"]: c["nullable"] for c in insp.get_columns(tabela)},
            "indices": sorted(tuple(i["column_names"]) for i in insp.get_indexes(tabela)),
            "fks": sorted((tuple(f["constrained_columns"]), f["referred_table"]) for f in insp.get_foreign_keys(tabela)),
        }
    return retrato


def _versao_alembic(engine):
    with engine.connect() as conn:
        return conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalar()


def _confere_schema_mcp(engine):
    schema = _schema_mcp(engine)
    assert schema["api_key_usage_logs"] is not None and schema["mcp_dispatch_drafts"] is not None
    assert COLUNAS_API_KEYS <= set(schema["api_keys"]["colunas"])
    assert "detail" in schema["api_key_usage_logs"]["colunas"]
    for coluna in ("status", "contacts", "confirmation_hash", "expires_at", "trigger_id", "decided_via"):
        assert coluna in schema["mcp_dispatch_drafts"]["colunas"]
    return schema


def _estado_antes_do_mcp(url, engine, monkeypatch):
    """Banco 'de produção' anterior ao MCP: schema completo e Alembic voltado para 0009."""
    import models
    models.Base.metadata.create_all(bind=engine)
    _alembic(url, monkeypatch, "stamp", "head")
    _alembic(url, monkeypatch, "downgrade", ANTES_DO_MCP)
    insp = sa.inspect(engine)
    assert "api_key_usage_logs" not in insp.get_table_names()
    assert "mcp_dispatch_drafts" not in insp.get_table_names()
    assert not (COLUNAS_API_KEYS & {c["name"] for c in insp.get_columns("api_keys")})


def _inserir_chave_legada(engine):
    """Insere empresa e usuário (tabelas sem mudança) e uma chave REST antiga com SQL puro (colunas do master)."""
    import models
    from core.api_key_auth import hash_api_key
    token = f"zv_live_{secrets.token_hex(32)}"
    db = sessionmaker(bind=engine)()
    try:
        empresa = models.Client(name="Legado", is_active=True)
        db.add(empresa)
        db.commit()
        user = models.User(email=f"leg_{uuid.uuid4().hex[:6]}@zv.com", hashed_password="x", role="admin",
                           is_active=True, client_id=empresa.id)
        db.add(user)
        db.commit()
        client_id, user_id = empresa.id, user.id
    finally:
        db.close()
    with engine.begin() as conn:
        key_id = conn.execute(sa.text(
            "INSERT INTO api_keys (client_id, user_id, name, token_prefix, token_hash, is_active) "
            "VALUES (:c, :u, 'Integração antiga', :p, :h, true) RETURNING id"),
            {"c": client_id, "u": user_id, "p": token[:13], "h": hash_api_key(token)}).scalar()
    return token, key_id


def _confere_chave_legada(engine, token, key_id):
    """A chave antiga segue como chave REST (sem escopos) e não acessa o MCP."""
    from core.api_key_auth import validar_api_key, ApiKeyInvalida
    db = sessionmaker(bind=engine)()
    try:
        chave = validar_api_key(db, token, contexto="rest", atualizar_uso=False)
        assert chave.id == key_id and not chave.scopes
        assert chave.dispatch_auto_confirm in (False, None)
        with pytest.raises(ApiKeyInvalida):
            validar_api_key(db, token, contexto="mcp", atualizar_uso=False)
    finally:
        db.close()


# ── Cenários ─────────────────────────────────────────────────────────────────

def test_banco_limpo_auto_migrate_e_alembic(novo_banco, monkeypatch):
    url, engine = novo_banco()
    _auto_migrate(engine)
    _confere_schema_mcp(engine)

    # Alembic por cima do schema criado pelo startup: as migrações do MCP são idempotentes
    _alembic(url, monkeypatch, "stamp", ANTES_DO_MCP)
    _alembic(url, monkeypatch, "upgrade", "head")
    assert _versao_alembic(engine) == "0012_api_key_usage_detail"
    _confere_schema_mcp(engine)


def test_banco_existente_alembic_preserva_dados_e_e_idempotente(novo_banco, monkeypatch):
    url, engine = novo_banco()
    _estado_antes_do_mcp(url, engine, monkeypatch)
    token, key_id = _inserir_chave_legada(engine)

    _alembic(url, monkeypatch, "upgrade", "head")
    schema = _confere_schema_mcp(engine)
    assert schema["api_keys"]["nulos"]["dispatch_auto_confirm"] is False
    _confere_chave_legada(engine, token, key_id)

    # Idempotência: auto_migrate (startup) por cima e Alembic de novo
    _auto_migrate(engine)
    _alembic(url, monkeypatch, "upgrade", "head")
    _confere_chave_legada(engine, token, key_id)


def test_banco_existente_auto_migrate_preserva_dados_e_e_idempotente(novo_banco, monkeypatch):
    url, engine = novo_banco()
    _estado_antes_do_mcp(url, engine, monkeypatch)
    token, key_id = _inserir_chave_legada(engine)

    _auto_migrate(engine)
    _confere_schema_mcp(engine)
    _confere_chave_legada(engine, token, key_id)

    _auto_migrate(engine)
    _confere_chave_legada(engine, token, key_id)

    # Depois do startup, o Alembic (ainda em 0009) também sobe sem erro
    _alembic(url, monkeypatch, "upgrade", "head")
    _confere_chave_legada(engine, token, key_id)


def test_alembic_e_auto_migrate_chegam_ao_mesmo_schema(novo_banco, monkeypatch):
    url_a, engine_a = novo_banco()
    _estado_antes_do_mcp(url_a, engine_a, monkeypatch)
    _alembic(url_a, monkeypatch, "upgrade", "head")

    url_b, engine_b = novo_banco()
    _estado_antes_do_mcp(url_b, engine_b, monkeypatch)
    _auto_migrate(engine_b)

    url_c, engine_c = novo_banco()
    _auto_migrate(engine_c)  # banco limpo pelo startup

    via_alembic, via_startup, limpo = _schema_mcp(engine_a), _schema_mcp(engine_b), _schema_mcp(engine_c)
    for tabela in TABELAS_MCP:
        assert via_alembic[tabela]["colunas"] == via_startup[tabela]["colunas"] == limpo[tabela]["colunas"], tabela
        assert via_alembic[tabela]["indices"] == via_startup[tabela]["indices"] == limpo[tabela]["indices"], tabela
        assert via_alembic[tabela]["fks"] == via_startup[tabela]["fks"] == limpo[tabela]["fks"], tabela
    # O ALTER do auto_migrate não aplica NOT NULL em coluna nova de tabela existente;
    # o default false cobre as linhas antigas e as novas.
    assert via_alembic["api_keys"]["nulos"]["dispatch_auto_confirm"] is False
    with engine_b.connect() as conn:
        padrao = conn.execute(sa.text(
            "SELECT column_default FROM information_schema.columns "
            "WHERE table_name='api_keys' AND column_name='dispatch_auto_confirm'")).scalar()
    assert "false" in str(padrao).lower()
