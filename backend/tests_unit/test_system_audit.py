import os
import sys
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import models  # noqa: E402
from core.deps import get_current_user, get_db  # noqa: E402
from database import auto_migrate  # noqa: E402
from main import app  # noqa: E402


def _make_memory_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    models.Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _setup_client(db, role="super_admin", user_id=1):
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=user_id,
        role=role,
        email="super@teste.com",
        full_name="Super Admin",
        is_active=True,
    )
    return TestClient(app)


def test_auto_migrate_cria_tabela_system_health_audits():
    engine = create_engine("sqlite:///:memory:")
    auto_migrate(engine)
    tables = inspect(engine).get_table_names()
    assert "system_health_audits" in tables


def test_system_audit_run_attach_history_e_delete():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    db.add(models.Client(id=1, name="Cliente Principal"))
    db.commit()

    api = _setup_client(db, role="super_admin")
    try:
        # 1. Executar auditoria de backend
        res_run = api.post("/api/system-audit/run")
        assert res_run.status_code == 200
        created = res_run.json()
        assert created["id"] >= 1
        assert created["total_sql_queries"] >= 1
        assert isinstance(created["perf_metrics"]["integrations"], list)
        assert isinstance(created["perf_metrics"]["sql_modules"], list)

        audit_id = created["id"]

        # 2. Anexar relatório de varredura UI (com 1 erro simulado)
        ui_payload = {
            "duration_ms": 1450,
            "total_screens": 2,
            "total_buttons_tested": 6,
            "screens": [
                {
                    "id": "task_board",
                    "label": "Quadro de Tarefas",
                    "status": "ok",
                    "buttons_tested": 4,
                    "duration_ms": 620,
                    "errors": [],
                },
                {
                    "id": "financial",
                    "label": "Financeiro",
                    "status": "error",
                    "buttons_tested": 2,
                    "duration_ms": 830,
                    "errors": [
                        {
                            "type": "api",
                            "message": "Erro HTTP 500 em /api/financial/summary",
                            "url": "/api/financial/summary",
                            "status_code": 500,
                        }
                    ],
                },
            ],
        }
        res_attach = api.patch(f"/api/system-audit/history/{audit_id}/ui-audit", json=ui_payload)
        assert res_attach.status_code == 200
        updated = res_attach.json()
        assert updated["status"] == "critical"
        assert updated["error_count"] >= 1
        assert updated["perf_metrics"]["ui_audit"]["total_screens"] == 2
        assert any(i["category"] == "Interface (UI)" for i in updated["issues"])

        # 3. Listar histórico paginado
        res_hist = api.get("/api/system-audit/history?page=1&limit=10")
        assert res_hist.status_code == 200
        hist = res_hist.json()
        assert hist["total"] == 1
        assert hist["items"][0]["id"] == audit_id

        # 4. Excluir registro
        res_del = api.delete(f"/api/system-audit/history/{audit_id}")
        assert res_del.status_code == 200
        assert res_del.json()["status"] == "deleted"

        res_after = api.get("/api/system-audit/history?page=1&limit=10").json()
        assert res_after["total"] == 0
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_system_audit_restrito_a_super_admin():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    api = _setup_client(db, role="user", user_id=99)
    try:
        assert api.post("/api/system-audit/run").status_code == 403
        assert api.get("/api/system-audit/history").status_code == 403
        assert api.delete("/api/system-audit/history/1").status_code == 403
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_headers_seguranca_permitem_sameorigin_para_iframe_auditoria():
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.headers.get("x-frame-options") == "SAMEORIGIN"
    csp = res.headers.get("content-security-policy", "")
    assert "frame-ancestors 'self'" in csp
    assert "frame-ancestors 'none'" not in csp
