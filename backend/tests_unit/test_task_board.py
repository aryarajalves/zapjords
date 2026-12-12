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
from core.deps import get_current_user, get_db, get_validated_client_id  # noqa: E402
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


def _setup_app(db, client_id_ref, user_id=10, role="admin"):
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_validated_client_id] = lambda: client_id_ref["id"]
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=user_id,
        role=role,
        email="equipe@teste.com",
        full_name="Aryaraj Equipe",
    )
    return TestClient(app)


def test_auto_migrate_cria_tabelas_task_board():
    engine = create_engine("sqlite:///:memory:")
    auto_migrate(engine)
    tables = inspect(engine).get_table_names()
    assert "task_board_columns" in tables
    assert "task_board_cards" in tables
    assert "task_board_comments" in tables


def test_quadro_cria_4_colunas_padrao_e_crud_colunas():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    db.add(models.Client(id=1, name="Cliente Principal"))
    db.commit()

    client_ref = {"id": 1}
    api = _setup_app(db, client_ref)
    try:
        res = api.get("/api/task-board")
        assert res.status_code == 200
        cols = res.json()["columns"]
        assert [c["name"] for c in cols] == [
            "O que falta fazer",
            "Fazendo",
            "Analisando Bugs",
            "Feito",
        ]

        # Criar nova coluna personalizada
        res_new = api.post("/api/task-board/columns", json={"name": "Em Revisão", "color": "purple"})
        assert res_new.status_code == 200
        new_col = res_new.json()
        assert new_col["name"] == "Em Revisão"
        assert new_col["color"] == "purple"

        # Editar coluna
        res_upd = api.put(f"/api/task-board/columns/{new_col['id']}", json={"name": "Revisão QA", "color": "indigo"})
        assert res_upd.status_code == 200
        assert res_upd.json()["name"] == "Revisão QA"

        # Criar tarefa na coluna nova e excluir coluna migrando tarefa
        res_card = api.post(
            "/api/task-board/cards",
            json={"column_id": new_col["id"], "title": "Validar webhook", "estimated_minutes": 45},
        )
        assert res_card.status_code == 200
        card_id = res_card.json()["id"]

        res_del = api.delete(f"/api/task-board/columns/{new_col['id']}?target_column_id={cols[0]['id']}")
        assert res_del.status_code == 200
        assert res_del.json()["moved_cards"] == 1

        board_after = api.get("/api/task-board").json()
        first_col_cards = board_after["columns"][0]["cards"]
        assert any(c["id"] == card_id for c in first_col_cards)
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_crud_card_filtros_movimentacao_e_cronometro():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    db.add(models.Client(id=1, name="Cliente Principal"))
    user = models.User(
        id=20,
        email="dev@teste.com",
        hashed_password="x",
        full_name="Dev Responsável",
        role="admin",
        is_active=True,
    )
    db.add(user)
    db.commit()

    client_ref = {"id": 1}
    api = _setup_app(db, client_ref, user_id=20)
    try:
        cols = api.get("/api/task-board").json()["columns"]
        col_todo = cols[0]["id"]
        col_doing = cols[1]["id"]

        # Criar tarefa completa
        payload = {
            "column_id": col_todo,
            "title": "Corrigir bug no webhook Hotmart",
            "description": "Validar payload de order bump",
            "priority": "urgent",
            "estimated_minutes": 90,
            "due_date": "2026-12-10",
            "assignee_id": 20,
            "labels": [{"id": "l1", "name": "Bug", "color": "rose"}],
            "checklist": [{"id": "c1", "text": "Criar teste", "done": True}],
            "attachments": [{"id": "a1", "name": "Doc", "url": "https://exemplo.com/doc"}],
        }
        res_create = api.post("/api/task-board/cards", json=payload)
        assert res_create.status_code == 200
        card = res_create.json()
        assert card["assignee_name"] == "Dev Responsável"
        assert card["estimated_minutes"] == 90

        # Iniciar, pausar e zerar cronômetro
        res_start = api.post(f"/api/task-board/cards/{card['id']}/timer", json={"action": "start"})
        assert res_start.status_code == 200
        assert res_start.json()["timer_started_at"] is not None

        res_pause = api.post(f"/api/task-board/cards/{card['id']}/timer", json={"action": "pause"})
        assert res_pause.status_code == 200
        assert res_pause.json()["timer_started_at"] is None

        res_reset = api.post(f"/api/task-board/cards/{card['id']}/timer", json={"action": "reset"})
        assert res_reset.status_code == 200
        assert res_reset.json()["tracked_seconds"] == 0

        # Mover tarefa para outra coluna
        res_move = api.post(
            f"/api/task-board/cards/{card['id']}/move",
            json={"target_column_id": col_doing, "target_position": 0},
        )
        assert res_move.status_code == 200
        assert res_move.json()["column_id"] == col_doing

        # Filtros
        res_filtered = api.get("/api/task-board?search=Hotmart&priority=urgent&assignee_id=20")
        assert res_filtered.status_code == 200
        doing_cards = [c for c in res_filtered.json()["columns"] if c["id"] == col_doing][0]["cards"]
        assert len(doing_cards) == 1
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_comentarios_paginados_bloqueio_xss_attachment_e_isolamento_tenant():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    db.add(models.Client(id=1, name="Cliente 1"))
    db.add(models.Client(id=2, name="Cliente 2"))
    db.commit()

    client_ref = {"id": 1}
    api = _setup_app(db, client_ref)
    try:
        cols_c1 = api.get("/api/task-board").json()["columns"]
        col1_id = cols_c1[0]["id"]

        # Bloquear attachment javascript:
        res_xss = api.post(
            "/api/task-board/cards",
            json={
                "column_id": col1_id,
                "title": "Teste XSS",
                "attachments": [{"id": "1", "name": "Bad", "url": "javascript:alert(1)"}],
            },
        )
        assert res_xss.status_code == 422

        card_id = api.post(
            "/api/task-board/cards",
            json={
                "column_id": col1_id,
                "title": "Tarefa Cliente 1",
                "attachments": [{"id": "att-local", "name": "print.png", "url": "/static/uploads/print-teste.png"}],
            },
        ).json()["id"]

        # Comentários paginados
        c_res = api.post(f"/api/task-board/cards/{card_id}/comments", json={"content": "Primeiro comentário"})
        assert c_res.status_code == 200
        comment_id = c_res.json()["id"]

        list_res = api.get(f"/api/task-board/cards/{card_id}/comments?page=1&limit=20")
        assert list_res.status_code == 200
        body = list_res.json()
        assert body["total"] == 1
        assert body["items"][0]["content"] == "Primeiro comentário"

        # Isolamento multi-tenant: Cliente 2 não enxerga nem edita tarefa do Cliente 1
        client_ref["id"] = 2
        res_cross = api.put(f"/api/task-board/cards/{card_id}", json={"title": "Invasão"})
        assert res_cross.status_code == 404

        # Voltar para Cliente 1 e excluir comentário
        client_ref["id"] = 1
        del_c = api.delete(f"/api/task-board/cards/{card_id}/comments/{comment_id}")
        assert del_c.status_code == 200
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_media_proxy_retorna_cache_control_imutavel():
    import io
    from unittest.mock import patch

    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client_ref = {"id": 1}
    api = _setup_app(db, client_ref)
    try:
        with patch("storage.storage.get_file", return_value=io.BytesIO(b"img-bytes")):
            res = api.get("/api/media/proxy/exemplo-otimizado.jpg")
        assert res.status_code == 200
        assert res.headers.get("content-type", "").startswith("image/jpeg")
        cache_ctrl = res.headers.get("cache-control", "")
        assert "max-age=31536000" in cache_ctrl
        assert "immutable" in cache_ctrl
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_task_board_ferramentas_crud_vinculo_e_filtro():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client_ref = {"id": 1}
    api = _setup_app(db, client_ref)
    try:
        board_res = api.get("/api/task-board")
        assert board_res.status_code == 200
        col_id = board_res.json()["columns"][0]["id"]

        # Criar ferramentas
        t1 = api.post("/api/task-board/tools", json={"name": "Zapier", "color": "amber"})
        assert t1.status_code == 200
        t1_id = t1.json()["id"]

        t2 = api.post("/api/task-board/tools", json={"name": "ManyChat", "color": "blue"})
        assert t2.status_code == 200
        t2_id = t2.json()["id"]

        # Nome duplicado (case-insensitive) deve falhar
        dup = api.post("/api/task-board/tools", json={"name": "zapier", "color": "blue"})
        assert dup.status_code == 400

        # Criar cards vinculados e sem ferramenta
        c1 = api.post("/api/task-board/cards", json={"column_id": col_id, "title": "Bug Zapier", "tool_id": t1_id})
        assert c1.status_code == 200
        assert c1.json()["tool_name"] == "Zapier"
        assert c1.json()["tool_color"] == "amber"

        c2 = api.post("/api/task-board/cards", json={"column_id": col_id, "title": "Fluxo ManyChat", "tool_id": t2_id})
        assert c2.status_code == 200

        # Filtrar por tool_id
        filtered = api.get(f"/api/task-board?tool_id={t1_id}")
        assert filtered.status_code == 200
        filtered_cards = [c for col in filtered.json()["columns"] for c in col["cards"]]
        assert len(filtered_cards) == 1
        assert filtered_cards[0]["title"] == "Bug Zapier"
        assert len(filtered.json()["tools"]) == 2

        # Atualizar ferramenta propaga para os cards
        upd = api.put(f"/api/task-board/tools/{t1_id}", json={"name": "Zapier Pro", "color": "emerald"})
        assert upd.status_code == 200
        after_upd = api.get(f"/api/task-board?tool_id={t1_id}").json()
        upd_cards = [c for col in after_upd["columns"] for c in col["cards"]]
        assert upd_cards[0]["tool_name"] == "Zapier Pro"
        assert upd_cards[0]["tool_color"] == "emerald"

        # Isolamento multi-tenant
        client_ref["id"] = 2
        cross_upd = api.put(f"/api/task-board/tools/{t1_id}", json={"name": "Hack"})
        assert cross_upd.status_code == 404

        # Voltar para Cliente 1 e excluir ferramenta limpa os cards
        client_ref["id"] = 1
        del_res = api.delete(f"/api/task-board/tools/{t1_id}")
        assert del_res.status_code == 200
        all_after = api.get("/api/task-board").json()
        card_1 = next(c for col in all_after["columns"] for c in col["cards"] if c["id"] == c1.json()["id"])
        assert card_1["tool_id"] is None
        assert card_1["tool_name"] is None
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_reordenar_cards_na_mesma_coluna_e_persistir_ordem_checklist():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client_ref = {"id": 1}
    api = _setup_app(db, client_ref)
    try:
        cols = api.get("/api/task-board").json()["columns"]
        col_id = cols[0]["id"]

        c_a = api.post("/api/task-board/cards", json={"column_id": col_id, "title": "Tarefa A"}).json()
        c_b = api.post("/api/task-board/cards", json={"column_id": col_id, "title": "Tarefa B"}).json()
        c_c = api.post(
            "/api/task-board/cards",
            json={
                "column_id": col_id,
                "title": "Tarefa C",
                "checklist": [
                    {"id": "1", "text": "Passo 1", "done": False},
                    {"id": "2", "text": "Passo 2", "done": False},
                    {"id": "3", "text": "Passo 3", "done": True},
                ],
            },
        ).json()

        # Mover Tarefa C para o topo da mesma coluna (posição 0)
        res_top = api.post(
            f"/api/task-board/cards/{c_c['id']}/move",
            json={"target_column_id": col_id, "target_position": 0},
        )
        assert res_top.status_code == 200
        board_1 = api.get("/api/task-board").json()
        titles_1 = [c["title"] for c in board_1["columns"][0]["cards"]]
        assert titles_1 == ["Tarefa C", "Tarefa A", "Tarefa B"]

        # Mover Tarefa C para o final da mesma coluna (posição 2)
        res_bottom = api.post(
            f"/api/task-board/cards/{c_c['id']}/move",
            json={"target_column_id": col_id, "target_position": 2},
        )
        assert res_bottom.status_code == 200
        board_2 = api.get("/api/task-board").json()
        titles_2 = [c["title"] for c in board_2["columns"][0]["cards"]]
        assert titles_2 == ["Tarefa A", "Tarefa B", "Tarefa C"]

        # Reordenar checklist da Tarefa C e validar persistência da ordem
        res_upd = api.put(
            f"/api/task-board/cards/{c_c['id']}",
            json={
                "checklist": [
                    {"id": "3", "text": "Passo 3", "done": True},
                    {"id": "1", "text": "Passo 1", "done": False},
                    {"id": "2", "text": "Passo 2", "done": False},
                ]
            },
        )
        assert res_upd.status_code == 200
        board_3 = api.get("/api/task-board").json()
        card_c = next(c for c in board_3["columns"][0]["cards"] if c["id"] == c_c["id"])
        assert [i["text"] for i in card_c["checklist"]] == ["Passo 3", "Passo 1", "Passo 2"]
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_mover_ou_atualizar_card_para_feito_pausa_cronometro_automaticamente():
    _, SessionLocal = _make_memory_db()
    db = SessionLocal()
    client_ref = {"id": 1}
    api = _setup_app(db, client_ref)
    try:
        cols = api.get("/api/task-board").json()["columns"]
        col_todo = cols[0]["id"]
        col_doing = cols[1]["id"]
        col_done = next(c["id"] for c in cols if c["name"] == "Feito")

        # 1. Mover via /move para "Fazendo" NÃO deve pausar o cronômetro
        c1 = api.post("/api/task-board/cards", json={"column_id": col_todo, "title": "Tarefa 1"}).json()
        api.post(f"/api/task-board/cards/{c1['id']}/timer", json={"action": "start"})

        res_doing = api.post(
            f"/api/task-board/cards/{c1['id']}/move",
            json={"target_column_id": col_doing, "target_position": 0},
        )
        assert res_doing.status_code == 200
        assert res_doing.json()["timer_started_at"] is not None
        assert res_doing.json()["timer_auto_paused"] is False

        # 2. Mover via /move para "Feito" DEVE pausar o cronômetro automaticamente
        res_done = api.post(
            f"/api/task-board/cards/{c1['id']}/move",
            json={"target_column_id": col_done, "target_position": 0},
        )
        assert res_done.status_code == 200
        assert res_done.json()["column_id"] == col_done
        assert res_done.json()["timer_started_at"] is None
        assert res_done.json()["timer_auto_paused"] is True

        # 3. Alterar coluna para "Feito" via PUT /cards/{id} também DEVE pausar
        c2 = api.post("/api/task-board/cards", json={"column_id": col_doing, "title": "Tarefa 2"}).json()
        api.post(f"/api/task-board/cards/{c2['id']}/timer", json={"action": "start"})

        res_put_done = api.put(
            f"/api/task-board/cards/{c2['id']}",
            json={"column_id": col_done},
        )
        assert res_put_done.status_code == 200
        assert res_put_done.json()["column_id"] == col_done
        assert res_put_done.json()["timer_started_at"] is None
        assert res_put_done.json()["timer_auto_paused"] is True
    finally:
        app.dependency_overrides.clear()
        db.close()
