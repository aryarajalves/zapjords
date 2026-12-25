import asyncio
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.manychat import sync_to_manychat


def _make_resp(status_code=200, json_data=None, text=""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data if json_data is not None else {}
    resp.text = text
    return resp


def test_find_by_custom_field_matches_phone_with_plus_prefix():
    """
    Regressão: quando o campo customizado no ManyChat guarda o telefone com '+'
    (ex: +5511999999999), a busca findByCustomField deve testar com '%2B' e localizar o contato.
    """
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client

    async def fake_post(url, json=None, headers=None):
        if "createSubscriber" in url:
            return _make_resp(400, text="Subscriber already exists")
        if "createTag" in url or "addTagByName" in url:
            return _make_resp(200, {"status": "success"})
        return _make_resp(200, {"status": "success"})

    async def fake_get(url, headers=None):
        if "getCustomFields" in url:
            return _make_resp(200, {"data": [{"id": 77, "name": "whatsapp_phone"}]})
        if "findByCustomField" in url:
            # Só encontra se a busca enviar o '+' encodado (%2B5511999999999)
            if "field_value=%2B5511999999999" in url or "field_value=+5511999999999" in url:
                return _make_resp(200, {"data": [{"id": 888001}]})
            return _make_resp(200, {"data": []})
        return _make_resp(200, {"data": []})

    mock_client.post.side_effect = fake_post
    mock_client.get.side_effect = fake_get

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=14,
                name="Contato Antigo",
                phone="5511999999999",
                tag="WebinarVendCotas27",
                custom_field_name="whatsapp_phone",
            )
        )

    assert res["status"] == "success"
    assert res["contact"]["id"] == 888001
    assert res["tag"]["status"] == "applied"


def test_find_by_first_name_rescues_existing_contact_and_self_heals():
    """
    Regressão: contato antigo está no ManyChat apenas como 'Maria' (sem System Field Phone),
    mas webhook chegou como 'Maria Eduarda Silva'. Deve tentar busca pelo primeiro nome,
    confirmar pelo whatsapp_phone no getInfo, aplicar a tag e auto-curar o campo customizado.
    """
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    post_calls = []

    async def fake_post(url, json=None, headers=None):
        post_calls.append((url, json))
        if "createSubscriber" in url:
            return _make_resp(400, text="Subscriber already exists")
        return _make_resp(200, {"status": "success"})

    async def fake_get(url, headers=None):
        if "getCustomFields" in url:
            return _make_resp(200, {"data": [{"id": 77, "name": "whatsapp_phone"}]})
        if "findByName" in url:
            # Nome completo não retorna nada; primeiro nome retorna 2 Marias
            if "name=Maria%20Eduarda%20Silva" in url or "name=Maria Eduarda Silva" in url:
                return _make_resp(200, {"data": []})
            if "name=Maria" in url:
                return _make_resp(200, {"data": [{"id": 5001}, {"id": 5002}]})
        if "getInfo?subscriber_id=5001" in url:
            return _make_resp(200, {"data": {"id": 5001, "whatsapp_phone": "+5511911112222"}})
        if "getInfo?subscriber_id=5002" in url:
            return _make_resp(200, {"data": {"id": 5002, "whatsapp_phone": "+5511988887777"}})
        return _make_resp(200, {"data": []})

    mock_client.post.side_effect = fake_post
    mock_client.get.side_effect = fake_get

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=14,
                name="Maria Eduarda Silva",
                phone="5511988887777",
                tag="WebinarVendCotas27",
                custom_field_name="whatsapp_phone",
            )
        )

    assert res["status"] == "success"
    assert res["contact"]["id"] == 5002
    assert res["tag"]["status"] == "applied"
    # Verifica auto-cura: gravou no campo customizado (setCustomField ou setCustomFieldByName)
    cf_calls = [c for c in post_calls if "setCustomField" in c[0]]
    assert len(cf_calls) >= 1
    assert cf_calls[0][1]["subscriber_id"] == 5002
    assert cf_calls[0][1]["field_value"] == "+5511988887777"


def test_first_name_fallback_does_not_bind_ambiguous_candidate_without_phone():
    """
    Cenário de risco: na busca apenas pelo primeiro nome ('Maria'), um único candidato
    sem whatsapp_id/phone e sem email batendo NÃO pode ser vinculado (evita falso positivo).
    """
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client

    async def fake_post(url, json=None, headers=None):
        if "createSubscriber" in url:
            return _make_resp(400, text="Subscriber already exists")
        return _make_resp(200, {"status": "success"})

    async def fake_get(url, headers=None):
        if "getCustomFields" in url:
            return _make_resp(200, {"data": []})
        if "findByName" in url:
            if "name=Maria%20Eduarda" in url or "name=Maria Eduarda" in url:
                return _make_resp(200, {"data": []})
            if "name=Maria" in url:
                return _make_resp(200, {"data": [{"id": 9001}]})
        if "getInfo?subscriber_id=9001" in url:
            return _make_resp(200, {"data": {"id": 9001, "whatsapp_id": "", "whatsapp_phone": "", "email": "outra@example.com"}})
        return _make_resp(200, {"data": []})

    mock_client.post.side_effect = fake_post
    mock_client.get.side_effect = fake_get

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=14,
                name="Maria Eduarda",
                phone="5511988887777",
                tag="WebinarVendCotas27",
                email="maria@example.com",
                custom_field_name="whatsapp_phone",
            )
        )

    assert res["status"] == "failed"
    assert res["contact"]["id"] is None


def test_create_subscriber_self_heals_custom_field_and_sends_phone():
    """
    Regressão: ao criar um contato novo com custom_field_name informado,
    envia 'phone' no createSubscriber e grava o telefone no campo customizado.
    """
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    post_calls = []

    async def fake_post(url, json=None, headers=None):
        post_calls.append((url, json))
        if "createSubscriber" in url:
            return _make_resp(200, {"data": {"id": 333444}})
        return _make_resp(200, {"status": "success"})

    mock_client.post.side_effect = fake_post

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=14,
                name="Novo Lead",
                phone="5511977776666",
                tag="WebinarVendCotas27",
                custom_field_name="whatsapp_phone",
            )
        )

    assert res["status"] == "success"
    assert res["contact"]["status"] == "created"
    create_call = [c for c in post_calls if "createSubscriber" in c[0]][0]
    assert create_call[1]["phone"] == "+5511977776666"
    cf_calls = [c for c in post_calls if "setCustomField" in c[0]]
    assert len(cf_calls) == 1
    assert cf_calls[0][1]["subscriber_id"] == 333444
    assert cf_calls[0][1]["field_name"] == "whatsapp_phone"
    assert cf_calls[0][1]["field_value"] == "+5511977776666"


def test_self_heal_failure_does_not_break_tag_application():
    """
    Cenário de risco (falha parcial): se setCustomFieldByName ou updateSubscriber falhar,
    a aplicação da tag ainda deve acontecer normalmente e retornar status 'success'.
    """
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client

    async def fake_post(url, json=None, headers=None):
        if "createSubscriber" in url:
            return _make_resp(200, {"data": {"id": 444555}})
        if "setCustomField" in url or "updateSubscriber" in url:
            raise RuntimeError("ManyChat temporary 500")
        return _make_resp(200, {"status": "success"})

    mock_client.post.side_effect = fake_post

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=14,
                name="Lead Parcial",
                phone="5511966665555",
                tag="WebinarVendCotas27",
                custom_field_name="whatsapp_phone",
            )
        )

    assert res["status"] == "success"
    assert res["tag"]["status"] == "applied"


def test_create_subscriber_fallback_when_phone_import_denied():
    """
    Cenário de risco: se a conta do ManyChat recusar o campo 'phone' no createSubscriber
    (ex: conta sem SMS habilitado), deve tentar novamente sem 'phone' e criar normalmente.
    """
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    create_payloads = []

    async def fake_post(url, json=None, headers=None):
        if "createSubscriber" in url:
            create_payloads.append(dict(json))
            if "phone" in json:
                return _make_resp(400, text="Permission denied to import phone")
            return _make_resp(200, {"data": {"id": 777888}})
        return _make_resp(200, {"status": "success"})

    mock_client.post.side_effect = fake_post

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=14,
                name="Lead Sem SMS",
                phone="5511955554444",
                tag="WebinarVendCotas27",
            )
        )

    assert res["status"] == "success"
    assert res["contact"]["id"] == 777888
    assert len(create_payloads) == 2
    assert "phone" in create_payloads[0]
    assert "phone" not in create_payloads[1]


def test_first_name_scan_respects_candidate_limit():
    """
    Cenário de risco (limites): se findByName retornar 40 candidatos,
    deve respeitar o teto de inspeções (25) para evitar estourar rate limit/timeout.
    """
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    get_info_calls = []

    async def fake_post(url, json=None, headers=None):
        if "createSubscriber" in url:
            return _make_resp(400, text="Subscriber already exists")
        return _make_resp(200, {"status": "success"})

    async def fake_get(url, headers=None):
        if "getCustomFields" in url:
            return _make_resp(200, {"data": []})
        if "findByName" in url:
            if "name=Joao" in url and "Silva" not in url:
                return _make_resp(200, {"data": [{"id": 1000 + i} for i in range(40)]})
            return _make_resp(200, {"data": []})
        if "getInfo?subscriber_id=" in url:
            get_info_calls.append(url)
            return _make_resp(200, {"data": {"id": 1000, "whatsapp_phone": "+5511900000000"}})
        return _make_resp(200, {"data": []})

    mock_client.post.side_effect = fake_post
    mock_client.get.side_effect = fake_get

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=14,
                name="Joao Silva",
                phone="5511944443333",
                tag="WebinarVendCotas27",
            )
        )

    assert res["status"] == "failed"
    assert len(get_info_calls) <= 25
