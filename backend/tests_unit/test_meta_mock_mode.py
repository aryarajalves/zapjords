from sqlalchemy.orm import Session

import models
from core.clients.whatsapp.meta_url import OFFICIAL_META_GRAPH_URL, get_meta_graph_base_url
from core.security import create_access_token


def test_get_meta_graph_base_url_respects_env_and_toggle(monkeypatch):
    monkeypatch.delenv("META_MOCK_URL", raising=False)
    monkeypatch.setattr("core.clients.whatsapp.meta_url.get_setting", lambda *a, **kw: "true")
    assert get_meta_graph_base_url() == OFFICIAL_META_GRAPH_URL

    monkeypatch.setenv("META_MOCK_URL", "http://meta_mock:8090/")
    monkeypatch.setattr("core.clients.whatsapp.meta_url.get_setting", lambda *a, **kw: "false")
    assert get_meta_graph_base_url() == OFFICIAL_META_GRAPH_URL

    monkeypatch.setattr("core.clients.whatsapp.meta_url.get_setting", lambda *a, **kw: "true")
    assert get_meta_graph_base_url() == "http://meta_mock:8090"


def test_mock_mode_endpoints_toggle_and_permissions(client, db_session: Session, monkeypatch):
    c = models.Client(name="Cliente Mock Test")
    admin = models.User(email="mock_admin@test.com", hashed_password="h", role="admin", is_active=True)
    regular = models.User(email="mock_user@test.com", hashed_password="h", role="user", is_active=True)
    db_session.add_all([c, admin, regular])
    db_session.commit()
    db_session.refresh(c)

    admin_token = create_access_token({"sub": admin.email, "role": admin.role})
    user_token = create_access_token({"sub": regular.email, "role": regular.role})

    monkeypatch.delenv("META_MOCK_URL", raising=False)
    res_unavail = client.get("/api/whatsapp/mock-mode", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_unavail.status_code == 200
    assert res_unavail.json() == {"available": False, "enabled": False, "mock_url": ""}

    monkeypatch.setenv("META_MOCK_URL", "http://meta_mock:8090")

    res_forbidden = client.post(
        "/api/whatsapp/mock-mode",
        json={"enabled": True},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert res_forbidden.status_code == 403

    res_enable = client.post(
        "/api/whatsapp/mock-mode",
        json={"enabled": True},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_enable.status_code == 200
    assert res_enable.json()["enabled"] is True

    cfg = db_session.query(models.AppConfig).filter(
        models.AppConfig.key == "USE_META_MOCK",
        models.AppConfig.client_id == c.id,
    ).first()
    assert cfg is not None
    assert cfg.value == "true"

    res_disable = client.post(
        "/api/whatsapp/mock-mode",
        json={"enabled": False},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_disable.status_code == 200
    assert res_disable.json()["enabled"] is False


def test_config_loader_includes_use_meta_mock_key(db_session: Session, monkeypatch):
    import config_loader

    c = models.Client(name="Cliente Config Mock")
    db_session.add(c)
    db_session.commit()
    db_session.refresh(c)

    db_session.add(models.AppConfig(client_id=c.id, key="USE_META_MOCK", value="true"))
    db_session.commit()

    monkeypatch.setattr(config_loader, "SessionLocal", lambda: db_session)
    monkeypatch.setattr(db_session, "close", lambda: None)
    monkeypatch.setenv("META_MOCK_URL", "http://meta_mock:8090")

    assert config_loader.get_setting("USE_META_MOCK", "false") == "true"
    assert get_meta_graph_base_url() == "http://meta_mock:8090"


def test_list_triggers_marks_is_mock_from_message_status(client, db_session: Session):
    c = models.Client(name="Cliente List Mock")
    admin = models.User(email="list_mock@test.com", hashed_password="h", role="super_admin", is_active=True)
    db_session.add_all([c, admin])
    db_session.commit()
    db_session.refresh(c)

    t_mock = models.ScheduledTrigger(
        client_id=c.id,
        is_bulk=True,
        template_name="recepcao_manychat",
        status="completed",
        total_contacts=1,
        total_sent=1,
        total_delivered=1,
    )
    t_real = models.ScheduledTrigger(
        client_id=c.id,
        is_bulk=True,
        template_name="astrowake_dia15",
        status="completed",
        total_contacts=1,
        total_sent=1,
        total_delivered=1,
    )
    db_session.add_all([t_mock, t_real])
    db_session.commit()
    db_session.refresh(t_mock)
    db_session.refresh(t_real)

    db_session.add_all([
        models.MessageStatus(
            trigger_id=t_mock.id,
            message_id="MOCK_1234567890abcdef",
            phone_number="5585999999999",
            status="delivered",
        ),
        models.MessageStatus(
            trigger_id=t_real.id,
            message_id="HBgMNTU4NTk4MjU5NDk3FQ==",
            phone_number="5585999999999",
            status="delivered",
        ),
    ])
    db_session.commit()

    token = create_access_token({"sub": admin.email, "role": admin.role})
    res = client.get(
        "/api/triggers?trigger_type=bulk",
        headers={"Authorization": f"Bearer {token}", "X-Client-Id": str(c.id)},
    )
    assert res.status_code == 200
    items = {item["id"]: item for item in res.json()["items"]}
    assert items[t_mock.id]["is_mock"] is True
    assert items[t_real.id]["is_mock"] is False
