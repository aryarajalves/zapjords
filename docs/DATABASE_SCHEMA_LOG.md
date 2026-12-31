# 🗄️ Log de Esquema do Banco de Dados (Database Schema Log)

Este arquivo registra a estrutura atual do banco de dados e todas as alterações (migrações) realizadas. Utilize este log para garantir que novos servidores estejam com o banco de dados sincronizado com o código.

## 📌 Estado Atual do Esquema (Snapshot)

### Tabelas Principais:
- **`users`**: Gestão de acesso e permissões.
- **`clients`**: Multi-tenancy (isolamento de dados por cliente).
- **`funnels`**: Definição de fluxos e passos de automação.
- **`webhook_configs`**: Configuração de tokens e delays de webhooks.
- **`webhook_event_mappings`**: Regras de mapeamento entre eventos e templates/funis.
- **`scheduled_triggers`**: Fila de execução de disparos (individuais e bulk).
- **`message_status`**: Tracking de entrega e leitura via Webhooks da Meta.
- **`webhook_history`**: Log de payloads brutos recebidos.
- **`webhook_leads`**: Visão consolidada de contatos capturados via integração.
- **`recurring_triggers`**: Agendamentos recorrentes (Semanais/Mensais).
- **`global_variables`**: Variáveis globais reutilizáveis em funis.
- **`app_config`**: Configurações dinâmicas (WhatsApp/Chatwoot tokens).
- **`blocked_contacts`**: Whitelist/Blacklist de contatos.
- **`contact_windows`**: Cache de janelas de 24h para envio de mensagens grátis.
- **`resting_contacts`**: Contatos em repouso por 24 horas para reaquecimento.
- **`contact_import_history`**: Histórico e status de importações de contatos em segundo plano.
- **`sales_pipelines`**: Pipelines de vendas por produto no Kanban de Vendas.
- **`sales_pipeline_stages`**: Estágios / colunas customizadas de cada pipeline de produto.
- **`sales_deals`**: Cards e oportunidades de venda com status, valor e contato.
- **`email_configs`**: Configurações de provedores de e-mail marketing (Brevo, SES, Resend, SMTP).
- **`email_templates`**: Modelos de e-mail marketing e newsletters com blocos visuais.
- **`email_dispatches`**: Disparos em massa e newsletters com contadores de envio, aberturas, cliques e dados analíticos.
- **`email_funnels`**: Funis automáticos de e-mail marketing (boas-vindas, nutrição, gatilhos por tag).
- **`mcp_servers`**: Servidores MCP externos (Streamable HTTP) cadastrados por cliente para execução de ferramentas em automações.
- **`mcp_dispatch_drafts`**: Rascunhos de disparo em massa preparados via MCP (prévia, público, custo estimado), aguardando aprovação humana ou confirmação automática da chave.
- **`api_key_usage_logs`**: Registro de uso das chaves MCP (ferramenta chamada, sucesso/erro, IP, duração) para auditoria.
- **`mcp_presets`**: Presets (combos) salvos de ações MCP externas para execução rápida pelo Chat.
- **`task_board_columns`**: Colunas do Quadro de Tarefas (Trello compartilhado) por cliente.
- **`task_board_cards`**: Cards do Quadro de Tarefas com estimativa de tempo, prazo, cronômetro ao vivo, checklist, etiquetas e anexos.
- **`task_board_comments`**: Comentários dos cards do Quadro de Tarefas.
- **`task_board_tools`**: Ferramentas cadastradas pelo cliente para categorizar tarefas no Quadro de Tarefas.
- **`chat_auto_tag_rules`**: Regras automáticas de etiquetagem (conversa/contato) e atribuição de atendente por mensagem recebida no Chat.
- **`label_unification_backups`**: Cópia do valor anterior das etiquetas (contato/conversa/cadastro) alteradas pela junção automática no cadastro único de etiquetas.
- **`label_folders`**: Pastas para organizar etiquetas (um nível só), por cliente.
- **`label_folder_items`**: Etiqueta (`chat_labels`) dentro de uma pasta; uma etiqueta pode estar em várias pastas.
- **`email_funnel_executions`**: Histórico e execução passo a passo dos leads nos funis de e-mail.
- **`system_health_audits`**: Histórico de auditorias de plataforma (profiler SQL, saúde de integrações, varredura dinâmica de telas/botões e problemas detectados).

---

## 🕒 Histórico de Migrações (Últimas Alterações)

| Data | Alteração | Tabela | Colunas Adicionadas | Script de Migração |
| 29/12/2026 | Template e assunto alternativos de E-mail Marketing no fallback de conta existente MCP | `webhook_event_mappings` | `webhook_event_mappings.mcp_fallback_email_template_id` (`INTEGER NULL`, FK `email_templates.id` `ON DELETE SET NULL`), `webhook_event_mappings.mcp_fallback_email_subject` (`VARCHAR NULL`) | `backend/scripts/database/add_webhook_mapping_mcp_fallback_email_columns.py` (também aplicado pelo `auto_migrate` no startup) |
| 28/12/2026 | Encaminhamento de webhooks de vendas (JSON bruto) para o LucroAds por gatilho | `webhook_event_mappings` | `webhook_event_mappings.lucroads_active` (`BOOLEAN DEFAULT FALSE NOT NULL`) | `backend/scripts/database/add_webhook_mapping_lucroads_column.py` (também aplicado pelo `auto_migrate` no startup) |
| 16/12/2026 | Suporte a Teste A/B de Templates e Proteção Utilidade -> Marketing em Gatilhos de Webhook | `webhook_event_mappings` | `webhook_event_mappings.ab_test_config` (`JSONB`/`JSON NULL`), `webhook_event_mappings.abort_on_utility_to_marketing` (`BOOLEAN DEFAULT TRUE NOT NULL`) | `backend/scripts/database/add_webhook_mapping_ab_test_columns.py` (também aplicado pelo `auto_migrate` no startup) |
| 16/12/2026 | Suporte a Teste A/B e Proteção Utilidade -> Marketing em Disparos Recorrentes | `recurring_triggers` | `recurring_triggers.ab_test_config` (`JSONB`/`JSON NULL`), `recurring_triggers.abort_on_utility_to_marketing` (`BOOLEAN DEFAULT TRUE NOT NULL`) | `backend/scripts/database/add_recurring_ab_test_columns.py` (também aplicado pelo `auto_migrate` no startup) |
| 15/12/2026 | Suporte a Teste A/B com Failover Automático em Disparos em Massa | `scheduled_triggers`, `message_status` | `scheduled_triggers.ab_test_config` (`JSONB`/`JSON NULL`), `message_status.ab_variant` (`VARCHAR(16) NULL`, indexado) e índice composto `ix_message_status_trigger_variant` em `(trigger_id, ab_variant)` | `backend/scripts/database/add_ab_test_columns.py` (também aplicado pelo `auto_migrate` no startup) |
| 12/12/2026 | Criação do histórico de Auditoria de Plataforma (Profiler SQL, Integrações e UI Audit) | `system_health_audits` | Tabela completa (`id`, `trigger_type`, `status`, `triggered_by_user_id`, `duration_ms`, `error_count`, `warning_count`, `avg_db_query_ms`, `max_db_query_ms`, `total_sql_queries`, `issues_json`, `perf_metrics_json`, `created_at`) e índice composto `ix_system_health_audits_created_id` | `backend/scripts/database/add_system_health_audits_table.py` (também aplicado pelo `auto_migrate` no startup) |
| 10/12/2026 | Cadastro de ferramentas no Quadro de Tarefas e vínculo 1:N por tarefa | `task_board_tools`, `task_board_cards` | Tabela `task_board_tools` (`id`, `client_id` FK CASCADE, `name`, `color`, `created_at`, `updated_at`) e índice `ix_task_board_tools_client_name`; colunas `task_board_cards.tool_id` (`INTEGER` FK SET NULL, indexado), `task_board_cards.tool_name` (`VARCHAR(80) NULL`), `task_board_cards.tool_color` (`VARCHAR(30) NULL`) | `backend/scripts/database/add_task_board_tools.py` (também aplicado pelo `auto_migrate` no startup) |
| 04/12/2026 | Servidor MCP do ZapVoice: escopos, validade, último uso e revogação nas chaves de API + log de uso | `api_keys`, `api_key_usage_logs` | `api_keys.scopes` (`JSON NULL`), `api_keys.expires_at` (`TIMESTAMP WITH TIME ZONE NULL`), `api_keys.last_used_at` (`TIMESTAMP WITH TIME ZONE NULL`), `api_keys.revoked_at` (`TIMESTAMP WITH TIME ZONE NULL`); tabela `api_key_usage_logs` (`id`, `api_key_id` FK CASCADE, `client_id` FK CASCADE, `tool`, `success`, `error`, `ip`, `duration_ms`, `created_at`) e índices `ix_api_key_usage_logs_key_created`, `ix_api_key_usage_logs_client_created` | `backend/alembic_migrations/versions/0010_add_mcp_api_key_scopes.py` (também aplicado pelo `auto_migrate` no startup) |
| 04/12/2026 | Disparo em massa via MCP: rascunhos com aprovação humana e confirmação automática opcional por chave | `api_keys`, `mcp_dispatch_drafts` | `api_keys.dispatch_auto_confirm` (`BOOLEAN DEFAULT FALSE NOT NULL`), `api_keys.dispatch_max_contacts` (`INTEGER NULL`), `api_keys.dispatch_daily_max_contacts` (`INTEGER NULL`); tabela `mcp_dispatch_drafts` (`id`, `client_id` FK CASCADE, `api_key_id` FK SET NULL, `status`, `template_name`, `template_language`, `template_category`, `components`, `audience`, `contacts`, `total_contacts`, `excluded`, `estimated_cost`, `cost_per_unit`, `preview`, `schedule_at`, `delay_seconds`, `concurrency_limit`, `confirmation_hash`, `expires_at`, `created_at`, `decided_at`, `decided_via`, `decided_by_user_id` FK SET NULL, `decision_note`, `trigger_id` FK SET NULL) e índice `ix_mcp_dispatch_drafts_client_status` | `backend/alembic_migrations/versions/0011_add_mcp_dispatch_drafts.py` (também aplicado pelo `auto_migrate` no startup) |
| 04/12/2026 | Edição de chave MCP pelo painel com auditoria (quem alterou e o que mudou) | `api_key_usage_logs` | `api_key_usage_logs.detail` (`TEXT NULL`) | `backend/alembic_migrations/versions/0012_add_api_key_usage_detail.py` (também aplicado pelo `auto_migrate` no startup) |
| 03/12/2026 | Colunas de fila de retentativa automática da Meta (3x a cada 3 min) | `message_status` | `retry_count` (`INTEGER DEFAULT 0 NOT NULL`), `max_retries` (`INTEGER DEFAULT 3 NOT NULL`), `next_retry_at` (`TIMESTAMP WITH TIME ZONE NULL`), índice `ix_message_status_retry_queue` | `backend/scripts/2026_12_03_add_message_retry_columns.py` |
| 02/12/2026 | Regras automáticas de etiquetagem e atribuição por mensagem recebida no Chat | `chat_auto_tag_rules` | Tabela completa (`id`, `client_id`, `name`, `keywords`, `match_type`, `trigger_scope`, `conversation_labels`, `contact_tags`, `assign_user_id`, `assign_only_if_unassigned`, `is_active`, `triggered_count`, `created_by_id`, `created_at`, `updated_at`) e índice `ix_chat_auto_tag_rules_client_active` | `backend/scripts/database/add_chat_auto_tag_rules_table.py` |
| 02/12/2026 | Criação do Quadro de Tarefas (Trello compartilhado) com colunas, cards, cronômetro e comentários | `task_board_columns`, `task_board_cards`, `task_board_comments` | Tabelas completas (`task_board_columns`, `task_board_cards`, `task_board_comments`) e índices por `client_id` / `column_id` / `card_id` | `backend/scripts/database/add_task_board_tables.py` |
| 02/12/2026 | Toggles visuais e funcionais de geração automática de convite em templates de E-mail | `email_templates` | `auto_create_invite` (`BOOLEAN DEFAULT TRUE`), `bussola_auto_create_invite` (`BOOLEAN DEFAULT TRUE`) | `backend/scripts/database/add_email_template_invite_toggles.py` |
| 02/12/2026 | Suporte a Presets (Combos) de Ações MCP para execução rápida pelo Chat | `mcp_presets` | Tabela `mcp_presets` (`id`, `client_id`, `name`, `description`, `mcp_actions`, `default_delivery_mode`, `template_name`, `template_language`, `template_variables`, `free_message_template`, `save_private_note`, `is_active`, `created_by_user_id`, `created_at`, `updated_at`) | `backend/scripts/database/add_mcp_presets_table.py` |
| 01/12/2026 | Suporte a Cliente MCP Externo (Streamable HTTP) e ações MCP em mapeamentos de webhook | `mcp_servers`, `webhook_event_mappings` | Tabela `mcp_servers` (`id`, `client_id`, `name`, `url`, `auth_type`, `auth_header`, `auth_token_encrypted`, `timeout_seconds`, `is_active`, `cached_tools`, `last_synced_at`, `last_error`, `created_at`, `updated_at`) e coluna `webhook_event_mappings.mcp_actions` (`JSONB`/`JSON`) | `backend/scripts/database/add_mcp_client_tables.py` |
| 30/11/2026 | Índices compostos secundários de performance para paginação e ordenação determinística (Fase 3) | `scheduled_triggers`, `webhook_leads`, `webhook_events`, `sales_deals`, `sales_deal_activities`, `contact_import_history`, `uploaded_medias`, `ai_usage_logs` | 15 índices compostos criados/validados (`ix_scheduled_triggers_client_parent_created`, `ix_scheduled_triggers_client_integ_created`, `ix_scheduled_triggers_client_pinned_created`, `ix_scheduled_triggers_client_folder_created`, `ix_webhook_leads_client_updated_id`, `ix_webhook_leads_project_updated_id`, `ix_webhook_leads_client_created`, `ix_webhook_events_webhook_created_id`, `ix_sales_deals_client_stage_updated_id`, `ix_sales_deal_activities_client_deal_created_id`, `ix_contact_import_history_client_created_id`, `ix_contact_import_history_project_created_id`, `ix_uploaded_medias_client_created_id`, `ix_uploaded_medias_client_type_created_id`, `ix_ai_usage_logs_client_created_id`) | `backend/scripts/database/add_pagination_phase3_indexes.py` |
| 30/11/2026 | Índices compostos e individuais de performance para paginação (Fase 1) e remoção de `__table_args__` duplicado em `MessageStatus` | `chat_conversations`, `message_status`, `hot_leads`, `sales_deals`, `email_dispatches`, `email_inbounds`, `email_funnel_executions`, `instagram_logs`, `app_config`, `blocked_contacts`, `contact_windows`, `resting_contacts` | 28 índices criados/validados (`idx_chat_convo_client_status_time`, `ix_chat_convo_client_pinned_time`, `ix_chat_convo_client_phone`, `ix_message_status_trigger_time_id`, `ix_sales_deals_client_pipeline_stage_created`, `ix_sales_deals_client_status_created`, `ix_email_funnel_exec_status_sched`, etc.) | `backend/scripts/database/add_pagination_performance_indexes.py` |
| 17/11/2026 | Vínculo de Etiqueta da Aba de Contatos por Coluna do Kanban | `sales_pipeline_stages` | `contact_tag_trigger` (VARCHAR(100)) | `backend/scripts/database/add_stage_contact_tag_trigger.py` |
| 17/11/2026 | Configuração de Acessos e Convites (Área de Membros e Bússola) em Disparos em Massa e Recorrentes | `scheduled_triggers`, `recurring_triggers` | `invite_role` (VARCHAR), `invite_duration_hours` (INTEGER), `invite_course_access` (JSONB), `bussola_invite_role` (VARCHAR), `bussola_validity_type` (VARCHAR) | `backend/scripts/database/add_trigger_invite_columns.py` |
| 17/11/2026 | Configuração de Acessos e Convites (Área de Membros e Bússola) por Template de E-mail | `email_templates` | `invite_role` (VARCHAR), `invite_duration_hours` (INTEGER), `invite_course_access` (JSONB), `bussola_invite_role` (VARCHAR), `bussola_validity_type` (VARCHAR), `bussola_custom_api_key` (VARCHAR) | `backend/scripts/database/add_email_template_invite_columns.py` |
| 07/11/2026 | Prompts de IA Personalizáveis por Produto / Contexto | i_prompt_presets | Tabela nova completa (id, client_id, 
ame, product_identifier, prompt_text, is_default, created_at, updated_at) | ackend/add_ai_prompt_presets_table.py |
| 07/11/2026 | Copiloto de Atendimento com IA & Financeiro de Tokens | i_usage_logs | Tabela nova completa (id, client_id, user_id, conversation_id, contact_phone, contact_name, model, prompt_tokens, completion_tokens, 	otal_tokens, cost_usd, cost_brl, question_preview, 
esponse_preview, created_at) | ackend/add_ai_copilot_tables.py |
| 03/11/2026 | Suporte ao @ do Instagram do Contato no Chat e Leads | chat_conversations, webhook_leads | instagram (VARCHAR(100) NULL, INDEXADO) | ackend/scripts/database/add_instagram_to_conversations_and_leads.py |
| 02/11/2026 | Métricas e Analytics de E-mail Marketing (Taxa de Abertura e Cliques) | `email_dispatches` | `total_opened` (INTEGER DEFAULT 0), `total_clicks` (INTEGER DEFAULT 0), `analytics_data` (JSON/JSONB DEFAULT '{}') | `backend/add_email_analytics_columns.py` |
| 31/10/2026 | Suporte a Bloqueio de E-mail na Blacklist (Descadastro Cirúrgico) | `blocked_contacts` | `email` (VARCHAR(255) NULL, INDEXADO), `phone` ajustado para nullable | `backend/scripts/database/add_email_to_blocked_contacts.py` |
| 30/10/2026 | Data de Venda e Linha do Tempo / Histórico de Lead no CRM | `sales_deals`, `sales_deal_activities` | `won_at` (TIMESTAMP WITH TIME ZONE) em `sales_deals`; Tabela nova `sales_deal_activities` (`id`, `deal_id`, `client_id`, `activity_type`, `title`, `description`, `metadata_info`, `created_at`) | `backend/scripts/database/add_deal_won_at_and_activities_table.py` |
| 30/10/2026 | Suporte a Disparo por E-mail Marketing em Gatilhos de Webhook | webhook_event_mappings | email_active (BOOLEAN DEFAULT FALSE), email_template_id (INTEGER, FK), email_funnel_id (INTEGER, FK), email_subject (VARCHAR) | ackend/scripts/add_email_marketing_columns_to_webhook_mappings.py |
| 30/10/2026 | Prazo de Follow-up Individual por Contato no CRM | `sales_deals` | `custom_followup_delay_value` (INTEGER NULL), `custom_followup_delay_unit` (VARCHAR(20) DEFAULT 'hours') | `backend/scripts/database/add_deal_custom_followup_columns.py` |
| 29/10/2026 | Sistema de Funis de E-mail Marketing e Execuções Sequenciais | email_funnels, email_funnel_executions | Tabelas novas completas com gatilhos, passos (email/delay/tag), stop_tags, stop_on_purchase e histórico | ackend/scripts/database/create_email_funnels_tables.py |
| 29/10/2026 | Suporte à API da Brevo no E-mail Marketing Multi-tenant | `email_configs` | `brevo_api_key` (VARCHAR(255)) | `backend/scripts/database/add_brevo_api_key_to_email_configs.py` |
| 29/10/2026 | Controle de Mensagens Não Lidas Independente por Usuário no Chat | `chat_conversations` | `user_read_states` (JSONB / JSON DEFAULT '{}') | `backend/scripts/database/add_user_read_states_column.py` |
| 28/10/2026 | Suporte a Colunas de Follow-up com Prazo e Data de Entrada de Leads | `sales_pipeline_stages`, `sales_deals` | `is_followup` (BOOLEAN DEFAULT FALSE), `followup_delay_value` (INTEGER DEFAULT 3), `followup_delay_unit` (VARCHAR(20) DEFAULT 'hours') em `sales_pipeline_stages`; `stage_entered_at` (TIMESTAMP WITH TIME ZONE) em `sales_deals` | `backend/scripts/database/add_stage_followup_columns.py` |
| 27/10/2026 | Suporte à Sequência de Follow-up em Disparos em Massa | `scheduled_triggers` | `followup_step_number` (INTEGER), `stop_tags` (JSONB / JSON), `schedule_type` (VARCHAR), `relative_delay_hours` (INTEGER) | `backend/scripts/database/add_followup_trigger_columns.py` |
| 27/10/2026 | Suporte a Etiquetas no Contato em Disparos em Massa e Recorrentes | `scheduled_triggers`, `recurring_triggers` | `contact_labels` (JSONB / JSON DEFAULT '[]') | `backend/scripts/database/add_contact_labels_columns.py` |
| 27/10/2026 | Avanço Automático de Leads para Próximo Pipeline e Etapa | `sales_pipeline_stages` | `forward_to_pipeline_id` (INTEGER, FK), `forward_to_stage_id` (INTEGER, FK) | `backend/scripts/database/add_pipeline_forward_columns.py` |
| 23/10/2026 | Catálogo de Produtos do CRM e Vínculo com Desconto em Deals | `crm_products`, `sales_deals` | Tabela `crm_products` criada (`name`, `price`, `description`, `is_active`) e colunas `product_id`, `product_name`, `original_value` adicionadas em `sales_deals` | `backend/add_crm_products_table.py` |
| 23/10/2026 | Suporte a ON DELETE CASCADE em FKs de Usuário e Limpeza em Lote | `user_clients`, `password_reset_tokens`, `api_keys` | Constraints atualizadas com ON DELETE CASCADE e cascade/passive_deletes no ORM | `backend/add_cascade_to_user_clients.py` |
| 23/10/2026 | Estágios Padrão do Kanban de Vendas (Prospect, Lead, Oportunidade, Venda, Desistencia) | sales_pipeline_stages | Padronização das 5 colunas com reordenação e migração de deals existentes | backend/scripts/database/update_kanban_default_stages.py |
| 23/10/2026 | Tabelas de Configuração de Alertas e Picos de Infraestrutura & Servidor | infrastructure_alert_configs, infrastructure_peak_logs | Tabelas novas completas com limites de pool/RAM/CPU, webhook_url, cooldown e histórico de picos horários | ackend/scripts/database/create_infrastructure_tables.py |
| 22/10/2026 | WhatsApp / Telefone do Usuário na Gestão de Usuários | users | phone (VARCHAR(50), indexado) | ackend/scripts/database/add_phone_to_users.py |
| 22/10/2026 | Canal de Origem no Contato do CRM (Kanban de Vendas) | sales_deals | channel (VARCHAR(100), indexado) | ackend/scripts/database/add_channel_to_sales_deals.py |
| 08/10/2026 | Criação das Tabelas do Kanban de Vendas / CRM Multi-Produto | `sales_pipelines`, `sales_pipeline_stages`, `sales_deals` | Tabelas novas completas com relacionamentos, índices e chaves estrangeiras | `backend/scripts/database/create_sales_kanban_tables.py` |
| 08/10/2026 | Filtro de Público Alvo por Interação e Data de Criação em Disparos Recorrentes | `recurring_triggers` | `interaction_filter_days` (INTEGER), `created_filter_days` (INTEGER) | `backend/scripts/database/add_recurring_audience_filters.py` |
| 01/10/2026 | Criação Automática de Acesso/Convite na Plataforma | `webhook_event_mappings` | `auto_create_invite` (BOOLEAN), `invite_role` (VARCHAR), `invite_duration_hours` (INTEGER), `invite_course_access` (JSONB) | `backend/scripts/database/add_platform_invite_columns.py` |
| 28/09/2026 | Filtro de Avaliação / Estrelas nos Gatilhos de Webhook | `webhook_event_mappings` | `feedback_filter` (VARCHAR) | `backend/scripts/database/add_feedback_filter_column.py` |
| 22/09/2026 | Confirmação de Leitura e Status em Mensagens do Chat | `chat_messages` | `status` (VARCHAR, indexado) | `backend/scripts/add_status_column_to_chat_messages.py` |
| 11/09/2026 | Prazo Limite de Envio e Fallback 24h | `scheduled_triggers` | `max_dispatch_time` | `backend/scripts/database/add_max_dispatch_time_column.py` |
| 09/09/2026 | Etiquetas de Exclusão Dinâmica e Base de Exclusão | `scheduled_triggers`, `recurring_triggers` | `exclusion_tags`, `exclusion_tag_mode`, `exclusion_list` (em `scheduled_triggers`) e `exclusion_tags`, `exclusion_tag_mode` (em `recurring_triggers`) | `backend/scripts/add_exclusion_tags_columns.py` |
| 26/08/2026 | Índice de Performance em Mensagens Favoritas | `chat_messages` | Índice composto `idx_chat_messages_starred` em `(conversation_id, is_starred, timestamp DESC)` | `backend/add_starred_messages_index.py` |
| 26/08/2026 | Fixar e Favoritar Mensagens de Chat | `chat_conversations`, `chat_messages` | `pinned_message_id` em `chat_conversations`, `is_starred` em `chat_messages` | `backend/add_chat_message_pin_and_star.py` |
| 24/08/2026 | Validação de E-mail via Brevo no Cadastro | `email_verification_codes` | Tabela nova completa (`id`, `email`, `code`, `token`, `created_at`, `expires_at`, `is_used`, `attempts`) | `backend/scripts/database/create_email_verification_codes_table.py` |
| 14/08/2026 | Monitoramento de Falha de Pagamento WABA | `waba_payment_checks` | Tabela nova completa (`client_id`, `checked_at`, `status`, `check_type`, `account_review_status`, `currency`, `payment_method_status`, `credit_line_status`, `has_error`, `details`, `raw_data`) | `backend/scripts/add_waba_payment_checks_table.py` |
| 14/08/2026 | Gatilho por Palavra-Chave & Limite de Frequência | `funnels` | `trigger_match_type`, `trigger_limit_type`, `is_trigger_active` | `backend/scripts/add_funnel_keyword_trigger_columns.py` |
| 12/08/2026 | Índice Composto de Resultados de Importação | `import_row_results` | Índice composto `idx_import_row_results_import_status` em `(import_id, status)` | `backend/scripts/add_import_row_results_composite_index.py` |
| 07/08/2026 | Índices de Performance em Status de Mensagem | `message_status` | Índices nas colunas `phone_number`, `status` e índices compostos `(trigger_id, status)` e `(trigger_id, phone_number)` | `backend/scripts/add_message_status_indexes.py` |
| 06/08/2026 | Histórico de Templates e Validação 24h | `contact_template_history`, `webhook_leads` | Tabela `contact_template_history` inteira, colunas `last_template_name`, `last_template_dispatched_at` em `webhook_leads` | `backend/scripts/add_template_history_table.py` |
| 06/08/2026 | Campo Customizado Dinâmico do ManyChat | `webhook_event_mappings` | `manychat_custom_field` | `backend/scripts/add_manychat_custom_field_column.py` |
| 30/07/2026 | Congelamento Histórico do Cartão WABA | `scheduled_triggers` | `waba_card_last4` | `backend/scripts/add_waba_card_last4_column.py` |
| 22/07/2026 | Imagem de Fundo para Página de Captura | `capture_page_configs` | `bg_image_url` | `backend/add_bg_image_url_column.py` |
| 22/07/2026 | Página de Captura Personalizável & Página de Obrigado | `capture_page_configs`, `capture_page_leads` | Tabelas completas de configuração, textos, link do WhatsApp e leads capturados | `backend/add_capture_page_tables.py` |
| 21/07/2026 | Marcação de Urgência no Contato | `chat_conversations` | `urgent` | `backend/scripts/database/add_chat_urgent_column.py` |
| 16/07/2026 | Índices de performance para abas de Contatos, Chat e Histórico de Disparos | `contatos_monitorados`, `chat_conversations`, `scheduled_triggers` | Índices `idx_contatos_monitorados_last_interaction`, composto `idx_chat_convo_client_status_time` e composto `idx_scheduled_triggers_perf_list` | `backend/scripts/add_performance_indexes.py` |
| 15/07/2026 | Rastreamento de disparo de lembrete de agendamento | `webhook_leads` | `google_calendar_reminder_sent` | `backend/scripts/add_reminder_sent_column.py` |
| 15/07/2026 | Suporte a Google Agenda nos contatos via API | `webhook_leads` | `google_calendar_link`, `event_datetime` | `backend/scripts/add_calendar_columns_to_leads.py` |
| 07/07/2026 | Suporte à fila de Atendimento Humano | `chat_conversations` | `human_handover_at` | `backend/scripts/add_human_handover_column.py` |
| 06/07/2026 | Consolidação de Duplicidades no Histórico | `webhook_history` | `duplicate_count` | `backend/scripts/add_duplicate_count_to_history.py` |
| 19/06/2026 | Pasta de Backup customizada no S3 | `backup_config` | `s3_folder` | `backend/migrations/add_s3_folder_to_backup_config.py` |
| 19/06/2026 | Suporte a agrupamento de múltiplos clientes sob Projetos compartilhado de Leads | `projects`, `clients`, `webhook_leads`, `contact_import_history` | `project_id`, `imported_by_client_id` | `scripts/database/migrate_add_projects.py` |
| 17/06/2026 | Histórico de Importação de Contatos | `contact_import_history` | Tabela nova completa | `backend/scripts/database/create_import_history_table.py` |
| 10/06/2026 | Contatos em Repouso | `resting_contacts` | Tabela nova completa | `backend/create_resting_contacts_table.py` |
| 09/06/2026 | Automação de Comentários no Instagram | `instagram_automations` | Tabela nova completa | `backend/scripts/create_instagram_automations_table.py` |
| 01/05/2026 | Adição de Tracking de Custos | `scheduled_triggers` | `cost_per_unit`, `total_cost`, `total_delivered`, `total_read` | `migrate_db.py` |
| 01/05/2026 | Persistência de Variáveis | `message_status` | `var1`, `var2`, `var3`, `var4`, `var5` | `add_var_columns_to_status.py` |
| 01/05/2026 | Automação ManyChat | `webhook_event_mappings` | `manychat_tag_automation`, `manychat_tag_prefix`, `manychat_tag_rotation_day` | `migrate_chatwoot_labels.py` |
| 01/05/2026 | Delay em Webhooks | `webhook_configs` | `delay_amount`, `delay_unit` | `add_delay_columns.py` |
| 01/05/2026 | Delay em Disparos Aprovados | `scheduled_triggers` | `delay_seconds`, `concurrency_limit` | `add_approved_delay_columns.py` |
| 02/05/2026 | Suporte a Múltiplas Etiquetas JSONB | `webhook_event_mappings` | `chatwoot_label` (Type change to JSONB) | `migrate_labels_to_jsonb.py` |
| 07/05/2026 | Interrupção Inteligente | `webhook_event_mappings` | `cancel_pending_on_trigger`, `cancel_event_types` | `add_cancel_columns.py` |
| 09/05/2026 | Correção Geral de Webhooks | `webhook_event_mappings` | 17 colunas (Cancelamento, ManyChat, Custos) | `fix_missing_webhook_columns.py` |
| 09/05/2026 | Sincronização Global (Super Fix) | **Todas as Tabelas** | Qualquer coluna faltante nos modelos | `super_db_fix.py` |
| 09/05/2026 | Rastreamento de Interações (Clicks) | `message_status` | `interaction_counted` | `add_interaction_counted_column.py` |
| 20/05/2026 | Automação de Follow-up | `webhook_event_mappings`, `scheduled_triggers` | `followup_active`, `followup_template_name`, `followup_template_id`, `followup_delay_value`, `followup_delay_unit`, `followup_variables_mapping`, `is_followup` | `backend/scripts/add_followup_columns.py` |
| 20/05/2026 | Horário Comercial no Follow-up | `webhook_event_mappings` | `followup_business_hours_active`, `followup_business_hours_start`, `followup_business_hours_end`, `followup_business_hours_days` | `backend/scripts/add_followup_business_hours.py` |
| 22/05/2026 | Sistema de Convites de Usuário | `user_invitations`, `invitation_clients` | Tabela inteira de convites, relacionamento de clientes | `backend/scripts/add_user_invitations_table.py` |
| 22/05/2026 | Etiquetas de Classificação de Templates | `whatsapp_template_cache` | `tags` | `backend/scripts/database/add_template_tags_col.py` |
| 23/05/2026 | Rastreamento de Recorrências | `scheduled_triggers` | `is_recurring`, `recurring_trigger_id` | `backend/add_recurring_columns.py` |
| 24/05/2026 | Timestamps de Funis | `funnels` | `created_at`, `updated_at` | `backend/add_funnel_timestamp_columns.py` |
| 25/05/2026 | Arquivamento de Templates | `whatsapp_template_cache` | `is_archived` | `backend/scripts/add_archived_column_to_templates.py` |
| 27/05/2026 | Funis de Interação e Bloqueio no Teste | `scheduled_triggers` | `interaction_funnel_id`, `block_funnel_id` | `backend/scripts/add_interactive_funnels_to_trigger.py` |
| 30/05/2026 | Arquivamento e Etiquetas de Funis | `funnels` | `is_archived`, `tag` | `backend/add_funnel_archive_tag_columns.py` |
| 30/05/2026 | Fixação de Funis no Topo | `funnels` | `is_pinned` | `backend/add_funnel_pinned_column.py` |
| 30/05/2026 | Fixação de Templates no Topo | `whatsapp_template_cache` | `is_pinned` | `backend/add_template_pinned_column.py` |
| 30/05/2026 | Configuração de Backup Automático | `backup_config` | Tabela nova: `enabled`, `interval_type`, `interval_value`, `retention_count`, `last_backup_at`, `next_backup_at`, `last_backup_filename`, `last_backup_status`, `last_backup_error` | `backend/migrations/add_backup_config_table.py` |
| 30/05/2026 | Metadados de Backups (Pinar e Etiquetas) | `backup_metadata` | Tabela nova: `filename`, `is_pinned`, `tag` | `backend/migrations/add_backup_metadata_table.py` |
| 30/05/2026 | Data de Início e Etiqueta Alternativa ManyChat | `webhook_event_mappings` | `manychat_start_date`, `manychat_tag_alternative` | `backend/scripts/database/add_manychat_alternative_tag_columns.py` |
| 03/06/2026 | Persistência de Ações de Botões em Recorrências | `recurring_triggers` | `button_actions` | `backend/scripts/database/add_button_actions_to_recurring.py` |
| 06/06/2026 | Nó de Roleta e Sorteios (Limites) | `roulette_logs` | Tabela inteira de logs da roleta | `backend/scripts/database/create_roulette_table.py` |
| 06/06/2026 | Roteamento Dinâmico / Round Robin | `round_robin_states` | Tabela inteira de estados de round robin | `backend/scripts/database/create_round_robin_table.py` |
| 06/06/2026 | Nó de Leads Quentes e Roteamento Interno | `hot_leads` | Tabela inteira de leads quentes e atribuição | `backend/migrations/create_hot_leads_table.py` |
| 06/06/2026 | Pontuação do Vendedor (Peso) | `users` | `seller_weight` | `backend/scripts/database/add_seller_weight_column.py` |
| 06/06/2026 | Variáveis Coletadas no Contato | `webhook_leads` | `variables` (JSONB) | `backend/scripts/database/add_webhook_leads_variables_column.py` |
| 06/06/2026 | Restrição de Módulos (Painéis) | `users`, `user_invitations` | `blocked_features` (TEXT) | `backend/scripts/add_blocked_features_column.py` |
| 06/06/2026 | Restrição de Nós de Funil | `users`, `user_invitations` | `blocked_nodes` (TEXT) | `backend/scripts/add_blocked_nodes_column.py` |
| 07/06/2026 | Snapshot de Fidelidade do Funil no Disparo | `scheduled_triggers` | `funnel_snapshot` (JSONB) | `backend/scripts/add_funnel_snapshot_column.py` |
| 09/06/2026 | Automação de Comentários no Instagram | `instagram_automations` | Tabela nova completa | `backend/scripts/create_instagram_automations_table.py` |
| 15/06/2026 | Histórico de Execução do Instagram | `instagram_logs` | Tabela nova completa | `backend/scripts/create_instagram_logs_table.py` |
| 25/06/2026 | Histórico de Mídias Enviadas (MinIO/S3) | `uploaded_medias` | Tabela nova completa | `backend/scripts/database/create_uploaded_medias_table.py` |
| 27/06/2026 | Custom Fields de contato em mapeamentos de webhooks | `webhook_event_mappings` | `contact_save_fields` | `backend/scripts/database/migrate_contact_save_fields.py` |
| 29/06/2026 | Sistema de Chat e Atendimento Local | `chat_conversations`, `chat_messages` | Tabelas novas completas | `backend/create_chat_tables.py` |
| 29/06/2026 | Janela de 24 horas no Chat Local | `chat_conversations` | `last_contact_message_at` | `backend/add_last_contact_message_at.py` |
| 29/06/2026 | Chaves de API (Tokens de API) | `api_keys` | Tabela nova completa | `backend/scripts/create_api_keys_table.py` |
| 30/06/2026 | Gestão de Etiquetas/Marcadores de Chat | `chat_labels` | Tabela nova completa | `backend/scripts/create_chat_labels_table.py` |
| 09/07/2026 | Índice Composto para Paginação de Chat | `chat_messages` | Índice `idx_chat_messages_convo_time` nas colunas `(conversation_id, timestamp)` | `backend/add_composite_chat_index.py` |
| 21/07/2026 | Página de Captura e Checkout Presell | `checkout_configs`, `checkout_leads` | Tabelas completas de configuração e leads capturados | `backend/create_checkout_presell_tables.py` |
| 21/07/2026 | Título da Aba do Navegador no Checkout | `checkout_configs` | `page_tab_title` | `sync_postgres_schema.py` |
| 23/10/2026 | Ações de Kanban de Vendas em Gatilhos de Webhook | `webhook_event_mappings` | `kanban_active`, `kanban_pipeline_id`, `kanban_stage_id`, `kanban_product_name`, `kanban_value`, `kanban_lost_reason` | `backend/scripts/database/add_kanban_to_webhook_mappings.py` |
| 07/11/2026 | Sistema de Copiloto de IA e Métricas Financeiras | `ai_usage_logs` | Tabela nova completa (`client_id`, `user_id`, `conversation_id`, `contact_phone`, `contact_name`, `model`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `cost_usd`, `cost_brl`, `question_preview`, `response_preview`, `created_at`) | `backend/add_ai_copilot_tables.py` |










---

## ⚙️ Como Aplicar Mudanças
Sempre que o projeto for movido para um novo servidor:
1. Certifique-se de que o `DATABASE_URL` no `.env` está correto.
2. O sistema tentará executar o `auto_migrate` no `main.py`.
3. Caso ocorra erro de "Column Missing", execute os scripts listados na tabela acima manualmente:
   ```bash
   python backend/add_delay_columns.py
   python backend/add_var_columns_to_status.py
   python backend/add_webhook_retry_columns.py
   # ... etc
   ```

---

## 📋 Migração: Colunas de Retry de Webhook (2026-07-15)

**Tabela afetada:** `chat_messages`

**Script:** `backend/add_webhook_retry_columns.py`

**Novas colunas:**

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `agentflow_retry_count` | `INTEGER` | `0` | Número de tentativas de reenvio do webhook já realizadas |
| `agentflow_retry_at` | `TIMESTAMPTZ` | `NULL` | Timestamp do próximo retry agendado (backoff exponencial) |

**Contexto:** Implementação do `webhook_retry_worker` — worker em background que reenvia automaticamente webhooks que falharam por timeout no servidor do AgentFlow. O timeout do envio original também foi aumentado de 5s para 15s.

**Como aplicar em produção:**
```bash
docker exec zapvoice_app python /app/add_webhook_retry_columns.py
```

## 📋 Migração: Coluna de Urgência no Chat (2026-07-21)

**Tabela afetada:** `chat_conversations`

**Script:** `backend/scripts/database/add_chat_urgent_column.py`

**Novas colunas:**

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `urgent` | `BOOLEAN` | `FALSE` | Indica se o contato está marcado como urgente |

**Contexto:** Funcionalidade solicitada para marcar contatos com um marcador/ícone visual de urgência no Painel de Atendimento, auxiliando o controle de acompanhamento futuro.

**Como aplicar em produção:**
```bash

## 📋 Migração: Agendamento Dinâmico de Etiquetas (2026-07-23)

**Tabela afetada:** `scheduled_triggers`

**Script:** `backend/scripts/add_dynamic_label_columns.py`

**Novas colunas:**

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `is_dynamic_label` | `BOOLEAN` | `FALSE` | Indica se o agendamento busca contatos atualizados da etiqueta no momento do disparo |
| `dynamic_label_name` | `VARCHAR` | `NULL` | Nome da etiqueta a ser re-consultada no Chatwoot no momento do disparo |

**Contexto:** Permite que agendamentos por etiquetas re-consultem o Chatwoot no horário do envio e incluam automaticamente novos leads que entraram na etiqueta após a criação do agendamento.

**Como aplicar em produção:**
```bash
| 23/07/2026 | Agendamento Dinâmico de Etiquetas | `scheduled_triggers` | `is_dynamic_label`, `dynamic_label_name` | `backend/scripts/add_dynamic_label_columns.py` |
| 23/07/2026 | Módulo de E-mail Marketing (SES, Resend, SMTP) | `email_configs`, `email_templates`, `email_dispatches` | Tabelas completas de configuração de e-mail, modelos e disparos em massa | `backend/scripts/add_email_marketing_tables.py` |
| 24/07/2026 | Recebimento de Respostas de E-mail (Inbound) | `email_inbounds` | Tabela nova de captura de respostas de e-mail | `backend/scripts/database/create_email_inbounds_table.py` |

---

## 📋 Migração: Módulo de E-mail Marketing (2026-07-23)

**Tabelas criadas:** `email_configs`, `email_templates`, `email_dispatches`

**Script:** `backend/scripts/add_email_marketing_tables.py`

**Contexto:** Adição do módulo de E-mail Marketing integrado (Amazon SES, Resend, SMTP) com filtro por etiquetas da Aba de Contatos.

**Como aplicar em produção:**
```bash
docker exec zapvoice_app python /app/scripts/add_email_marketing_tables.py
```

## 📋 Registro de Domínio: Suporte a Status "archived" no Chat (2026-08-27)

**Tabela afetada:** `chat_conversations`

**Coluna:** `status` (`VARCHAR`)

**Valores suportados:** `'open'`, `'resolved'`, `'archived'`

**Contexto:** Funcionalidade de arquivamento de conversas no Painel de Atendimento (individual e em lote). Não exige alteração de DDL pois a coluna `status` já é indexada e do tipo `VARCHAR`, agora aceitando o valor `'archived'`.

---

## 📋 Migração: Gatilho de Nova Conversa em Funis (2026-09-15)

**Tabela afetada:** `funnels`

**Script:** `backend/scripts/add_funnel_new_conversation_trigger_columns.py`

**Novas colunas:**

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `trigger_on_new_conversation` | `BOOLEAN` | `FALSE` | Indica se o funil deve iniciar automaticamente em nova conversa no chat |
| `trigger_new_conversation_mode` | `VARCHAR` | `'all'` | Modo de ativação: `'all'` (novos contatos e reaberturas) ou `'only_new_contacts'` |

**Contexto:** Permite que funis sejam iniciados automaticamente quando uma nova conversa no chat é iniciada, integrando-se com o nó de gatilho switch de primeira mensagem.

**Como aplicar em produção:**
```bash
docker exec zapvoice_app python /app/scripts/add_funnel_new_conversation_trigger_columns.py
```

---

## 📋 Migração: CRM / Kanban de Vendas - Valor Padrão do Produto (2026-10-08)

**Tabela afetada:** `sales_pipelines`

**Script:** `backend/scripts/database/add_pipeline_default_value.py`

**Novas colunas:**

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `default_value` | `DOUBLE PRECISION` / `REAL` | `0.0` | Valor padrão da venda/curso associado ao pipeline (R$) |

**Contexto:** Permite definir um preço/valor padrão para o produto daquele pipeline, sugerindo e preenchendo automaticamente esse valor nas oportunidades geradas por etiquetas, webhooks ou criação manual.

**Como aplicar em produção:**

---

## 📋 Migração: Criação Automática de Convite no App Bússola Astrológica (2026-10-15)

**Tabela afetada:** `webhook_event_mappings`

**Script:** `backend/scripts/database/add_bussola_invite_columns.py`

**Novas colunas:**

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `bussola_auto_create_invite` | `BOOLEAN` | `FALSE` | Ativa a criação automática de convite no App Bússola Astrológica via API |
| `bussola_invite_role` | `VARCHAR` | `'client'` | Papel/função no convite (`client` para Aluno ou `admin` para Administrador) |
| `bussola_validity_type` | `VARCHAR` | `'never'` | Tipo de validade do convite (`never`, `24h`, `48h`, `72h`) |
| `bussola_custom_api_key` | `VARCHAR` | `NULL` | API Key opcional da Bússola para sobrescrever a chave padrão global |

**Contexto:** Permite que disparos acionados por Webhooks de plataformas externas (Kiwify, Hotmart, Eduzz, etc.) gerem automaticamente links de convite na API do App Bússola Astrológica (`POST /admin/invites`) e disponibilizem a URL na variável `{{link_bussola}}` para envio no WhatsApp.

**Como aplicar em produção:**
```bash
docker exec zapvoice_app python /app/scripts/database/add_bussola_invite_columns.py
```




---

## 📋 Migração: Fixar Integrações de Webhook no Topo (2026-11-11)

**Tabela afetada:** `webhook_integrations`

**Script:** `backend/scripts/add_is_pinned_to_webhook_integrations.py`

**Novas colunas:**

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `is_pinned` | `BOOLEAN` | `FALSE` | Indica se a integração de webhook está fixada no topo da lista (máximo de 5) |
| `pinned_at` | `TIMESTAMP WITH TIME ZONE` | `NULL` | Data e hora em que a integração foi fixada para ordenação cronológica |

**Novos índices:**
- `ix_webhook_integrations_client_pinned` em `(client_id, is_pinned, pinned_at)`

**Contexto:** Permite aos usuários fixar até 5 integrações de webhook no topo da tabela de integrações para acesso rápido e organização de fluxos prioritários.

**Como aplicar em produção:**
```bash
docker exec zapvoice_app python /app/scripts/add_is_pinned_to_webhook_integrations.py
```

---

## 📋 Migração: Limites de IA e Múltiplos Perfis no Convite do App Bússola (2026-11-25)

**Tabela afetada:** `webhook_event_mappings`

**Script:** `backend/scripts/database/add_bussola_invite_limits_columns.py`

**Novas colunas:**

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `bussola_access_days` | `INTEGER` | `NULL` | Dias de acesso à IA após o cadastro (`NULL` = vitalício) |
| `bussola_request_limit_mode` | `VARCHAR` | `'strict'` | Modo de limite de requisições da IA (`'strict'` ou `'quota_then_daily'`) |
| `bussola_max_total_requests` | `INTEGER` | `NULL` | Limite máximo total ou franquia inicial livre de novas Leituras do Dia com IA (`NULL` = ilimitado) |
| `bussola_daily_request_limit` | `INTEGER` | `NULL` | Limite diário de novas Leituras do Dia com IA (`NULL` = ilimitado) |
| `bussola_allow_multiple_profiles` | `BOOLEAN` | `FALSE` | Libera o aluno a cadastrar múltiplas pessoas (perfis extras) na conta |
| `bussola_max_extra_profiles` | `INTEGER` | `NULL` | Máximo de perfis extras permitidos quando `bussola_allow_multiple_profiles = TRUE` (`NULL` = ilimitado) |

**Contexto:** Permite configurar diretamente nos gatilhos de webhook do ZapVoice os parâmetros de acesso à IA e cadastro de múltiplas pessoas aceitos pelo endpoint `POST /admin/invites` do App Bússola Astrológica.

**Como aplicar em produção:**
```bash
docker exec zapvoice_app python /app/scripts/database/add_bussola_invite_limits_columns.py
```

---

## 📋 Migração: Limites de IA e Múltiplos Perfis no Convite Bússola (E-mail Marketing, Disparo em Massa e Recorrentes) (2026-11-25)

**Tabelas afetadas:** `email_templates`, `scheduled_triggers`, `recurring_triggers`

**Script:** `backend/scripts/database/add_bussola_invite_limits_all_tables.py`

**Novas colunas em cada tabela:**

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `bussola_access_days` | `INTEGER` | `NULL` | Dias de acesso à IA após o cadastro (`NULL` = vitalício) |
| `bussola_request_limit_mode` | `VARCHAR` | `'strict'` | Modo de limite de requisições da IA (`'strict'` ou `'quota_then_daily'`) |
| `bussola_max_total_requests` | `INTEGER` | `NULL` | Limite máximo total ou franquia inicial livre de novas Leituras do Dia com IA (`NULL` = ilimitado) |
| `bussola_daily_request_limit` | `INTEGER` | `NULL` | Limite diário de novas Leituras do Dia com IA (`NULL` = ilimitado) |
| `bussola_allow_multiple_profiles` | `BOOLEAN` | `FALSE` | Libera o aluno a cadastrar múltiplas pessoas (perfis extras) na conta |
| `bussola_max_extra_profiles` | `INTEGER` | `NULL` | Máximo de perfis extras permitidos quando `bussola_allow_multiple_profiles = TRUE` (`NULL` = ilimitado) |

**Contexto:** Estende a configuração dos limites de IA e múltiplos perfis do convite do App Bússola Astrológica para Templates de E-mail Marketing, Disparos em Massa (`ScheduledTrigger`) e Disparos Recorrentes (`RecurringTrigger`).

**Como aplicar em produção:**
```bash
docker exec zapvoice_app python /app/scripts/database/add_bussola_invite_limits_all_tables.py
```

---

## 📋 Migração: Cadastro Único de Etiquetas (Contato + Conversa) (2026-12-16)

**Tabela nova:** `label_unification_backups`

**Script:** `backend/scripts/database/add_label_unification_backups_table.py` (com `--unificar` roda a junção manualmente)

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `id` | `SERIAL` | — | Chave primária |
| `client_id` | `INTEGER` (FK `clients.id`, `ON DELETE CASCADE`) | — | Cliente/conta dono do registro |
| `entity_type` | `VARCHAR(20)` | — | `lead`, `conversation` ou `chat_label` |
| `entity_id` | `INTEGER` | — | ID da linha alterada |
| `original_value` | `TEXT` | `NULL` | JSON do valor antes da junção |
| `created_at` | `TIMESTAMPTZ` | `now()` | Momento da cópia |

**Índice:** `ix_label_unif_backups_client_entity (client_id, entity_type, entity_id)`.

**Dados:** a junção roda uma vez por cliente (marca `LABELS_UNIFIED_AT` em `app_config`), une `webhook_leads.tags` com `chat_conversations.labels` do mesmo telefone e registra todo nome em `chat_labels`. Nenhuma coluna/tabela antiga é removida.

**Como aplicar em produção:** automático no startup (`auto_migrate` + junção em background). Manual, se preciso:
```bash
docker exec zapvoice_app python /app/scripts/database/add_label_unification_backups_table.py --unificar
```

---

## 📋 Migração: Pastas de Etiquetas (2026-12-16)

**Tabelas novas:** `label_folders` e `label_folder_items` (muitos-para-muitos com `chat_labels`).

**Script:** `backend/scripts/database/add_label_folders_tables.py`

`label_folders`

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `id` | `SERIAL` | — | Chave primária |
| `client_id` | `INTEGER` (FK `clients.id`, `ON DELETE CASCADE`) | — | Cliente/conta dono da pasta |
| `name` | `VARCHAR(60)` | — | Nome da pasta (único por cliente, sem diferenciar maiúsculas) |
| `position` | `INTEGER` | `0` | Ordem de exibição |
| `created_at` | `TIMESTAMPTZ` | `now()` | Criação |

`label_folder_items`

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `id` | `SERIAL` | — | Chave primária |
| `client_id` | `INTEGER` (FK `clients.id`, `ON DELETE CASCADE`) | — | Cliente/conta |
| `folder_id` | `INTEGER` (FK `label_folders.id`, `ON DELETE CASCADE`) | — | Pasta |
| `label_id` | `INTEGER` (FK `chat_labels.id`, `ON DELETE CASCADE`) | — | Etiqueta |
| `created_at` | `TIMESTAMPTZ` | `now()` | Criação |

**Índices:** `ix_label_folders_client_position (client_id, position)`, `ix_label_folder_items_client_label (client_id, label_id)`, `uq_label_folder_items_folder_label (folder_id, label_id)` único.

**Dados:** nenhuma linha existente é alterada; as etiquetas começam todas em "Sem pasta".

**Como aplicar em produção:** automático no startup (`auto_migrate` → `create_all`). Manual, se preciso:
```bash
docker exec zapvoice_app python /app/scripts/database/add_label_folders_tables.py
```

---

## 📋 Migração: Data Real da Compra no Card do CRM (2026-12-17)

**Script:** `backend/scripts/database/add_deal_purchased_at.py`

`sales_deals`

| Coluna | Tipo | Default | Descrição |
|--------|------|---------|-----------|
| `purchased_at` | `TIMESTAMPTZ` | `NULL` | Data real da compra aprovada, enviada pela plataforma no webhook (Hotmart `approved_date`, Kiwify `approved_date` etc.). Sem ela, o card mostra "Entrou no CRM" com a data de criação do card. |

**Dados:** o script preenche os cards antigos com a data da compra aprovada mais recente do mesmo telefone no histórico de webhooks (data do payload ou, sem ela, a hora em que o webhook chegou).

**Como aplicar em produção:** a coluna é criada no startup (`auto_migrate`). Para preencher os cards antigos:
```bash
docker exec zapvoice_app python /app/scripts/database/add_deal_purchased_at.py
```

---

## 📋 Migração de dados: Campo Único de Etiquetas no Gatilho de Webhook (2026-12-17)

**Script:** `backend/scripts/migrate_unify_webhook_mapping_labels.py` (também roda sozinho no startup do backend)

Sem coluna nova. Em `webhook_event_mappings`, as etiquetas de `internal_tags` (texto `a, b`) são juntadas em `chatwoot_label` (lista JSON), sem repetir nomes (ignora maiúsculas/acentos), e `internal_tags` fica `NULL`. O valor anterior dos dois campos vai para `label_unification_backups` (`entity_type = webhook_mapping`). Idempotente: só toca mapeamentos com `internal_tags` preenchido. O código continua lendo os dois campos (dado legado nunca perde etiqueta).

**Como aplicar em produção:** automático no startup. Manual, se quiser:
```bash
docker exec zapvoice_app python /app/scripts/migrate_unify_webhook_mapping_labels.py
```

---

## 🆕 Coluna `recurring_triggers.followups` (2026-12-17)

**Script:** `backend/scripts/database/add_recurring_followups_column.py`

Nova coluna `followups` (JSONB no PostgreSQL, JSON no SQLite, nula) em `recurring_triggers`. Guarda as etapas de follow-up configuradas no Bulk Sender quando o disparo é recorrente; a cada execução da recorrência as etapas são recriadas como `scheduled_triggers` filhos (`is_followup = true`, `parent_id` = execução). Etapas de data fixa que já passaram são ignoradas.

**Como aplicar em produção:** automático no startup (`auto_migrate`). Manual, se quiser:
```bash
docker exec zapvoice_app python /app/scripts/database/add_recurring_followups_column.py
```

---

## 🆕 Colunas de Template Alternativo de Fallback MCP em `webhook_event_mappings` (2026-12-22)

**Script:** `backend/scripts/database/add_mcp_fallback_template_columns.py`

Novas colunas em `webhook_event_mappings`:
- `mcp_fallback_template_id` (BIGINT, nullable)
- `mcp_fallback_template_name` (VARCHAR, nullable)
- `mcp_fallback_variables_mapping` (JSONB no PostgreSQL, JSON no SQLite, nullable)
- `mcp_fallback_button_actions` (JSONB no PostgreSQL, JSON no SQLite, nullable)

Permite configurar um template alternativo do WhatsApp (com mapeamento próprio de variáveis) para ser disparado automaticamente quando alguma ação MCP cair no fallback de conta já existente (ex.: `create_student` -> `grant_course_access`).

**Como aplicar em produção:** automático no startup (`auto_migrate`). Manual, se quiser:
```bash
docker exec zapvoice_app python /app/scripts/database/add_mcp_fallback_template_columns.py
```

## 2026-12-30 — Fixar gatilhos no topo (`webhook_event_mappings`)
- **Tabela afetada:** `webhook_event_mappings`
- **Colunas adicionadas:**
  - `is_pinned` (`BOOLEAN NOT NULL DEFAULT FALSE`)
  - `pinned_at` (`TIMESTAMP WITH TIME ZONE NULL` / `DATETIME NULL` no SQLite)
- **Índice:** `ix_webhook_event_mappings_integ_pinned (integration_id, is_pinned, pinned_at)`
- **Auto-migração:** aplicada automaticamente no startup por `auto_migrate()` em `backend/database.py`
- **Script rastreável:** `backend/scripts/add_is_pinned_to_webhook_event_mappings.py`
