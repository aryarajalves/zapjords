import json
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Union, Dict, Any
from datetime import datetime
from uuid import UUID


class WebhookEventMappingBase(BaseModel):
    event_type: str = Field(..., description="Tipo do evento (ex: pix_gerado, compra_aprovada)")
    product_name: Optional[Union[str, List[str]]] = Field(None, description="Filtrar por um ou mais produtos / cursos (string ou lista)")
    template_id: Optional[Union[str, int]] = Field(None, description="ID do template (BigInt da Meta)")
    template_name: Optional[str] = Field(None, description="Nome do template")
    delay_minutes: Optional[int] = Field(0, description="Minutos de atraso")
    delay_seconds: Optional[int] = Field(0, description="Segundos de atraso")
    variables_mapping: Optional[Union[dict, list]] = Field(default_factory=list, description="Mapeamento de variáveis {{1}}: 'nome' ou lista de objetos")
    private_note: Optional[str] = Field(None, description="Nota interna para criação na conversa (Chatwoot)")
    cancel_events: Optional[List[str]] = Field(None, description="Eventos a cancelar quando este dispara (Legado)")
    cancel_pending_on_trigger: Optional[bool] = Field(False, description="Ativar interrupção inteligente")
    cancel_event_types: Optional[List[str]] = Field(None, description="Tipos de eventos a cancelar")
    chatwoot_label: Optional[List[str]] = Field(default_factory=list, description="Lista de etiquetas a serem adicionadas na conversa (Chatwoot)")
    internal_tags: Optional[str] = Field(None, description="LEGADO: etiquetas internas; hoje são juntadas em chatwoot_label (campo único)")
    publish_external_event: Optional[bool] = Field(False, description="Publicar evento externo (RabbitMQ) no ato da entrega")
    send_as_free_message: Optional[bool] = Field(False, description="Se verdadeiro, envia como mensagem livre (sessão)")
    funnel_id: Optional[int] = Field(None, description="ID do funil a ser disparado")
    template_language: Optional[str] = Field("pt_BR", description="Idioma do template")
    template_components: Optional[List[dict]] = Field(None, description="Componentes dinâmicos do template")
    trigger_once: Optional[bool] = Field(False, description="Disparar apenas uma vez por contato/integração/evento")
    manychat_active: Optional[bool] = Field(False, description="Sincronizar contato com ManyChat")
    manychat_name: Optional[str] = Field(None, description="Campo dinâmico nome ManyChat")
    manychat_phone: Optional[str] = Field(None, description="Campo dinâmico telefone ManyChat")
    manychat_tag: Optional[str] = Field(None, description="Tag para adicionar no ManyChat")
    manychat_start_date: Optional[datetime] = Field(None, description="Data de início para a etiqueta alternativa")
    manychat_tag_alternative: Optional[str] = Field(None, description="Etiqueta alternativa a aplicar a partir da data de início")
    manychat_tag_automation: Optional[bool] = Field(False, description="Ativar automação de tag dinâmica")
    manychat_tag_include_date: Optional[bool] = Field(True, description="Incluir data DD-MM-YYYY na etiqueta")
    manychat_tag_prefix: Optional[str] = Field(None, description="Prefixo da tag dinâmica")
    manychat_tag_rotation_time: Optional[str] = Field("08:00", description="Horário de rotação (HH:mm)")
    manychat_tag_rotation_day: Optional[int] = Field(4, description="Dia da semana da rotação (0-6)")

    followup_active: Optional[bool] = Field(False, description="Ativar mensagem de follow-up")
    followup_template_name: Optional[str] = Field(None, description="Nome do template de follow-up")
    followup_template_id: Optional[Union[str, int]] = Field(None, description="ID do template de follow-up")
    followup_delay_value: Optional[int] = Field(0, description="Valor do atraso do follow-up")
    followup_delay_unit: Optional[str] = Field("minutes", description="Unidade do atraso do follow-up (minutes, hours)")
    followup_variables_mapping: Optional[Union[dict, list]] = Field(default_factory=list, description="Mapeamento de variáveis do template de follow-up")
    followup_business_hours_active: Optional[bool] = Field(False, description="Ativar restrição de horário comercial para o follow-up")
    followup_business_hours_start: Optional[str] = Field("08:00", description="Horário inicial comercial do follow-up")
    followup_business_hours_end: Optional[str] = Field("18:00", description="Horário final comercial do follow-up")
    followup_business_hours_days: Optional[List[int]] = Field(default_factory=lambda: [0, 1, 2, 3, 4], description="Dias da semana permitidos para o follow-up")

    update_contact_on_trigger: Optional[bool] = Field(True, description="Atualizar/criar contato na aba Contatos quando o gatilho disparar")
    contact_save_fields: Optional[List[str]] = Field(None, description="Campos a salvar no contato (None = padrão)")
    button_actions: Optional[Dict[str, Any]] = Field(None, description="Ações de botões do template")
    feedback_filter: Optional[str] = Field(None, description="Filtro de avaliação/estrelas (ex: 5, 4, 3, 2, 1, skipped, all)")
    ab_test_config: Optional[Dict[str, Any]] = Field(None, description="Configuração de Teste A/B de templates com failover automático")
    abort_on_utility_to_marketing: Optional[bool] = Field(True, description="Proteção Utilidade -> Marketing")
    
    # Criação Automática de Acesso / Convite na Plataforma
    auto_create_invite: Optional[bool] = Field(False, description="Ativar geração automática de convite na plataforma")
    invite_role: Optional[str] = Field("aluno", description="Função atribuída ao usuário criado (ex: aluno, admin)")
    invite_duration_hours: Optional[int] = Field(0, description="Duração do convite em horas (0 = indefinido)")
    invite_course_access: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Lista de cursos liberados e suas validades")
    
    # Criação Automática de Acesso no App Bússola Astrológica
    bussola_auto_create_invite: Optional[bool] = Field(False, description="Ativar geração automática de convite no App Bússola")
    bussola_invite_role: Optional[str] = Field("client", description="Função atribuída no convite (client ou admin)")
    bussola_validity_type: Optional[str] = Field("never", description="Tipo de validade do convite (never, 24h, 48h, 72h)")
    bussola_custom_api_key: Optional[str] = Field(None, description="API Key opcional da Bússola para este gatilho")
    bussola_access_days: Optional[int] = Field(None, description="Dias de acesso à IA após o cadastro (null = vitalício)")
    bussola_request_limit_mode: Optional[str] = Field("strict", description="Modo de limite de requisições da IA (strict ou quota_then_daily)")
    bussola_max_total_requests: Optional[int] = Field(None, description="Limite máximo total / franquia inicial de leituras com IA (null = ilimitado)")
    bussola_daily_request_limit: Optional[int] = Field(None, description="Limite diário de leituras com IA (null = ilimitado)")
    bussola_allow_multiple_profiles: Optional[bool] = Field(False, description="Liberar cadastro de múltiplas pessoas (perfis extras)")
    bussola_max_extra_profiles: Optional[int] = Field(None, description="Máximo de perfis extras quando múltiplos perfis ativo (null = ilimitado)")
    
    # Mover / Criar Contato no Kanban de Vendas (CRM)
    kanban_active: Optional[bool] = Field(False, description="Ativar mover ou criar lead no Kanban de Vendas")
    kanban_pipeline_id: Optional[int] = Field(None, description="ID do Pipeline de Vendas")
    kanban_stage_id: Optional[int] = Field(None, description="ID do Estágio de destino")
    kanban_product_name: Optional[str] = Field(None, description="Nome do produto oficial")
    kanban_value: Optional[float] = Field(0.0, description="Valor estimado ou negociado em R$")
    kanban_lost_reason: Optional[str] = Field(None, description="Motivo da desistência caso o estágio seja de perda")
    
    # Disparo por E-mail Marketing Integrado ao Webhook
    email_active: Optional[bool] = Field(False, description="Ativar envio de e-mail marketing pelo gatilho")
    email_template_id: Optional[int] = Field(None, description="ID do template de e-mail marketing cadastrado")
    email_funnel_id: Optional[int] = Field(None, description="ID do funil de e-mail marketing cadastrado")
    email_subject: Optional[str] = Field(None, description="Assunto customizado do e-mail marketing")

    # Ações de Cliente MCP Externo (Streamable HTTP)
    mcp_actions: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Ações MCP executadas antes do disparo")
    mcp_fallback_template_id: Optional[Union[str, int]] = Field(None, description="ID do template alternativo quando alguma ação MCP cair no fallback de conta já existente")
    mcp_fallback_template_name: Optional[str] = Field(None, description="Nome do template alternativo quando conta MCP já existir")
    mcp_fallback_variables_mapping: Optional[Union[dict, list]] = Field(default_factory=list, description="Mapeamento de variáveis do template alternativo MCP")
    mcp_fallback_button_actions: Optional[Dict[str, Any]] = Field(None, description="Ações de botões (funis) do template alternativo MCP")
    mcp_fallback_email_template_id: Optional[int] = Field(None, description="ID do template de e-mail alternativo quando alguma ação MCP cair no fallback de conta já existente")
    mcp_fallback_email_subject: Optional[str] = Field(None, description="Assunto opcional do e-mail alternativo MCP")

    # Encaminhamento de vendas para o LucroAds
    lucroads_active: Optional[bool] = Field(False, description="Encaminhar payload bruto da venda para o LucroAds")

    # Fixação do gatilho no topo da lista
    is_pinned: Optional[bool] = Field(False, description="Fixar gatilho no topo da lista")
    pinned_at: Optional[datetime] = Field(None, description="Data/hora em que o gatilho foi fixado")
    
    is_active: Optional[bool] = Field(True, description="Indica se o mapeamento está ativo")

    @field_validator('ab_test_config', mode='before')
    @classmethod
    def parse_ab_test_config(cls, v):
        # Dados antigos podem ter o JSON salvo como string (ou outro tipo):
        # converte string JSON em dict e descarta o que não for dict, para não quebrar a listagem.
        if v is None or isinstance(v, dict):
            return v
        if isinstance(v, str) and v.strip():
            try:
                parsed = json.loads(v)
                return parsed if isinstance(parsed, dict) else None
            except ValueError:
                return None
        return None

    @field_validator('product_name', mode='before')
    @classmethod
    def normalize_product_name_filter(cls, v):
        if v is None:
            return None
        items = None
        if isinstance(v, list):
            items = [str(x).strip() for x in v if str(x).strip()]
        elif isinstance(v, str):
            s = v.strip()
            if not s:
                return None
            if s.startswith("["):
                try:
                    parsed = json.loads(s)
                    if isinstance(parsed, list):
                        items = [str(x).strip() for x in parsed if str(x).strip()]
                except Exception:
                    return s
            if items is None:
                return s
        else:
            return str(v).strip() or None

        deduped = list(dict.fromkeys(items))
        if not deduped:
            return None
        if len(deduped) == 1:
            return deduped[0]
        return json.dumps(deduped, ensure_ascii=False)

    @field_validator('button_actions', 'mcp_fallback_button_actions', mode='before')
    @classmethod
    def parse_button_actions_mapping(cls, v):
        if v is None:
            return None
        if isinstance(v, dict):
            return v
        if isinstance(v, list):
            return {}
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                return {}
        return v

    @field_validator('funnel_id', 'template_id', 'followup_template_id', 'mcp_fallback_template_id', 'mcp_fallback_email_template_id', mode='before')
    @classmethod
    def coerce_empty_string_to_none(cls, v):
        if v == "" or str(v).strip().lower() in ["none", "null", "undefined"]:
            return None
        return v

    @field_validator('chatwoot_label', mode='before')
    @classmethod
    def validate_list_or_string(cls, v):
        from core.utils import robust_extract_labels
        return robust_extract_labels(v)

    @field_validator('internal_tags', mode='before')
    @classmethod
    def validate_internal_tags_legacy(cls, v):
        # Dado legado pode vir como lista/JSON: vira texto 'a, b' em vez de quebrar a validação
        from core.utils import robust_extract_labels
        if v is None or isinstance(v, str) and not v.strip():
            return None
        try:
            names = robust_extract_labels(v)
        except Exception:
            return None
        return ", ".join(names) if names else None

    @field_validator('cancel_event_types', mode='before')
    @classmethod
    def validate_cancel_event_types(cls, v):
        if v is None:
            return []
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            v_trimmed = v.strip()
            if not v_trimmed:
                return []
            if v_trimmed.startswith('['):
                try:
                    return json.loads(v_trimmed)
                except:
                    return [v_trimmed]
            return [v_trimmed]
        return []

    @field_validator('cancel_events', mode='before')
    @classmethod
    def validate_cancel_events(cls, v):
        if v is None:
            return []
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            v_trimmed = v.strip()
            if not v_trimmed:
                return []
            if v_trimmed.startswith('['):
                try:
                    return json.loads(v_trimmed)
                except:
                    return [v_trimmed]
        return []

    @field_validator('auto_create_invite', mode='before')
    @classmethod
    def validate_auto_create_invite(cls, v):
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.strip().lower() in ['true', '1', 'yes', 'sim']
        if isinstance(v, (int, float)):
            return bool(v)
        return False

    @field_validator('bussola_auto_create_invite', 'bussola_allow_multiple_profiles', 'lucroads_active', mode='before')
    @classmethod
    def validate_bussola_booleans(cls, v):
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.strip().lower() in ['true', '1', 'yes', 'sim']
        if isinstance(v, (int, float)):
            return bool(v)
        return False

    @field_validator(
        'bussola_access_days',
        'bussola_max_total_requests',
        'bussola_daily_request_limit',
        'bussola_max_extra_profiles',
        mode='before'
    )
    @classmethod
    def validate_bussola_optional_positive_ints(cls, v):
        if v is None or v == "" or str(v).strip().lower() in ["none", "null", "undefined"]:
            return None
        try:
            parsed = int(v)
            return parsed if parsed >= 1 else None
        except (TypeError, ValueError):
            return None

    @field_validator('bussola_request_limit_mode', mode='before')
    @classmethod
    def validate_bussola_request_limit_mode(cls, v):
        if isinstance(v, str):
            clean = v.strip()
            if clean in ("strict", "quota_then_daily"):
                return clean
        return "strict"

    @field_validator('invite_course_access', mode='before')
    @classmethod
    def validate_invite_course_access(cls, v):
        if v is None:
            return []
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            v_trimmed = v.strip()
            if not v_trimmed:
                return []
            if v_trimmed.startswith('['):
                try:
                    return json.loads(v_trimmed)
                except:
                    return []
            return []
        return []


class WebhookEventMappingCreate(WebhookEventMappingBase):
    pass


class WebhookEventMapping(WebhookEventMappingBase):
    id: int
    integration_id: UUID

    class Config:
        from_attributes = True


class WebhookIntegrationBase(BaseModel):
    name: str = Field(..., description="Nome da integração")
    platform: str = Field(..., description="Plataforma (hotmart, eduzz, etc)")
    status: Optional[str] = Field("active")
    custom_fields_mapping: Optional[dict] = Field({}, description="Mapeamento de campos customizados {nome_campo: caminho_json}")
    custom_slug: Optional[str] = Field(None, description="Slug personalizado para a URL do webhook (ex: minha-loja-hotmart)")
    product_filtering: Optional[bool] = Field(False, description="Ativar filtragem por produto")
    product_whitelist: Optional[List[str]] = Field(default_factory=list, description="Lista de produtos permitidos")
    discovered_products: Optional[List[str]] = Field(default_factory=list, description="Lista de produtos descobertos no histórico")
    upsell_products: Optional[List[str]] = Field(default_factory=list, description="Lista de produtos que devem ser tratados como Upsell")
    is_pinned: Optional[bool] = Field(False, description="Se a integração está fixada no topo")
    pinned_at: Optional[datetime] = Field(None, description="Data/hora em que a integração foi fixada no topo")


class WebhookIntegrationCreate(WebhookIntegrationBase):
    mappings: Optional[List[WebhookEventMappingCreate]] = []


class WebhookIntegration(WebhookIntegrationBase):
    id: UUID
    client_id: int
    created_at: datetime
    mappings: List[WebhookEventMapping] = []
    history_count: Optional[int] = 0

    class Config:
        from_attributes = True


class WebhookHistoryBase(BaseModel):
    payload: dict
    event_type: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    processed_data: Optional[dict] = None
    duplicate_count: int = 0
    created_at: datetime


class WebhookHistory(WebhookHistoryBase):
    id: int
    integration_id: UUID
    whatsapp_delivery: Optional[dict] = None

    class Config:
        from_attributes = True


class WebhookHistoryPaginatedResponse(BaseModel):
    items: List[WebhookHistory]
    total: int
    page: int
    limit: int
    total_pages: int
    event_types: List[str] = []


class BussolaPdfPreviewRequest(BaseModel):
    lead_name: Optional[str] = None
    birth_date: Optional[str] = None
    message_text: Optional[str] = None
