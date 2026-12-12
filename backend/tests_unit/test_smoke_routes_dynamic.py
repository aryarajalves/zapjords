import os
import sys
from types import SimpleNamespace

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import models  # noqa: E402
from core.deps import get_current_user, get_db, get_validated_client_id  # noqa: E402
from main import app  # noqa: E402


IGNORED_PREFIXES = (
    "/docs",
    "/redoc",
    "/openapi",
    "/api/test-",
    "/api/webhooks/",
    "/api/meta",
    "/api/media/proxy",
    "/api/logs/stream",
    "/api/email-marketing/track",
    "/api/email/track",
    "/api/whatsapp/",
    "/api/instagram/",
    "/api/backup/download",
    "/api/backup/s3",
    "/api/bussola",
    "/api/mcp/",
)

# Rotas que dependem de query params obrigatórios ou serviços externos ao vivo
IGNORED_EXACT_PATHS = {
    "/api/whatsapp/templates",
    "/api/whatsapp/profile",
    "/api/chat/export",
    "/api/leads/export",
    "/api/logs/content",
    "/api/logs/download",
    "/api/infra/metrics",
    "/api/waba-payment/status",
    "/api/email/templates/preview",
}

ADMIN_ONLY_PATHS = [
    "/api/system-audit/history",
    "/api/infra/settings",
]


def _make_seeded_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    models.Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    client = models.Client(id=1, name="Cliente Smoke")
    admin = models.User(
        id=1,
        email="super@smoke.test",
        hashed_password="x",
        full_name="Super Admin Smoke",
        role="super_admin",
        is_active=True,
    )
    regular = models.User(
        id=2,
        email="user@smoke.test",
        hashed_password="x",
        full_name="Usuario Comum",
        role="user",
        is_active=True,
    )
    db.add_all([client, admin, regular])
    db.commit()

    col = models.TaskBoardColumn(client_id=1, name="O que falta fazer", color="blue", order=0)
    db.add(col)
    db.commit()
    db.add(models.TaskBoardCard(client_id=1, column_id=col.id, title="Card Smoke"))
    db.add(models.WebhookLead(client_id=1, phone="5511999999999", name="Lead Smoke"))
    db.commit()
    return db


def test_smoke_sem_rotas_duplicadas():
    """Garante que nenhum par (METHOD, path) está registrado em duplicidade no FastAPI."""
    seen = {}
    duplicates = []
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        for method in sorted(route.methods or []):
            if method in ("HEAD", "OPTIONS"):
                continue
            key = (method, route.path)
            if key in seen:
                duplicates.append(f"{method} {route.path} ({seen[key]} vs {route.endpoint.__name__})")
            else:
                seen[key] = route.endpoint.__name__
    assert duplicates == [], f"Rotas duplicadas detectadas: {duplicates}"


def test_smoke_rotas_get_autenticadas_sem_erro_500():
    """Auto-descobre todas as rotas GET sem {param} via OpenAPI e garante 0 erros HTTP 500."""
    db = _make_seeded_db()

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_validated_client_id] = lambda: 1
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=1,
        role="super_admin",
        email="super@smoke.test",
        full_name="Super Admin Smoke",
        is_active=True,
        client_id=1,
    )

    client = TestClient(app, raise_server_exceptions=False)
    try:
        schema = app.openapi()
        paths = schema.get("paths", {})
        server_errors = []
        checked = 0

        for path, methods in paths.items():
            if "get" not in methods:
                continue
            if "{" in path:
                continue
            if path in IGNORED_EXACT_PATHS or any(path.startswith(pref) for pref in IGNORED_PREFIXES):
                continue

            res = client.get(path)
            checked += 1
            if res.status_code >= 500:
                server_errors.append(f"GET {path} -> HTTP {res.status_code}: {res.text[:160]}")

        assert checked >= 10, f"Esperava auditar ao menos 10 rotas GET, auditadas: {checked}"
        assert server_errors == [], f"Rotas GET com erro 500:\n" + "\n".join(server_errors)
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_smoke_rotas_admin_bloqueadas_para_usuario_comum():
    """Garante que rotas administrativas nunca retornam HTTP 200 para usuário comum."""
    db = _make_seeded_db()

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_validated_client_id] = lambda: 1
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=2,
        role="user",
        email="user@smoke.test",
        full_name="Usuario Comum",
        is_active=True,
        client_id=1,
    )

    client = TestClient(app, raise_server_exceptions=False)
    try:
        for path in ADMIN_ONLY_PATHS:
            res = client.get(path)
            assert res.status_code != 200, f"Rota administrativa {path} retornou 200 para role=user!"
    finally:
        app.dependency_overrides.clear()
        db.close()
