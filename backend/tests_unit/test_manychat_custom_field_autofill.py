"""Regressão: preenchimento automático de telefone_whatsapp ao criar/recriar contato no ManyChat."""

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


def test_novo_contato_sem_custom_field_name_preenche_telefone_whatsapp():
    """Contato novo com custom_field_name=None deve gravar telefone_whatsapp automaticamente."""
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    post_calls = []

    async def fake_post(url, json=None, headers=None):
        post_calls.append((url, json))
        if "createSubscriber" in url:
            return _make_resp(200, {"status": "success", "data": {"id": 324187776}})
        return _make_resp(200, {"status": "success"})

    mock_client.post.side_effect = fake_post

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=1,
                name="Milton Otokiti Nakao",
                phone="5511924925757",
                tag="WebinarVendCotas27",
                custom_field_name=None,
            )
        )

    assert res["status"] == "success"
    assert res["contact"]["status"] == "created"
    assert res["contact"]["id"] == 324187776
    cf_calls = [c for c in post_calls if "setCustomFieldByName" in c[0]]
    assert len(cf_calls) == 1
    assert cf_calls[0][1] == {
        "subscriber_id": 324187776,
        "field_name": "telefone_whatsapp",
        "field_value": "+5511924925757",
    }


def test_novo_contato_com_custom_field_invalido_usa_fallback_telefone_whatsapp():
    """Valores como '' ou '{phone}' devem cair no padrão telefone_whatsapp."""
    for raw_cf in ("", "   ", "{phone}", "phone"):
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        post_calls = []

        async def fake_post(url, json=None, headers=None):
            post_calls.append((url, json))
            if "createSubscriber" in url:
                return _make_resp(200, {"status": "success", "data": {"id": 99001}})
            return _make_resp(200, {"status": "success"})

        mock_client.post.side_effect = fake_post

        with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
             patch("httpx.AsyncClient", return_value=mock_client):
            res = asyncio.run(
                sync_to_manychat(
                    client_id=1,
                    name="Lead Teste",
                    phone="5511988887777",
                    tag="TagTeste",
                    custom_field_name=raw_cf,
                )
            )

        assert res["status"] == "success"
        cf_calls = [c for c in post_calls if "setCustomFieldByName" in c[0]]
        assert len(cf_calls) == 1
        assert cf_calls[0][1]["field_name"] == "telefone_whatsapp"
        assert cf_calls[0][1]["field_value"] == "+5511988887777"


def test_novo_contato_respeita_custom_field_name_configurado():
    """Quando o mapeamento configura outro campo (ex: meu_zap), deve respeitá-lo."""
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    post_calls = []

    async def fake_post(url, json=None, headers=None):
        post_calls.append((url, json))
        if "createSubscriber" in url:
            return _make_resp(200, {"status": "success", "data": {"id": 771122}})
        return _make_resp(200, {"status": "success"})

    mock_client.post.side_effect = fake_post

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=1,
                name="Lead Custom",
                phone="5511977776666",
                tag="TagTeste",
                custom_field_name="meu_zap",
            )
        )

    assert res["status"] == "success"
    cf_calls = [c for c in post_calls if "setCustomFieldByName" in c[0]]
    assert len(cf_calls) == 1
    assert cf_calls[0][1]["field_name"] == "meu_zap"


def test_contato_recriado_apos_delecao_tambem_preenche_telefone_whatsapp():
    """No fallback deleteSubscriber -> createSubscriber, o novo ID também deve ter o campo preenchido."""
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    post_calls = []
    create_count = 0
    tag_count = 0

    async def fake_post(url, json=None, headers=None):
        nonlocal create_count, tag_count
        post_calls.append((url, json))
        if "createSubscriber" in url:
            create_count += 1
            if create_count == 1:
                return _make_resp(400, text="Subscriber already exists: 111222333")
            return _make_resp(200, {"status": "success", "data": {"id": 444555666}})
        if "addTagByName" in url:
            tag_count += 1
            if tag_count == 1:
                return _make_resp(400, text="Cannot add tag to broken subscriber")
            return _make_resp(200, {"status": "success"})
        return _make_resp(200, {"status": "success"})

    mock_client.post.side_effect = fake_post

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=1,
                name="Contato Recriado",
                phone="5511966665555",
                tag="WebinarVendCotas27",
                custom_field_name=None,
            )
        )

    assert res["status"] == "success"
    assert res["contact"]["status"] == "created"
    assert res["contact"]["id"] == 444555666
    cf_calls = [c for c in post_calls if "setCustomFieldByName" in c[0]]
    assert len(cf_calls) == 1
    assert cf_calls[0][1] == {
        "subscriber_id": 444555666,
        "field_name": "telefone_whatsapp",
        "field_value": "+5511966665555",
    }


def test_falha_no_custom_field_nao_derruba_sucesso_da_tag():
    """Se a conta ManyChat não possuir o campo telefone_whatsapp (HTTP 400), a tag segue aplicada com sucesso."""
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client

    async def fake_post(url, json=None, headers=None):
        if "createSubscriber" in url:
            return _make_resp(200, {"status": "success", "data": {"id": 555666}})
        if "setCustomFieldByName" in url:
            return _make_resp(400, text="Custom field not found")
        return _make_resp(200, {"status": "success"})

    mock_client.post.side_effect = fake_post

    with patch("services.manychat.get_settings", return_value={"MANYCHAT_API_KEY": "tok_123"}), \
         patch("httpx.AsyncClient", return_value=mock_client):
        res = asyncio.run(
            sync_to_manychat(
                client_id=1,
                name="Sem Campo Na Conta",
                phone="5511955554444",
                tag="WebinarVendCotas27",
                custom_field_name=None,
            )
        )

    assert res["status"] == "success"
    assert res["tag"]["status"] == "applied"
