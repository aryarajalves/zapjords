import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from services.bussola_invite_service import (
    generate_bussola_invite,
    test_bussola_connection as execute_test_bussola_connection,
    resolve_docker_host_url,
    build_bussola_invite_payload,
    extract_bussola_invite_options,
    extract_bussola_mapping_fields,
)


def test_resolve_docker_host_url():
    assert resolve_docker_host_url("http://localhost:8005") == "http://host.docker.internal:8005"
    assert resolve_docker_host_url("http://127.0.0.1:8005") == "http://host.docker.internal:8005"
    assert resolve_docker_host_url("https://api.bussolaastrologica.com.br") == "https://api.bussolaastrologica.com.br"


@pytest.mark.asyncio
async def test_generate_bussola_invite_missing_key():
    with patch("services.bussola_invite_service.get_setting", return_value=""), \
         patch.dict("os.environ", {"BUSSOLA_API_KEY": ""}, clear=False):
        res = await generate_bussola_invite(
            client_id=1,
            role="client",
            validity_type="never"
        )
        assert res is None


@pytest.mark.asyncio
async def test_generate_bussola_invite_success():
    mock_response_data = {
        "id": "e8a9f24b-32c1-4b10-8b9a-112233445566",
        "token": "4vK9L_8xYzQ1mNoP2rStUvWxYz0123456789abcde",
        "role": "client",
        "role_label": "Aluno",
        "validity_type": "never",
        "expires_at": None,
        "invite_path": "/cadastro?token=4vK9L_8xYzQ1mNoP2rStUvWxYz0123456789abcde",
        "invite_url": "https://bussolaastrologica.com.br/cadastro?token=4vK9L_8xYzQ1mNoP2rStUvWxYz0123456789abcde"
    }

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = mock_response_data

    with patch("services.bussola_invite_service.get_setting") as mock_get_setting, \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        
        mock_get_setting.side_effect = lambda key, default=None, client_id=None: {
            "BUSSOLA_API_URL": "http://localhost:8005",
            "BUSSOLA_API_KEY": "bussola_ext_sec_teste"
        }.get(key, default)
        mock_post.return_value = mock_resp

        result = await generate_bussola_invite(
            client_id=1,
            role="client",
            validity_type="never"
        )

        assert result is not None
        assert result["invite_url"] == "https://bussolaastrologica.com.br/cadastro?token=4vK9L_8xYzQ1mNoP2rStUvWxYz0123456789abcde"
        assert result["token"] == "4vK9L_8xYzQ1mNoP2rStUvWxYz0123456789abcde"
        assert result["role"] == "client"

        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        assert args[0] == "http://host.docker.internal:8005/admin/invites"
        assert kwargs["headers"]["X-API-Key"] == "bussola_ext_sec_teste"
        assert kwargs["json"]["role"] == "client"
        assert kwargs["json"]["validity_type"] == "never"


@pytest.mark.asyncio
async def test_generate_bussola_invite_custom_key_override():
    mock_resp = MagicMock()
    mock_resp.status_code = 201
    mock_resp.json.return_value = {"invite_url": "https://custom.com/invite"}

    with patch("services.bussola_invite_service.get_setting") as mock_get_setting, \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        
        mock_get_setting.return_value = "https://api.bussolaastrologica.com.br"
        mock_post.return_value = mock_resp

        result = await generate_bussola_invite(
            client_id=1,
            role="admin",
            validity_type="48h",
            custom_api_key="bussola_custom_key_xyz"
        )

        assert result is not None
        assert result["invite_url"] == "https://custom.com/invite"

        args, kwargs = mock_post.call_args
        assert kwargs["headers"]["X-API-Key"] == "bussola_custom_key_xyz"
        assert kwargs["json"]["role"] == "admin"
        assert kwargs["json"]["validity_type"] == "48h"


@pytest.mark.asyncio
async def test_generate_bussola_invite_http_error():
    mock_resp = MagicMock()
    mock_resp.status_code = 403
    mock_resp.text = "Invalid API Key"

    with patch("services.bussola_invite_service.get_setting", return_value="chave_invalida"), \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        
        mock_post.return_value = mock_resp

        result = await generate_bussola_invite(
            client_id=1,
            role="client"
        )
        assert result is None


@pytest.mark.asyncio
async def test_bussola_test_connection_success():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "invite_url": "https://bussolaastrologica.com.br/cadastro?token=test_token",
        "token": "test_token"
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp

        result = await execute_test_bussola_connection("http://localhost:8005", "bussola_ext_sec_123")
        assert result["success"] is True
        assert "estabelecida com sucesso" in result["message"]
        assert result["invite_url"] == "https://bussolaastrologica.com.br/cadastro?token=test_token"


@pytest.mark.asyncio
async def test_bussola_test_connection_failure():
    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.text = "Chave externa inválida"

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp

        result = await execute_test_bussola_connection("http://localhost:8005", "chave_errada")
        assert result["success"] is False
        assert "401" in result["error"]


def test_bussola_settings_endpoint_route_registered():
    """
    Garante que a rota POST /api/settings/test-bussola-connection está registrada no app FastAPI
    (evitando 405 Method Not Allowed ao testar a conexão na aba Avançado de Configurações).
    """
    from main import app
    openapi_paths = app.openapi().get("paths", {})
    assert "/api/settings/test-bussola-connection" in openapi_paths
    assert "post" in openapi_paths["/api/settings/test-bussola-connection"]
    assert "/api/test-bussola-connection" in openapi_paths
    assert "post" in openapi_paths["/api/test-bussola-connection"]


@pytest.mark.asyncio
async def test_bussola_test_connection_uses_saved_key_when_payload_is_masked():
    """
    Garante que se o frontend enviar a chave mascarada (ex: '97b9****784a'),
    o endpoint ignora a máscara e busca a chave real descriptografada no banco.
    """
    from routers.bussola import handle_test_bussola_connection, TestBussolaRequest
    from models import AppConfig

    mock_db = MagicMock()
    mock_cfg = MagicMock(spec=AppConfig)
    mock_cfg.value = "encrypted_real_key"
    mock_db.query.return_value.filter.return_value.first.return_value = mock_cfg

    payload = TestBussolaRequest(
        api_url="https://bussolaappback.aryaraj.shop",
        api_key="97b9****************************784a"
    )

    with patch("routers.bussola.decrypt_token", return_value="real_unmasked_key_123"), \
         patch("routers.bussola.test_bussola_connection", new_callable=AsyncMock, return_value={"success": True}) as mock_test:
        res = await handle_test_bussola_connection(
            payload=payload,
            x_client_id=1,
            current_user=MagicMock(),
            db=mock_db,
        )
        assert res["success"] is True
        mock_test.assert_awaited_once_with(
            "https://bussolaappback.aryaraj.shop",
            "real_unmasked_key_123",
            role="client",
            validity_type="never",
            access_days=None,
            request_limit_mode="strict",
            max_total_requests=None,
            daily_request_limit=None,
            allow_multiple_profiles=False,
            max_extra_profiles=None,
        )


@pytest.mark.asyncio
async def test_bussola_test_connection_forwards_role_and_validity():
    """
    Garante que o endpoint repassa role, validity_type e limites de IA / múltiplos perfis
    customizados para a função test_bussola_connection.
    """
    from routers.bussola import handle_test_bussola_connection, TestBussolaRequest

    mock_db = MagicMock()
    payload = TestBussolaRequest(
        api_url="https://bussolaappback.aryaraj.shop",
        api_key="custom_trigger_key",
        role="admin",
        validity_type="24h",
        access_days=365,
        request_limit_mode="quota_then_daily",
        max_total_requests=300,
        daily_request_limit=5,
        allow_multiple_profiles=True,
        max_extra_profiles=5,
    )

    with patch("routers.bussola.test_bussola_connection", new_callable=AsyncMock, return_value={"success": True}) as mock_test:
        res = await handle_test_bussola_connection(
            payload=payload,
            x_client_id=1,
            current_user=MagicMock(),
            db=mock_db,
        )
        assert res["success"] is True
        mock_test.assert_awaited_once_with(
            "https://bussolaappback.aryaraj.shop",
            "custom_trigger_key",
            role="admin",
            validity_type="24h",
            access_days=365,
            request_limit_mode="quota_then_daily",
            max_total_requests=300,
            daily_request_limit=5,
            allow_multiple_profiles=True,
            max_extra_profiles=5,
        )


@pytest.mark.asyncio
async def test_generate_bussola_invite_with_limits_and_multiple_profiles():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"invite_url": "https://bussolaastrologica.com.br/cadastro?token=full_123"}

    with patch("services.bussola_invite_service.get_setting") as mock_get_setting, \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_get_setting.side_effect = lambda key, default=None, client_id=None: {
            "BUSSOLA_API_URL": "https://api.bussolaastrologica.com.br",
            "BUSSOLA_API_KEY": "bussola_key_123",
        }.get(key, default)
        mock_post.return_value = mock_resp

        result = await generate_bussola_invite(
            client_id=1,
            role="client",
            validity_type="never",
            access_days=365,
            request_limit_mode="quota_then_daily",
            max_total_requests=300,
            daily_request_limit=5,
            allow_multiple_profiles=True,
            max_extra_profiles=5,
        )

        assert result["invite_url"] == "https://bussolaastrologica.com.br/cadastro?token=full_123"
        _, kwargs = mock_post.call_args
        assert kwargs["json"] == {
            "role": "client",
            "validity_type": "never",
            "access_days": 365,
            "request_limit_mode": "quota_then_daily",
            "max_total_requests": 300,
            "daily_request_limit": 5,
            "allow_multiple_profiles": True,
            "max_extra_profiles": 5,
        }


def test_build_payload_omits_max_extra_profiles_when_multiple_disabled():
    payload = build_bussola_invite_payload(
        role="client",
        validity_type="never",
        allow_multiple_profiles=False,
        max_extra_profiles=5,
    )
    assert payload["allow_multiple_profiles"] is False
    assert "max_extra_profiles" not in payload


def test_extract_bussola_helpers():
    mock_mapping = MagicMock(
        bussola_auto_create_invite=True,
        bussola_invite_role="client",
        bussola_validity_type="72h",
        bussola_custom_api_key="ck_123",
        bussola_access_days=90,
        bussola_request_limit_mode="quota_then_daily",
        bussola_max_total_requests=100,
        bussola_daily_request_limit=3,
        bussola_allow_multiple_profiles=True,
        bussola_max_extra_profiles=4,
    )
    opts = extract_bussola_invite_options(mock_mapping)
    assert opts == {
        "role": "client",
        "validity_type": "72h",
        "custom_api_key": "ck_123",
        "access_days": 90,
        "request_limit_mode": "quota_then_daily",
        "max_total_requests": 100,
        "daily_request_limit": 3,
        "allow_multiple_profiles": True,
        "max_extra_profiles": 4,
    }
    fields = extract_bussola_mapping_fields(mock_mapping)
    assert fields["bussola_auto_create_invite"] is True
    assert fields["bussola_access_days"] == 90
    assert fields["bussola_request_limit_mode"] == "quota_then_daily"
    assert fields["bussola_max_total_requests"] == 100
    assert fields["bussola_daily_request_limit"] == 3
    assert fields["bussola_allow_multiple_profiles"] is True
    assert fields["bussola_max_extra_profiles"] == 4


def test_extract_bussola_invite_options_and_columns_from_dict():
    from services.bussola_invite_service import extract_bussola_invite_columns

    raw = {
        "bussola_invite_role": "client",
        "bussola_validity_type": "never",
        "bussola_access_days": "365",
        "bussola_request_limit_mode": "quota_then_daily",
        "bussola_max_total_requests": 100,
        "bussola_daily_request_limit": "3",
        "bussola_allow_multiple_profiles": True,
        "bussola_max_extra_profiles": 5,
    }
    opts = extract_bussola_invite_options(raw)
    assert opts["access_days"] == 365
    assert opts["request_limit_mode"] == "quota_then_daily"
    assert opts["max_total_requests"] == 100
    assert opts["daily_request_limit"] == 3
    assert opts["allow_multiple_profiles"] is True
    assert opts["max_extra_profiles"] == 5

    cols = extract_bussola_invite_columns(raw)
    assert cols == {
        "bussola_invite_role": "client",
        "bussola_validity_type": "never",
        "bussola_access_days": 365,
        "bussola_request_limit_mode": "quota_then_daily",
        "bussola_max_total_requests": 100,
        "bussola_daily_request_limit": 3,
        "bussola_allow_multiple_profiles": True,
        "bussola_max_extra_profiles": 5,
    }


@pytest.mark.asyncio
async def test_bussola_test_connection_forwards_limits_payload():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"invite_url": "https://bussola.test/c", "token": "t"}

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        res = await execute_test_bussola_connection(
            "https://api.bussola.test",
            "key_123",
            role="client",
            validity_type="never",
            access_days=180,
            request_limit_mode="quota_then_daily",
            max_total_requests=100,
            daily_request_limit=3,
            allow_multiple_profiles=True,
            max_extra_profiles=2,
        )
        assert res["success"] is True
        _, kwargs = mock_post.call_args
        assert kwargs["json"]["access_days"] == 180
        assert kwargs["json"]["request_limit_mode"] == "quota_then_daily"
        assert kwargs["json"]["max_total_requests"] == 100
        assert kwargs["json"]["daily_request_limit"] == 3
        assert kwargs["json"]["allow_multiple_profiles"] is True
        assert kwargs["json"]["max_extra_profiles"] == 2
