from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from routers.email_marketing.config_templates import duplicate_email_template


def test_duplicate_email_template_copia_campos_e_configs_convite():
    added = []
    fake_db = MagicMock()
    fake_db.add.side_effect = added.append

    original = SimpleNamespace(
        id=7,
        client_id=1,
        name="Compra Aprovada - Bússola",
        subject="Boas-vindas, {{primeiro_nome}}!",
        body_html="<h1>Olá {{nome}}</h1>",
        auto_create_invite=True,
        bussola_auto_create_invite=True,
        invite_role="aluno",
        invite_duration_hours=48,
        invite_course_access=[{"course_id": 12}],
        bussola_custom_api_key="key-123",
        bussola_invite_role="client",
        bussola_validity_type="48h",
        bussola_access_days=30,
        bussola_request_limit_mode="strict",
        bussola_max_total_requests=10,
        bussola_daily_request_limit=2,
        bussola_allow_multiple_profiles=True,
        bussola_max_extra_profiles=3,
        is_active=True,
    )
    fake_db.query.return_value.filter_by.return_value.first.return_value = original

    res = duplicate_email_template(
        template_id=7,
        client_id=1,
        db=fake_db,
        current_user=SimpleNamespace(id=1),
    )

    assert len(added) == 1
    assert res.name == "Compra Aprovada - Bússola (Cópia)"
    assert res.subject == original.subject
    assert res.body_html == original.body_html
    assert res.client_id == 1
    assert res.invite_duration_hours == 48
    assert res.invite_course_access == [{"course_id": 12}]
    assert res.invite_course_access is not original.invite_course_access
    assert res.bussola_access_days == 30
    assert res.bussola_allow_multiple_profiles is True
    assert res.is_active is True


def test_duplicate_email_template_bloqueia_idor_ou_inexistente():
    fake_db = MagicMock()
    fake_db.query.return_value.filter_by.return_value.first.return_value = None

    with pytest.raises(HTTPException) as exc:
        duplicate_email_template(
            template_id=999,
            client_id=2,
            db=fake_db,
            current_user=SimpleNamespace(id=2),
        )
    assert exc.value.status_code == 404
