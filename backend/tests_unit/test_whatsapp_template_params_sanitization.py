import os
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Garante import do backend a partir da raiz ou da pasta backend
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from core.clients.whatsapp.client import WhatsAppClient  # noqa: E402
from services.webhooks_utils import extract_mapped_variables  # noqa: E402


def test_extract_mapped_variables_ignora_header_quando_header_format_none():
    """Garante que header fantasma salvo no mapping seja descartado quando template não tem HEADER."""
    mapping_config = [
        {"key": "1", "value": "custom", "custom_value": "https://aulas.exemplo.com/reg?t=1", "type": "body"},
        {"key": "2", "value": "custom", "custom_value": "https://bussola.exemplo.com/reg?t=2", "type": "body"},
        {"key": "0", "value": "custom", "custom_value": "https://s3.exemplo.com/video.mp4", "type": "header"},
    ]

    components = extract_mapped_variables({}, {}, mapping_config, header_format="NONE")

    assert len(components) == 1
    assert components[0]["type"] == "body"
    assert [p["text"] for p in components[0]["parameters"]] == [
        "https://aulas.exemplo.com/reg?t=1",
        "https://bussola.exemplo.com/reg?t=2",
    ]


@pytest.mark.asyncio
async def test_validate_template_params_remove_header_fantasma_quando_cache_so_tem_body():
    """Garante que _validate_template_params remove header incompatível quando cache só tem BODY."""
    fake_tpl = SimpleNamespace(
        name="compra_aprovada_bussula02",
        body="Acesse {{1}} e {{2}}",
        components=[{"type": "BODY", "text": "Acesse {{1}} e {{2}}"}],
    )
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = fake_tpl

    client = WhatsAppClient(client_id=1)
    components = [
        {"type": "body", "parameters": [{"type": "text", "text": "https://link1"}, {"type": "text", "text": "https://link2"}]},
        {"type": "header", "parameters": [{"type": "text", "text": "https://s3.exemplo.com/video.mp4"}]},
    ]

    with patch("database.SessionLocal", return_value=mock_db):
        result = await client._validate_template_params("compra_aprovada_bussula02", components)

    assert len(result) == 1
    assert result[0]["type"] == "body"
    mock_db.close.assert_called_once()


@pytest.mark.asyncio
async def test_validate_template_params_preserva_header_midia_quando_template_tem_video():
    """Garante que header de vídeo é preservado quando o template no cache possui HEADER VIDEO."""
    fake_tpl = SimpleNamespace(
        name="template_com_video",
        body="Olá {{1}}",
        components=[
            {"type": "HEADER", "format": "VIDEO"},
            {"type": "BODY", "text": "Olá {{1}}"},
        ],
    )
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = fake_tpl

    client = WhatsAppClient(client_id=1)
    components = [
        {"type": "header", "parameters": [{"type": "video", "video": {"link": "https://s3.exemplo.com/video.mp4"}}]},
        {"type": "body", "parameters": [{"type": "text", "text": "Maria"}]},
    ]

    with patch("database.SessionLocal", return_value=mock_db):
        result = await client._validate_template_params("template_com_video", components)

    assert len(result) == 2
    assert result[0]["type"] == "header"
    assert result[1]["type"] == "body"


@pytest.mark.asyncio
async def test_validate_template_params_nao_zera_body_com_variaveis_nomeadas():
    """Garante que variáveis nomeadas ({{link}}) não zeram os parâmetros enviados no body."""
    fake_tpl = SimpleNamespace(
        name="template_nomeado",
        body="Seu acesso: {{link}}",
        components=[{"type": "BODY", "text": "Seu acesso: {{link}}"}],
    )
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = fake_tpl

    client = WhatsAppClient(client_id=1)
    components = [{"type": "body", "parameters": [{"type": "text", "text": "https://app.exemplo.com"}]}]

    with patch("database.SessionLocal", return_value=mock_db):
        result = await client._validate_template_params("template_nomeado", components)

    assert result[0]["parameters"] == [{"type": "text", "text": "https://app.exemplo.com"}]


@pytest.mark.asyncio
async def test_validate_template_params_sanitiza_quebras_tabs_espacos_e_vazio():
    """Garante sanitização de \\n, \\r, \\t, excesso de espaços e fallback '-' para vazio."""
    fake_tpl = SimpleNamespace(
        name="tpl_texto",
        body="Oi {{1}} {{2}}",
        components=[{"type": "BODY", "text": "Oi {{1}} {{2}}"}],
    )
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = fake_tpl

    client = WhatsAppClient(client_id=1)
    components = [
        {
            "type": "body",
            "parameters": [
                {"type": "text", "text": "Linha1\nLinha2\tCom      Espacos"},
                {"type": "text", "text": "   \n\t  "},
            ],
        }
    ]

    with patch("database.SessionLocal", return_value=mock_db):
        result = await client._validate_template_params("tpl_texto", components)

    texts = [p["text"] for p in result[0]["parameters"]]
    assert texts[0] == "Linha1 Linha2 Com    Espacos"
    assert texts[1] == "-"


@pytest.mark.asyncio
async def test_send_template_expoe_error_data_details_em_erro_132018():
    """Garante que send_template retorna e loga error_data.details quando Meta devolve #132018."""
    client = WhatsAppClient(client_id=1)

    fake_response = MagicMock()
    fake_response.status_code = 400
    fake_response.text = "Bad Request"
    fake_response.json.return_value = {
        "error": {
            "code": 132018,
            "message": "(#132018) There's an issue with the parameters in your template",
            "error_data": {"details": "header: Header does not require parameters"},
        }
    }

    mock_http = AsyncMock()
    mock_http.__aenter__.return_value.post = AsyncMock(return_value=fake_response)

    with patch("core.clients.whatsapp.client.get_setting", side_effect=lambda k, d="", client_id=None: "val"), \
         patch.object(client, "_validate_template_params", AsyncMock(return_value=[])), \
         patch("httpx.AsyncClient", return_value=mock_http):
        res = await client.send_template("5511999999999", "compra_aprovada_bussula02", "pt_BR", [])

    assert res["error"] is True
    assert res["code"] == 132018
    assert "Header does not require parameters" in res["detail"]


@pytest.mark.asyncio
async def test_send_text_and_reaction_official_do_not_raise_name_error():
    """Garante que send_text_official, send_reaction_official e send_interactive_poll funcionam sem NameError ('re')."""
    client = WhatsAppClient(client_id=1)
    captured_payloads = []

    async def fake_meta_request(method, endpoint, **kwargs):
        captured_payloads.append(kwargs.get("json"))
        return {"messages": [{"id": "wamid.ok"}]}

    with patch.object(client, "_meta_request", side_effect=fake_meta_request):
        res_text = await client.send_text_official("5521980367752", "Boa tarde")
        res_react = await client.send_reaction_official("5521980367752", "wamid.123", "👍")
        res_poll = await client.send_interactive_poll("5521980367752", "Dúvida?", ["Sim", "Não"])

    assert res_text["messages"][0]["id"] == "wamid.ok"
    assert res_react["messages"][0]["id"] == "wamid.ok"
    assert res_poll["messages"][0]["id"] == "wamid.ok"
    assert [p["to"] for p in captured_payloads] == ["5521980367752", "5521980367752", "5521980367752"]
    assert captured_payloads[0]["text"]["body"] == "Boa tarde"
    assert captured_payloads[1]["reaction"]["emoji"] == "👍"
