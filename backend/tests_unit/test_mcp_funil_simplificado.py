"""
Testes da conversão do funil simplificado (lista de passos) para o grafo do
construtor visual, usado pela ferramenta MCP criar_funil_simplificado.
"""
import pytest
from pydantic import TypeAdapter, ValidationError
from typing import List

from services.mcp_servidor.funil_simplificado import (
    Passo, converter_para_grafo, templates_usados, MAX_NOS,
)
from services.mcp_servidor.funil_resumo import resumir_passos

_adaptador = TypeAdapter(List[Passo])


def _passos(dados):
    return _adaptador.validate_python(dados)


def test_funil_linear_gera_nos_e_arestas_em_sequencia():
    grafo = converter_para_grafo(_passos([
        {"tipo": "mensagem", "texto": "Olá"},
        {"tipo": "espera", "quantidade": 2, "unidade": "hours"},
        {"tipo": "template", "nome_template": "boas_vindas"},
        {"tipo": "midia", "url": "https://x.com/a.mp4", "tipo_midia": "video", "legenda": "Veja"},
        {"tipo": "midia", "url": "https://x.com/a.ogg", "tipo_midia": "audio"},
    ]))
    tipos = [n["type"] for n in grafo["nodes"]]
    assert tipos == ["messageNode", "delayNode", "templateNode", "mediaNode", "audioNode"]
    assert grafo["nodes"][0]["data"]["isStart"] is True
    assert all(not n["data"]["isStart"] for n in grafo["nodes"][1:])
    assert grafo["nodes"][1]["data"] == {"time": 2, "unit": "hours", "useRandom": False, "isStart": False}
    assert grafo["nodes"][2]["data"]["templateName"] == "boas_vindas"
    assert grafo["nodes"][3]["data"]["mediaUrl"] == "https://x.com/a.mp4"
    pares = [(e["source"], e["target"]) for e in grafo["edges"]]
    assert pares == [("node_1", "node_2"), ("node_2", "node_3"), ("node_3", "node_4"), ("node_4", "node_5")]
    assert all("sourceHandle" not in e for e in grafo["edges"])


def test_botoes_criam_saidas_button_e_default():
    grafo = converter_para_grafo(_passos([
        {"tipo": "botoes", "texto": "Escolha", "botoes": [
            {"texto": "A", "passos": [{"tipo": "mensagem", "texto": "Você escolheu A"}]},
            {"texto": "B", "passos": [{"tipo": "template", "nome_template": "tpl_b"}]},
        ], "passos_se_responder_texto": [{"tipo": "mensagem", "texto": "Use os botões"}]},
    ]))
    raiz = grafo["nodes"][0]
    assert raiz["type"] == "messageNode"
    assert raiz["data"]["buttons"] == ["A", "B"]
    saidas = {e["sourceHandle"]: e["target"] for e in grafo["edges"] if e["source"] == raiz["id"]}
    assert set(saidas) == {"button_0", "button_1", "default"}
    alvo_a = next(n for n in grafo["nodes"] if n["id"] == saidas["button_0"])
    assert alvo_a["data"]["content"] == "Você escolheu A"


def test_botoes_aninhados_e_templates_usados():
    passos = _passos([
        {"tipo": "template", "nome_template": "abertura"},
        {"tipo": "botoes", "texto": "1?", "botoes": [
            {"texto": "Sim", "passos": [
                {"tipo": "botoes", "texto": "2?", "botoes": [
                    {"texto": "Ok", "passos": [{"tipo": "template", "nome_template": "fechamento"}]},
                ]},
            ]},
        ]},
    ])
    grafo = converter_para_grafo(passos)
    assert len(grafo["nodes"]) == 4
    assert templates_usados(passos) == ["abertura", "fechamento"]


def test_botoes_precisam_ser_o_ultimo_passo():
    with pytest.raises(ValueError, match="último"):
        converter_para_grafo(_passos([
            {"tipo": "botoes", "texto": "?", "botoes": [{"texto": "Sim"}]},
            {"tipo": "mensagem", "texto": "depois"},
        ]))


def test_validacoes_de_botoes():
    with pytest.raises(ValidationError):
        _passos([{"tipo": "botoes", "texto": "?", "botoes": [{"texto": str(i)} for i in range(4)]}])
    with pytest.raises(ValidationError):
        _passos([{"tipo": "botoes", "texto": "?", "botoes": [{"texto": "x" * 21}]}])
    with pytest.raises(ValueError, match="diferentes"):
        converter_para_grafo(_passos([{"tipo": "botoes", "texto": "?", "botoes": [{"texto": "Sim"}, {"texto": "sim"}]}]))


def test_validacoes_gerais():
    with pytest.raises(ValueError):
        converter_para_grafo([])
    with pytest.raises(ValidationError):
        _passos([{"tipo": "midia", "url": "ftp://x/a.png"}])
    with pytest.raises(ValidationError):
        _passos([{"tipo": "desconhecido"}])
    with pytest.raises(ValueError, match="limite"):
        converter_para_grafo(_passos([{"tipo": "mensagem", "texto": "x"}] * (MAX_NOS + 1)))


def test_resumo_do_grafo_gerado():
    grafo = converter_para_grafo(_passos([
        {"tipo": "mensagem", "texto": "Oi"},
        {"tipo": "botoes", "texto": "Seguir?", "botoes": [{"texto": "Sim", "passos": [{"tipo": "espera", "quantidade": 1}]}]},
    ]))
    resumo = resumir_passos(grafo)
    assert resumo["formato"] == "grafo"
    assert resumo["total_passos"] == 3
    assert resumo["passos"][0]["inicio"] is True
    assert "Botões: Sim" in resumo["passos"][1]["descricao"]
    assert resumo["passos"][1]["saidas"][0]["saida"] == "button_0"
