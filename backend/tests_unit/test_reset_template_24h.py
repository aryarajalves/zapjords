from datetime import datetime, timedelta, timezone
import os
import sys
from types import SimpleNamespace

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
from services.template_history_service import (  # noqa: E402
    is_template_sent_in_last_24h,
    record_template_dispatch,
)


def _make_memory_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    models.Base.metadata.create_all(bind=engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _setup_api(db, client_id_ref):
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_validated_client_id] = lambda: client_id_ref["id"]
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=1,
        role="admin",
        email="admin@teste.com",
        full_name="Admin",
        is_active=True,
    )
    return TestClient(app)


def test_reset_janela_24h_libera_reenvio_de_disparo_em_massa_preservando_historico():
    SessionLocal = _make_memory_db()
    db = SessionLocal()
    client_ref = {"id": 1}
    api = _setup_api(db, client_ref)
    try:
        db.add(models.Client(id=1, name="Cliente 1"))
        db.add(models.Client(id=2, name="Cliente 2"))
        past_ts = datetime.now(timezone.utc) - timedelta(minutes=10)

        trig_c1 = models.ScheduledTrigger(
            id=10,
            client_id=1,
            template_name="teste_openbot",
            status="completed",
            is_bulk=True,
        )
        trig_c2 = models.ScheduledTrigger(
            id=20,
            client_id=2,
            template_name="teste_openbot",
            status="completed",
            is_bulk=True,
        )
        db.add_all([trig_c1, trig_c2])
        db.commit()

        # Simula envio em massa anterior (com trigger_id preenchido!) nos 2 clientes
        ms_c1 = models.MessageStatus(
            trigger_id=10,
            message_id="wamid_c1_old",
            phone_number="5511999991111",
            template_name="teste_openbot",
            status="sent",
            timestamp=past_ts,
        )
        ms_c2 = models.MessageStatus(
            trigger_id=20,
            message_id="wamid_c2_old",
            phone_number="5511999991111",
            template_name="teste_openbot",
            status="sent",
            timestamp=past_ts,
        )
        db.add_all([ms_c1, ms_c2])
        db.commit()

        # Antes do reset: ambos bloqueados
        assert is_template_sent_in_last_24h(db, 1, "5511999991111", "teste_openbot") is True
        assert is_template_sent_in_last_24h(db, 2, "5511999991111", "teste_openbot") is True

        # Clicar em "Resetar Janela de 24h" no Cliente 1
        res = api.delete("/api/whatsapp/templates/teste_openbot/24h-history")
        assert res.status_code == 200
        assert res.json()["details"]["reset_at"] is not None

        # Depois do reset:
        # 1. Cliente 1 está LIBERADO para reenviar imediatamente
        assert is_template_sent_in_last_24h(db, 1, "5511999991111", "teste_openbot") is False
        # 2. Isolamento multi-tenant: Cliente 2 continua bloqueado
        assert is_template_sent_in_last_24h(db, 2, "5511999991111", "teste_openbot") is True
        # 3. Histórico de Disparos (MessageStatus com trigger_id) continua 100% preservado
        assert db.query(models.MessageStatus).filter_by(message_id="wamid_c1_old").first() is not None

        # 4. Novo envio feito DEPOIS do reset volta a ativar a trava de 24h normalmente
        record_template_dispatch(db, 1, "5511999991111", "teste_openbot", trigger_id=10)
        assert is_template_sent_in_last_24h(db, 1, "5511999991111", "teste_openbot") is True
    finally:
        app.dependency_overrides.clear()
        db.close()
