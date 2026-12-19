"""
Catálogo de escopos das chaves de API usadas no servidor MCP do ZapVoice.

Cada ferramenta MCP exige exatamente um escopo. A chave só acessa as ferramentas
cujos escopos foram marcados na criação. Escopos de escrita ("criar") usam o
limite de requisições de escrita; os demais usam o limite de leitura.
"""
from typing import Dict, List, Optional

# Estrutura: escopo -> metadados exibidos no frontend e usados na validação.
# Fonte única dos textos do painel (tooltip): nome amigável, detalhe em linguagem simples,
# ferramentas habilitadas (conferidas por teste contra o código) e avisos.
MCP_SCOPES: Dict[str, dict] = {
    "conversas:ler": {
        "grupo": "Conversas",
        "descricao": "Ler conversas e mensagens do chat (dados pessoais sensíveis - LGPD).",
        "sensivel": True,
        "escrita": False,
        "nome": "Ler conversas",
        "detalhe": "Deixa a IA ler as conversas do Chat: lista de conversas, mensagens trocadas, busca por texto/data e links para baixar fotos, vídeos, áudios e documentos recebidos.",
        "ferramentas": ["listar_conversas", "ver_conversa", "buscar_mensagens", "listar_midias_conversa"],
        "avisos": ["Dados pessoais (LGPD): o conteúdo das conversas é sensível. Conceda só a integrações confiáveis e com finalidade definida."],
    },
    "contatos:ler": {
        "grupo": "Contatos",
        "descricao": "Listar, exportar e consultar contatos por telefone.",
        "sensivel": False,
        "escrita": False,
        "nome": "Ler contatos",
        "detalhe": "Deixa a IA consultar a aba Contatos: listar com filtros (etiquetas, produto, datas, DDD), exportar em CSV e ver um contato pelo telefone (etiquetas, bloqueio, repouso e janela de 24h).",
        "ferramentas": ["listar_contatos", "exportar_contatos", "consultar_contato_por_telefone"],
        "avisos": ["A exportação traz dados pessoais dos contatos (nome, telefone, e-mail)."],
    },
    "bloqueados:ler": {
        "grupo": "Contatos",
        "descricao": "Listar contatos bloqueados.",
        "sensivel": False,
        "escrita": False,
        "nome": "Ler bloqueados",
        "detalhe": "Deixa a IA ver a lista de contatos bloqueados e o motivo do bloqueio.",
        "ferramentas": ["listar_bloqueados"],
        "avisos": [],
    },
    "bloqueados:escrever": {
        "grupo": "Contatos",
        "descricao": "Bloquear e desbloquear contatos na aba Contatos Bloqueados.",
        "sensivel": False,
        "escrita": True,
        "nome": "Bloquear / desbloquear contatos",
        "detalhe": "Deixa a IA enviar um contato para a aba Contatos Bloqueados (telefone e/ou e-mail, nome e motivo) ou removê-lo do bloqueio/repouso pelo telefone.",
        "ferramentas": ["bloquear_contato", "desbloquear_contato"],
        "avisos": ["Contatos bloqueados deixam de receber disparos automáticos na empresa da chave (e no mesmo projeto, quando houver)."],
    },
    "templates:ler": {
        "grupo": "Templates",
        "descricao": "Listar templates do WhatsApp.",
        "sensivel": False,
        "escrita": False,
        "nome": "Ler templates",
        "detalhe": "Deixa a IA ver os templates do WhatsApp: corpo, cabeçalho (com link da mídia), botões, categoria e status de aprovação.",
        "ferramentas": ["listar_templates"],
        "avisos": [],
    },
    "templates:criar": {
        "grupo": "Templates",
        "descricao": "Criar templates e enviá-los para aprovação na Meta.",
        "sensivel": False,
        "escrita": True,
        "nome": "Criar templates",
        "detalhe": "Deixa a IA criar templates novos (texto, cabeçalho, rodapé e botões).",
        "ferramentas": ["criar_template"],
        "avisos": ["Cada template criado é enviado na hora para aprovação da Meta. Não envia mensagens para contatos."],
    },
    "disparos:ler": {
        "grupo": "Disparos",
        "descricao": "Ver disparos, mensagens, falhas e histórico completo.",
        "sensivel": False,
        "escrita": False,
        "nome": "Ler disparos",
        "detalhe": "Deixa a IA acompanhar os disparos: lista, detalhes e estatísticas, mensagens com status de entrega, falhas com motivo, histórico completo e os rascunhos de disparo criados via MCP.",
        "ferramentas": ["listar_disparos", "ver_disparo", "mensagens_disparo", "listar_falhas_disparo", "historico_disparo_completo", "listar_rascunhos_disparo"],
        "avisos": [],
    },
    "disparos:criar": {
        "grupo": "Disparos",
        "descricao": "Preparar disparos em massa de template (gera custo). Cada disparo exige aprovação no ZapVoice, salvo se a confirmação automática estiver ligada na chave.",
        "sensivel": False,
        "escrita": True,
        "custo": True,
        "nome": "Criar disparos em massa",
        "detalhe": "Deixa a IA preparar disparos em massa de template para uma lista de telefones ou por etiquetas. A IA recebe uma prévia (contatos, excluídos, custo estimado e exemplos), mas o disparo fica como rascunho até ser aprovado.",
        "ferramentas": ["preparar_disparo", "confirmar_disparo", "cancelar_disparo"],
        "avisos": ["Envio real para contatos e custo na Meta depois de aprovado.", "Padrão: cada disparo precisa da sua aprovação na aba Aprovações.", "Opção B: com a confirmação automática ligada na chave, a IA confirma sozinha dentro dos tetos de contatos."],
    },
    "funis:ler": {
        "grupo": "Funis",
        "descricao": "Listar e ver funis com resumo dos passos.",
        "sensivel": False,
        "escrita": False,
        "nome": "Ler funis",
        "detalhe": "Deixa a IA ver os funis: gatilhos, quantidade de passos e um resumo legível de cada passo.",
        "ferramentas": ["listar_funis", "ver_funil"],
        "avisos": [],
    },
    "funis:criar": {
        "grupo": "Funis",
        "descricao": "Criar funis a partir de uma lista simples de passos.",
        "sensivel": False,
        "escrita": True,
        "nome": "Criar funis",
        "detalhe": "Deixa a IA criar funis novos a partir de uma lista simples de passos (mensagens, esperas, templates, mídias e botões).",
        "ferramentas": ["criar_funil_simplificado"],
        "avisos": ["O funil é criado sem gatilhos: ele só roda depois que você configurar o gatilho no painel."],
    },
    "funis:disparar": {
        "grupo": "Funis",
        "descricao": "Disparar um funil existente para um contato específico pelo telefone.",
        "sensivel": False,
        "escrita": True,
        "custo": True,
        "nome": "Disparar funis",
        "detalhe": "Deixa a IA iniciar imediatamente a execução de um funil existente para um contato (telefone), respeitando bloqueios e evitando execução duplicada por padrão.",
        "ferramentas": ["disparar_funil"],
        "avisos": ["Envia mensagens reais para o contato informado no WhatsApp e pode gerar custo na Meta caso o funil use templates."],
    },
    "webhooks:ler": {
        "grupo": "Webhooks",
        "descricao": "Ver integrações de webhook, histórico e disparos.",
        "sensivel": False,
        "escrita": False,
        "nome": "Ler webhooks",
        "detalhe": "Deixa a IA ver as integrações de webhook: URL pública, regras, payloads recebidos e disparos gerados.",
        "ferramentas": ["listar_webhooks", "ver_webhook", "historico_webhook", "disparos_webhook"],
        "avisos": ["Os payloads recebidos podem conter dados pessoais de compradores/leads."],
    },
    "webhooks:criar": {
        "grupo": "Webhooks",
        "descricao": "Criar integrações de webhook (sem regras de envio).",
        "sensivel": False,
        "escrita": True,
        "nome": "Criar webhooks",
        "detalhe": "Deixa a IA criar integrações de webhook novas e devolve a URL pública para cadastrar na plataforma.",
        "ferramentas": ["criar_webhook"],
        "avisos": ["A integração é criada sem regras de envio: nada é disparado até você configurá-las no painel."],
    },
    "financeiro:ler": {
        "grupo": "Financeiro",
        "descricao": "Custos da Meta, resumo de disparos e vendas por produto.",
        "sensivel": False,
        "escrita": False,
        "nome": "Ler financeiro",
        "detalhe": "Deixa a IA consultar custos da Meta por categoria, quantidade e custo dos disparos e vendas recebidas por produto.",
        "ferramentas": ["custos_meta", "resumo_disparos", "vendas_por_produto"],
        "avisos": [],
    },
    "waba:ler": {
        "grupo": "WhatsApp (WABA)",
        "descricao": "Status de pagamento, histórico e saúde do número.",
        "sensivel": False,
        "escrita": False,
        "nome": "Ler WhatsApp (WABA)",
        "detalhe": "Deixa a IA verificar a conta do WhatsApp Business: status e histórico da forma de pagamento, qualidade do número, limite de mensagens e envios do dia.",
        "ferramentas": ["status_pagamento_waba", "historico_pagamento_waba", "saude_waba"],
        "avisos": [],
    },
    "crm:ler": {
        "grupo": "CRM",
        "descricao": "Ver funis de venda, etapas, negócios e produtos do CRM.",
        "sensivel": False,
        "escrita": False,
        "nome": "Ler CRM",
        "detalhe": "Deixa a IA consultar o CRM: funis de venda, etapas, negócios com valores e o catálogo de produtos.",
        "ferramentas": ["listar_funis_venda_crm", "listar_etapas_crm", "listar_negocios_crm", "buscar_negocio_por_telefone", "listar_produtos_crm"],
        "avisos": [],
    },
    "crm:escrever": {
        "grupo": "CRM",
        "descricao": "Criar ou mover negócios (cards) entre etapas do CRM.",
        "sensivel": False,
        "escrita": True,
        "nome": "Editar CRM (mover/criar negócios)",
        "detalhe": "Deixa a IA mover negócios existentes entre etapas ou criar/atualizar o card de um contato pelo telefone (funil, coluna, produto, valor, motivo de desistência e observações).",
        "ferramentas": ["mover_negocio_etapa_crm", "criar_ou_mover_negocio_crm"],
        "avisos": ["Altera diretamente os cards do CRM da empresa da chave (não apaga registros e não envia mensagens)."],
    },
}

# Validade máxima permitida para uma chave MCP (em dias)
MCP_KEY_MAX_DAYS = 365


def normalizar_escopos(escopos: Optional[List[str]]) -> List[str]:
    """
    Remove duplicados/espaços e valida os escopos informados.
    Lança ValueError se algum escopo não existir no catálogo.
    """
    resultado: List[str] = []
    for escopo in escopos or []:
        valor = str(escopo or "").strip().lower()
        if not valor:
            continue
        if valor not in MCP_SCOPES:
            raise ValueError(f"Escopo desconhecido: '{valor}'")
        if valor not in resultado:
            resultado.append(valor)
    return resultado


def chave_tem_escopo_mcp(escopos: Optional[List[str]]) -> bool:
    """Retorna True se a lista contém ao menos um escopo MCP válido."""
    return any(e in MCP_SCOPES for e in (escopos or []))


def escopo_e_escrita(escopo: str) -> bool:
    """Indica se o escopo é de escrita (usa o limite de escrita do rate limit)."""
    return bool(MCP_SCOPES.get(escopo, {}).get("escrita"))


def listar_catalogo() -> List[dict]:
    """Retorna o catálogo em formato de lista para o frontend."""
    return [{"escopo": nome, **meta} for nome, meta in MCP_SCOPES.items()]
