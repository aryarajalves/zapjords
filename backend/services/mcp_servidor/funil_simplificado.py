"""
Conversão de um funil "simplificado" (lista linear de passos, com ramificação
simples por botões) para o grafo usado pelo construtor visual (React Flow):

    {"nodes": [{"id", "type", "position": {"x","y"}, "data": {...}}],
     "edges": [{"id", "source", "target", "sourceHandle", "animated"}]}

O formato dos nós segue core/engine/graph_executor.py e core/engine/nodes/*:
  - messageNode: data.content, data.buttons (botões -> saídas "button_{i}")
  - delayNode:   data.time, data.unit (seconds|minutes|hours|days)
  - templateNode: data.templateName, data.language
  - mediaNode:   data.mediaUrl, data.mediaType, data.caption, data.fileName
  - audioNode:   data.mediaUrl
O primeiro nó recebe data.isStart = True.
"""
from typing import Annotated, List, Literal, Optional, Union

from pydantic import BaseModel, Field

# Limites de segurança do funil gerado
MAX_NOS = 100
MAX_PROFUNDIDADE = 5
MAX_BOTOES = 3            # limite de botões de resposta rápida da API do WhatsApp
MAX_TEXTO_BOTAO = 20      # limite de caracteres do botão de resposta rápida
ESPACO_X = 320
ESPACO_Y = 180


class PassoMensagem(BaseModel):
    tipo: Literal["mensagem"] = "mensagem"
    texto: str = Field(..., min_length=1, max_length=4096, description="Texto da mensagem (aceita variáveis do ZapVoice)")


class PassoEspera(BaseModel):
    tipo: Literal["espera"] = "espera"
    quantidade: int = Field(..., ge=1, le=10000, description="Tempo de espera")
    unidade: Literal["seconds", "minutes", "hours", "days"] = Field("minutes", description="Unidade do tempo")


class PassoTemplate(BaseModel):
    tipo: Literal["template"] = "template"
    nome_template: str = Field(..., min_length=1, max_length=512, description="Nome do template aprovado")
    idioma: str = Field("pt_BR", max_length=10, description="Idioma do template")


class PassoMidia(BaseModel):
    tipo: Literal["midia"] = "midia"
    url: str = Field(..., pattern=r"^https?://", max_length=2000, description="Link público da mídia")
    tipo_midia: Literal["image", "video", "document", "audio"] = Field("image", description="Tipo da mídia")
    legenda: Optional[str] = Field(None, max_length=1024, description="Legenda (imagem/vídeo/documento)")
    nome_arquivo: Optional[str] = Field(None, max_length=200, description="Nome do arquivo (documentos)")


class OpcaoBotao(BaseModel):
    texto: str = Field(..., min_length=1, max_length=MAX_TEXTO_BOTAO, description="Texto do botão (máx. 20 caracteres)")
    passos: List["Passo"] = Field(default_factory=list, description="Passos executados quando o contato clica neste botão")


class PassoBotoes(BaseModel):
    tipo: Literal["botoes"] = "botoes"
    texto: str = Field(..., min_length=1, max_length=1024, description="Texto da mensagem com botões")
    botoes: List[OpcaoBotao] = Field(..., min_length=1, max_length=MAX_BOTOES, description="Até 3 botões")
    passos_se_responder_texto: List["Passo"] = Field(
        default_factory=list,
        description="Passos executados se o contato responder com texto em vez de clicar",
    )


Passo = Annotated[
    Union[PassoMensagem, PassoEspera, PassoTemplate, PassoMidia, PassoBotoes],
    Field(discriminator="tipo"),
]

OpcaoBotao.model_rebuild()
PassoBotoes.model_rebuild()


class _Construtor:
    """Acumula nós e arestas durante a conversão recursiva."""

    def __init__(self):
        self.nodes: List[dict] = []
        self.edges: List[dict] = []
        self.linha_por_coluna: dict = {}

    def _novo_id(self) -> str:
        if len(self.nodes) >= MAX_NOS:
            raise ValueError(f"O funil ultrapassa o limite de {MAX_NOS} passos.")
        return f"node_{len(self.nodes) + 1}"

    def adicionar_no(self, tipo: str, dados: dict, coluna: int) -> str:
        no_id = self._novo_id()
        linha = self.linha_por_coluna.get(coluna, 0)
        self.linha_por_coluna[coluna] = linha + 1
        if not self.nodes:
            dados = {**dados, "isStart": True}
        else:
            dados = {**dados, "isStart": False}
        self.nodes.append({
            "id": no_id,
            "type": tipo,
            "position": {"x": coluna * ESPACO_X, "y": linha * ESPACO_Y},
            "data": dados,
        })
        return no_id

    def ligar(self, origem: Optional[str], destino: str, saida: Optional[str]) -> None:
        if not origem:
            return
        aresta = {
            "id": f"e_{origem}_{saida or 'default'}_{destino}",
            "source": origem,
            "target": destino,
            "animated": True,
        }
        if saida:
            aresta["sourceHandle"] = saida
        self.edges.append(aresta)


def _no_do_passo(passo) -> tuple:
    """Retorna (tipo_do_no, dados) para os passos lineares."""
    if isinstance(passo, PassoMensagem):
        return "messageNode", {"content": passo.texto, "buttons": []}
    if isinstance(passo, PassoEspera):
        return "delayNode", {"time": passo.quantidade, "unit": passo.unidade, "useRandom": False}
    if isinstance(passo, PassoTemplate):
        return "templateNode", {"templateName": passo.nome_template, "language": passo.idioma}
    if isinstance(passo, PassoMidia):
        if passo.tipo_midia == "audio":
            return "audioNode", {"mediaUrl": passo.url}
        dados = {"mediaUrl": passo.url, "mediaType": passo.tipo_midia, "caption": passo.legenda or ""}
        if passo.nome_arquivo:
            dados["fileName"] = passo.nome_arquivo
        return "mediaNode", dados
    raise ValueError(f"Tipo de passo não suportado: {getattr(passo, 'tipo', '?')}")


def _converter(c: _Construtor, passos: list, origem: Optional[str], saida: Optional[str], coluna: int, profundidade: int) -> None:
    if profundidade > MAX_PROFUNDIDADE:
        raise ValueError(f"Ramificações aninhadas demais (máximo {MAX_PROFUNDIDADE} níveis).")

    anterior, saida_anterior = origem, saida
    for indice, passo in enumerate(passos):
        if isinstance(passo, PassoBotoes):
            if indice != len(passos) - 1:
                raise ValueError("O passo 'botoes' deve ser o último da sua lista: o fluxo continua dentro de cada botão.")
            textos = [b.texto.strip() for b in passo.botoes]
            if len({t.lower() for t in textos}) != len(textos):
                raise ValueError("Os textos dos botões devem ser diferentes entre si.")
            no_id = c.adicionar_no("messageNode", {"content": passo.texto, "buttons": textos}, coluna)
            c.ligar(anterior, no_id, saida_anterior)
            for i, botao in enumerate(passo.botoes):
                if botao.passos:
                    _converter(c, botao.passos, no_id, f"button_{i}", coluna + i + 1, profundidade + 1)
            if passo.passos_se_responder_texto:
                _converter(c, passo.passos_se_responder_texto, no_id, "default", coluna + len(passo.botoes) + 1, profundidade + 1)
            return

        tipo, dados = _no_do_passo(passo)
        no_id = c.adicionar_no(tipo, dados, coluna)
        c.ligar(anterior, no_id, saida_anterior)
        anterior, saida_anterior = no_id, None


def converter_para_grafo(passos: list) -> dict:
    """
    Converte a lista simplificada em grafo {'nodes', 'edges'} pronto para o
    construtor visual. Lança ValueError se a estrutura for inválida.
    """
    if not passos:
        raise ValueError("Informe ao menos um passo.")
    construtor = _Construtor()
    _converter(construtor, passos, None, None, 0, 0)
    validar_grafo(construtor.nodes, construtor.edges)
    return {"nodes": construtor.nodes, "edges": construtor.edges}


def validar_grafo(nodes: List[dict], edges: List[dict]) -> None:
    """Checagens finais: um único início, arestas válidas e todos os nós alcançáveis."""
    ids = {n["id"] for n in nodes}
    inicios = [n for n in nodes if n.get("data", {}).get("isStart")]
    if len(inicios) != 1:
        raise ValueError("O funil precisa de exatamente um passo inicial.")
    for e in edges:
        if e["source"] not in ids or e["target"] not in ids:
            raise ValueError("Ligação inválida entre passos.")
    alcancados, fila = set(), [inicios[0]["id"]]
    while fila:
        atual = fila.pop()
        if atual in alcancados:
            continue
        alcancados.add(atual)
        fila.extend(e["target"] for e in edges if e["source"] == atual)
    if alcancados != ids:
        raise ValueError("Existem passos desconectados do início do funil.")


def templates_usados(passos: list) -> List[str]:
    """Lista (sem repetição) os nomes de template referenciados, inclusive nas ramificações."""
    nomes: List[str] = []
    for passo in passos or []:
        if isinstance(passo, PassoTemplate) and passo.nome_template not in nomes:
            nomes.append(passo.nome_template)
        elif isinstance(passo, PassoBotoes):
            for botao in passo.botoes:
                nomes.extend(n for n in templates_usados(botao.passos) if n not in nomes)
            nomes.extend(n for n in templates_usados(passo.passos_se_responder_texto) if n not in nomes)
    return nomes
