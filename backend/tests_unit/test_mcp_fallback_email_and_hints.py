# Grupo 1: Bibliotecas padrão do Python
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

# Grupo 2: Bibliotecas externas
import pytest
from sqlalchemy import create_engine, inspect, text

# Grupo 3: Módulos locais
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from schemas_domain.webhooks import WebhookEventMappingBase
from scripts.database.add_webhook_mapping_mcp_fallback_email_columns import (
    migrate as run_mcp_email_fb_migration,
)
from services.mcp_client_service import (
    DEFAULT_EXISTING_ACCOUNT_PASSWORD_HINT,
    execute_mapping_mcp_actions,
    resolve_mcp_fallback_email,
)
from services.webhook_automation.email_actions import process_webhook_email_actions


@pytest.mark.asyncio
async def test_mixed_scenario_existing_community_and_new_bussola_generates_password_or_hint():
    """
    Cenário misto real: aluno JÁ tem conta na Comunidade (cai no fallback grant_course_access)
    e NÃO tem conta na Bússola (cria conta nova com senha).
    Cada prefixo deve receber o valor correto em `password_or_hint`, `email` e `login_url`.
    """
    srv_comunidade = MagicMock(id=1, client_id=10, name="Comunidade", is_active=True, cached_tools=[])
    srv_bussola = MagicMock(id=2, client_id=10, name="Bússola", is_active=True, cached_tools=[])

    fake_db = MagicMock()
    fake_db.query.return_value.filter.return_value.first.side_effect = [srv_comunidade, srv_bussola]

    mapping = MagicMock()
    mapping.mcp_actions = [
        {
            "enabled": True,
            "server_id": 1,
            "tool_name": "create_student",
            "output_prefix": "comunidade",
            "arguments": {"email": "{{email}}", "password": "{{senha_compartilhada}}"},
            "on_already_exists": {
                "enabled": True,
                "tool_name": "grant_course_access",
                "arguments": {"email": "{{email}}"},
                "password_hint": "Use a sua senha atual da Comunidade",
                "default_login_url": "https://comunidade.meusite.com/login",
            },
        },
        {
            "enabled": True,
            "server_id": 2,
            "tool_name": "create_bussola_account",
            "output_prefix": "bussola",
            "arguments": {"email": "{{email}}", "password": "{{senha_compartilhada}}"},
            "on_already_exists": {
                "enabled": True,
                "tool_name": "grant_bussola_access",
                "arguments": {"email": "{{email}}"},
            },
        },
    ]

    async def fake_mcp_call(server, tool_name, args):
        if tool_name == "create_student":
            raise RuntimeError("Email já cadastrado no sistema (HTTP 409)")
        if tool_name == "grant_course_access":
            return {"status": "access_granted", "courses": ["Curso Novo"]}
        if tool_name == "create_bussola_account":
            return {
                "email": "aluno@teste.com",
                "password": "NovaSenhaBussola#2026",
                "login_url": "https://bussola.meusite.com/entrar",
            }
        raise AssertionError(f"Tool inesperada: {tool_name}")

    variables = {"email": "aluno@teste.com", "name": "Aluno Teste"}

    with patch("services.mcp_client_service.mcp_call_tool", side_effect=fake_mcp_call):
        await execute_mapping_mcp_actions(fake_db, 10, mapping, variables)

    assert variables["_mcp_fallback_used"] is True
    assert variables["comunidade.account_already_existed"] == "true"
    assert variables["comunidade.password_or_hint"] == "Use a sua senha atual da Comunidade"
    assert "comunidade.password" not in variables  # nunca inventa senha falsa no fallback
    assert variables["comunidade.email"] == "aluno@teste.com"
    assert variables["comunidade.login_url"] == "https://comunidade.meusite.com/login"

    assert variables["bussola.account_already_existed"] == "false"
    assert variables["bussola.password"] == "NovaSenhaBussola#2026"
    assert variables["bussola.password_or_hint"] == "NovaSenhaBussola#2026"
    assert variables["bussola.login_url"] == "https://bussola.meusite.com/entrar"


@pytest.mark.asyncio
async def test_fallback_uses_default_password_hint_and_rejects_non_http_login_url():
    srv = MagicMock(id=1, client_id=10, name="Comunidade", is_active=True, cached_tools=[])
    fake_db = MagicMock()
    fake_db.query.return_value.filter.return_value.first.return_value = srv

    mapping = MagicMock()
    mapping.mcp_actions = [
        {
            "enabled": True,
            "server_id": 1,
            "tool_name": "create_student",
            "output_prefix": "comunidade",
            "arguments": {"email": "{{email}}"},
            "on_already_exists": {
                "enabled": True,
                "tool_name": "grant_course_access",
                "arguments": {"email": "{{email}}"},
                "password_hint": "",
                "default_login_url": "javascript:alert(1)",
            },
        }
    ]

    async def fake_mcp_call(server, tool_name, args):
        if tool_name == "create_student":
            raise RuntimeError("already exists")
        return {"status": "ok"}

    variables = {"email": "aluno@teste.com"}
    with patch("services.mcp_client_service.mcp_call_tool", side_effect=fake_mcp_call):
        await execute_mapping_mcp_actions(fake_db, 10, mapping, variables)

    assert variables["comunidade.password_or_hint"] == DEFAULT_EXISTING_ACCOUNT_PASSWORD_HINT
    assert "comunidade.login_url" not in variables


def test_resolve_mcp_fallback_email_switches_when_fallback_active_and_valid():
    fake_db = MagicMock()
    fake_tpl = MagicMock(id=88, client_id=10, is_active=True, name="E-mail Conta Existente")
    fake_db.query.return_value.filter.return_value.first.return_value = fake_tpl

    mapping = MagicMock(
        mcp_fallback_email_template_id=88,
        mcp_fallback_email_subject="Seu novo curso foi liberado!",
    )

    # Quando caiu no fallback: troca para o template e assunto alternativos
    tid, subj, used = resolve_mcp_fallback_email(
        db=fake_db,
        client_id=10,
        mapping=mapping,
        variables={"_mcp_fallback_used": True},
        email_template_id=12,
        email_subject="Assunto Principal",
    )
    assert used is True
    assert tid == 88
    assert subj == "Seu novo curso foi liberado!"

    # Quando NÃO caiu no fallback: mantém o principal
    tid2, subj2, used2 = resolve_mcp_fallback_email(
        db=fake_db,
        client_id=10,
        mapping=mapping,
        variables={"_mcp_fallback_used": False},
        email_template_id=12,
        email_subject="Assunto Principal",
    )
    assert used2 is False
    assert tid2 == 12
    assert subj2 == "Assunto Principal"


def test_resolve_mcp_fallback_email_keeps_primary_if_template_inactive_or_other_client():
    fake_db = MagicMock()
    fake_db.query.return_value.filter.return_value.first.return_value = None

    mapping = MagicMock(
        mcp_fallback_email_template_id=999,
        mcp_fallback_email_subject="Inexistente",
    )
    tid, subj, used = resolve_mcp_fallback_email(
        db=fake_db,
        client_id=10,
        mapping=mapping,
        variables={"_mcp_fallback_used": True},
        email_template_id=12,
        email_subject="Assunto Principal",
    )
    assert used is False
    assert tid == 12
    assert subj == "Assunto Principal"


@pytest.mark.asyncio
async def test_process_webhook_email_actions_uses_fallback_template_subject_not_primary_override():
    fake_tpl = MagicMock(
        id=88,
        name="E-mail Fallback",
        subject="Assunto do Template Alternativo",
        body_html="<p>Link: {{comunidade.login_url}} | Senha: {{comunidade.password_or_hint}}</p>",
    )
    fake_cfg = MagicMock(client_id=10)

    q_tpl = MagicMock()
    q_tpl.filter.return_value.first.return_value = fake_tpl
    q_cfg = MagicMock()
    q_cfg.filter.return_value.first.return_value = fake_cfg

    fake_db = MagicMock()
    fake_db.query.side_effect = lambda m: q_tpl if getattr(m, "__name__", "") == "EmailTemplate" else q_cfg

    mapping = MagicMock(integration_id="integ-1", email_subject="Assunto do Principal (NAO USAR)")
    history = MagicMock(event_type="compra_aprovada")

    with patch("services.email_service.send_single_email", new_callable=AsyncMock) as mock_send, \
         patch("services.email_service.extract_template_invite_config", return_value={}):
        mock_send.return_value = {"success": True}
        await process_webhook_email_actions(
            db=fake_db,
            client_id=10,
            mapping=mapping,
            history=history,
            phone="5511999990000",
            variables={
                "email": "aluno@teste.com",
                "name": "Aluno",
                "comunidade.login_url": "https://comunidade.meusite.com/login",
                "comunidade.password_or_hint": "Use sua senha atual",
            },
            has_email_action=True,
            email_template_id=88,
            email_funnel_id=None,
            has_whatsapp_action=True,
            email_subject_override=None,
            use_template_subject_if_override_empty=True,
        )

    mock_send.assert_awaited_once()
    assert mock_send.call_args.kwargs["subject"] == "Assunto do Template Alternativo"


def test_schema_coerces_mcp_fallback_email_fields():
    m_empty = WebhookEventMappingBase(
        event_type="compra_aprovada",
        mcp_fallback_email_template_id="",
        mcp_fallback_email_subject="",
    )
    assert m_empty.mcp_fallback_email_template_id is None

    m_filled = WebhookEventMappingBase(
        event_type="compra_aprovada",
        mcp_fallback_email_template_id=42,
        mcp_fallback_email_subject="Acesso liberado!",
    )
    assert m_filled.mcp_fallback_email_template_id == 42
    assert m_filled.mcp_fallback_email_subject == "Acesso liberado!"


def test_mcp_fallback_email_migration_is_idempotent_on_sqlite():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE webhook_event_mappings (id INTEGER PRIMARY KEY, event_type VARCHAR)"))

    run_mcp_email_fb_migration(target_engine=engine)
    run_mcp_email_fb_migration(target_engine=engine)

    cols = [c["name"] for c in inspect(engine).get_columns("webhook_event_mappings")]
    assert "mcp_fallback_email_template_id" in cols
    assert "mcp_fallback_email_subject" in cols
