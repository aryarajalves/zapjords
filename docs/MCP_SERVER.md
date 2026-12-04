# 🧩 Servidor MCP do ZapVoice

O ZapVoice expõe um **servidor MCP** (Model Context Protocol) para que IAs e agentes externos
(Claude Desktop/Code, Cursor, agentes próprios) consultem os dados da empresa e criem alguns
recursos (templates, funis e integrações de webhook).

> Não confundir com **Configurações → MCP → Servidores MCP**, onde o ZapVoice *consome* MCPs de
> outros sistemas (`routers/mcp_servers.py`). Aqui o ZapVoice é o **servidor**.

- **URL:** `https://SEU_DOMINIO/mcp` (mesmo domínio da API, sem o `/api`)
- **Transporte:** Streamable HTTP, sem estado (`stateless`), respostas em JSON
- **Autenticação:** `Authorization: Bearer zv_live_...` (somente chave MCP)
- **Código:** `backend/services/mcp_servidor/` (ferramentas em `ferramentas/`)

---

## 🔐 Segurança

| Regra | Como funciona |
|---|---|
| Só chave de API | Toda requisição em `/mcp` (inclusive `initialize` e `tools/list`) é autenticada antes de chegar ao SDK. JWT de usuário não é aceito. |
| Chave MCP ≠ chave REST | Chaves com escopos são **exclusivas do MCP** (a API REST as recusa com 403). Chaves antigas, sem escopos, continuam na API REST e não acessam o MCP. |
| Escopos | Cada ferramenta exige um escopo. Sem o escopo, a chamada retorna erro e é registrada no log de uso. |
| Empresa (client_id) | Vem sempre da chave. Nenhuma ferramenta aceita `client_id` do chamador. O dono da chave precisa continuar com acesso à empresa. |
| Validade e revogação | Chaves expiradas → 401. Revogação é lógica (`is_active=false`, `revoked_at`), preservando o histórico. |
| Permissões do usuário | As ferramentas reaproveitam os mesmos endpoints/serviços da API, com as mesmas checagens de plano/recurso (`require_feature`, `require_premium`). |
| Sem envio a contatos | Nenhuma ferramenta envia template, dispara funil ou faz disparo em massa. Gestão de usuários, convites, auth, clientes, backup e configurações não são expostos. |
| Auditoria | Cada chamada grava em `api_key_usage_logs`: chave, ferramenta, sucesso/erro, IP, duração. `last_used_at` da chave é atualizado. |
| Mídias só por link | Arquivos nunca trafegam pelo MCP. Mídias recebidas pelo WhatsApp (`media_id:...`) viram um link assinado (HMAC) do proxy `/api/chat/media/{id}`, válido só para aquela mídia e empresa e por tempo limitado; nenhuma chave ou JWT vai na URL. Links já públicos (S3/CDN) são devolvidos como estão. |
| Erros | Erros internos são mascarados ("Erro interno ao executar a ferramenta"); erros de validação/negócio retornam a mensagem original. |

## ⏱️ Limites

| Variável | Padrão | Descrição |
|---|---|---|
| `MCP_ENABLED` | `true` | Liga/desliga o endpoint `/mcp` (desligado → 404). |
| `MCP_RATE_LIMIT_READ` | `120/minute` | Chamadas de ferramentas de leitura **por chave**. |
| `MCP_RATE_LIMIT_WRITE` | `20/minute` | Chamadas de ferramentas de criação **por chave**. |
| `MCP_RATE_LIMIT_ENABLED` | `true` | Liga/desliga o rate limit por chave do MCP. |
| `MCP_RATE_LIMIT_STORAGE_URI` | `memory://` | Contadores por réplica. Para compartilhar entre réplicas use `redis://host:6379` (exige o pacote `redis`). |
| `MCP_EXPORT_MAX_ROWS` | `5000` | Máximo de linhas da ferramenta `exportar_contatos`. |
| `MCP_MEDIA_LINK_TTL_MINUTES` | `60` | Validade (minutos, máx. 1440) dos links assinados de mídia do WhatsApp. |

Paginação: todas as listagens têm `limite` máximo (em geral 100; mensagens de conversa até 200).
O rate limit global do SlowAPI da API também passou a contar **por chave** (hash) quando o token é `zv_live_...`.

## 🏷️ Escopos

| Escopo | Grupo | Tipo | Descrição |
|---|---|---|---|
| `conversas:ler` | Conversas | leitura ⚠️ sensível | Conversas e mensagens do chat (dados pessoais — LGPD). |
| `contatos:ler` | Contatos | leitura | Listar, exportar e consultar contatos por telefone. |
| `bloqueados:ler` | Contatos | leitura | Listar contatos bloqueados. |
| `templates:ler` | Templates | leitura | Listar templates do WhatsApp. |
| `templates:criar` | Templates | escrita | Criar templates e enviar para aprovação na Meta. |
| `disparos:ler` | Disparos | leitura | Disparos, mensagens, falhas e histórico completo. |
| `funis:ler` | Funis | leitura | Listar e ver funis com resumo dos passos. |
| `funis:criar` | Funis | escrita | Criar funis a partir de uma lista simples de passos. |
| `webhooks:ler` | Webhooks | leitura | Integrações de webhook, histórico e disparos. |
| `webhooks:criar` | Webhooks | escrita | Criar integrações de webhook (sem regras de envio). |
| `financeiro:ler` | Financeiro | leitura | Custos da Meta, resumo de disparos e vendas por produto. |
| `waba:ler` | WhatsApp (WABA) | leitura | Status de pagamento, histórico e saúde do número. |
| `crm:ler` | CRM | leitura | Funis de venda, etapas, negócios e produtos. |

## 🛠️ Ferramentas (34)

| Ferramenta | Escopo | Parâmetros principais | O que faz |
|---|---|---|---|
| `listar_conversas` | conversas:ler | status, busca, etiqueta, somente_nao_lidas, somente_janela_aberta, data_inicio, data_fim, pagina, limite | Lista conversas do chat com filtros. |
| `ver_conversa` | conversas:ler | conversa_id, limite_mensagens, antes_do_id | Detalhes da conversa + mensagens recentes (mensagens com mídia trazem `link_midia`). |
| `buscar_mensagens` | conversas:ler | conversa_id, texto, data, limite | Busca mensagens por texto ou data (com `link_midia`). |
| `listar_midias_conversa` | conversas:ler | conversa_id, tipo (media/docs/links), pagina, limite | Fotos, vídeos, áudios, documentos ou links da conversa, cada um com o link para baixar. |
| `listar_contatos` | contatos:ler | busca, etiquetas, modo_etiquetas, excluir_etiquetas, produto, tipo_evento, data_inicio, data_fim, situacao_bloqueio, ddi, ddd, pular, limite | Lista contatos (aba Contatos). |
| `exportar_contatos` | contatos:ler | mesmos filtros | CSV (`;`) como texto, limitado por `MCP_EXPORT_MAX_ROWS`. |
| `consultar_contato_por_telefone` | contatos:ler | telefone | Dados, etiquetas, bloqueio, repouso e janela de 24h. |
| `listar_bloqueados` | bloqueados:ler | busca, motivo, pagina, limite | Contatos bloqueados. |
| `listar_templates` | templates:ler | busca, status, incluir_arquivados, pagina, limite | Templates com corpo, cabeçalho (link da mídia) e botões. |
| `criar_template` | templates:criar | nome, corpo, categoria, idioma, tipo_cabecalho, texto_cabecalho, link_midia_cabecalho, rodape, botoes | Cria e envia para aprovação na Meta. |
| `listar_disparos` | disparos:ler | status, nome_funil, tipo, data_inicio, data_fim, incluir_webhooks, pular, limite | Disparos/agendamentos (sem listas de contatos). |
| `ver_disparo` | disparos:ler | disparo_id | Detalhes e estatísticas reconciliadas. |
| `mensagens_disparo` | disparos:ler | disparo_id, status, telefone, pular, limite | Mensagens do disparo com status de entrega. |
| `listar_falhas_disparo` | disparos:ler | disparo_id, pagina, limite | Falhas com telefone, motivo e horário. |
| `historico_disparo_completo` | disparos:ler | disparo_id | Dados, template (corpo, cabeçalho com link, botões), parâmetros do envio, funil, estatísticas e top motivos de falha. |
| `listar_funis` | funis:ler | arquivados, pular, limite | Funis com gatilhos e quantidade de passos. |
| `ver_funil` | funis:ler | funil_id, incluir_grafo_bruto | Resumo legível de cada passo e suas saídas. |
| `criar_funil_simplificado` | funis:criar | nome, passos, descricao, etiqueta | Converte lista de passos em grafo do construtor visual (sem gatilhos). |
| `listar_webhooks` | webhooks:ler | pular, limite | Integrações com URL pública. |
| `ver_webhook` | webhooks:ler | webhook_id | Integração com regras e URL pública. |
| `historico_webhook` | webhooks:ler | webhook_id, busca, status, tipo_evento, data, entrega, pular, limite | Payloads recebidos. |
| `disparos_webhook` | webhooks:ler | webhook_id, status, busca, tipo_evento, data_inicio, data_fim, pular, limite | Disparos gerados pela integração. |
| `criar_webhook` | webhooks:criar | nome, plataforma, slug | Cria integração (sem regras) e devolve a URL pública. |
| `custos_meta` | financeiro:ler | mes | Custos da Meta por categoria. |
| `resumo_disparos` | financeiro:ler | periodo, origem, mes | Quantidade e custo dos disparos. |
| `vendas_por_produto` | financeiro:ler | periodo, status, plataforma, produto, etiqueta, data_inicio, data_fim | Vendas recebidas por webhook. |
| `status_pagamento_waba` | waba:ler | — | Status atual da forma de pagamento. |
| `historico_pagamento_waba` | waba:ler | pular, limite | Histórico das verificações de pagamento. |
| `saude_waba` | waba:ler | — | Qualidade, limite de mensagens, nome/verificação e envios do dia. |
| `listar_funis_venda_crm` | crm:ler | — | Pipelines do CRM. |
| `listar_etapas_crm` | crm:ler | funil_venda_id | Etapas de um pipeline. |
| `listar_negocios_crm` | crm:ler | funil_venda_id, negocios_por_etapa | Quadro com negócios, valores e totais. |
| `buscar_negocio_por_telefone` | crm:ler | telefone, funil_venda_id | Negócio do contato. |
| `listar_produtos_crm` | crm:ler | incluir_inativos | Catálogo de produtos. |

### Funil simplificado (`criar_funil_simplificado`)

`passos` é uma lista. Tipos aceitos:

```json
[
  {"tipo": "mensagem", "texto": "Olá {{nome}}!"},
  {"tipo": "espera", "quantidade": 2, "unidade": "hours"},
  {"tipo": "template", "nome_template": "boas_vindas", "idioma": "pt_BR"},
  {"tipo": "midia", "url": "https://.../video.mp4", "tipo_midia": "video", "legenda": "Veja"},
  {"tipo": "botoes", "texto": "Quer saber mais?",
   "botoes": [
     {"texto": "Sim", "passos": [{"tipo": "mensagem", "texto": "Ótimo!"}]},
     {"texto": "Não", "passos": []}
   ],
   "passos_se_responder_texto": [{"tipo": "mensagem", "texto": "Use os botões 🙂"}]}
]
```

Regras: `botoes` precisa ser o último passo da sua lista; até 3 botões de até 20 caracteres, sem
textos repetidos; até 100 nós e 5 níveis de botões aninhados; mídia só com URL `http(s)`.
Templates citados que não estão no cache local geram um aviso na resposta.

## ⚙️ Configuração em clientes MCP

1. Em **Configurações → MCP → Acesso via MCP (ZapVoice como servidor)**, crie uma chave com os escopos necessários e copie (ela aparece uma única vez).
2. Configure o cliente:

```json
{
  "mcpServers": {
    "zapvoice": {
      "type": "http",
      "url": "https://SEU_DOMINIO/mcp",
      "headers": {
        "Authorization": "Bearer zv_live_SUA_CHAVE_AQUI"
      }
    }
  }
}
```

Claude Code (linha de comando):

```bash
claude mcp add --transport http zapvoice https://SEU_DOMINIO/mcp --header "Authorization: Bearer zv_live_SUA_CHAVE_AQUI"
```

## 🌐 Endpoints REST de gestão das chaves (usados pelo painel, JWT)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/api-keys/mcp/scopes` | Catálogo de escopos. |
| GET | `/api/api-keys?kind=mcp\|rest` | Lista chaves (MCP ou REST). |
| POST | `/api/api-keys` | Cria chave (`name`, `scopes`, `expires_in_days` 1–365). |
| POST | `/api/api-keys/{id}/revoke` | Revoga (lógico). `DELETE /api/api-keys/{id}` faz o mesmo. |
| GET | `/api/api-keys/usage?key_id=&limit=` | Log de uso recente (máx. 200). |

## 🚀 Ativação

1. Instalar dependências (`pip install -r backend/requirements.txt`) ou reconstruir as imagens `api`/`worker`.
2. Banco: `alembic upgrade head` (revisão `0010_mcp_api_key_scopes`) — o `auto_migrate` do startup também cria as colunas/tabela.
3. Variáveis opcionais acima no `.env`.
4. Se usar proxy reverso, encaminhar `/mcp` para a API (mesmo destino de `/api`).

## ⚠️ Limitações conhecidas

- A Meta mantém as mídias recebidas por tempo limitado; mídias antigas podem não estar mais disponíveis para download.
- Rate limit em `memory://` é por réplica/processo.
- Ferramentas de criação não configuram gatilhos de funil nem regras de webhook — isso continua no painel.
