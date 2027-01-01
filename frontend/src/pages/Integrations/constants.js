// Constantes e Helpers para a página de Integrações

export const EVENT_TYPES = [
  { value: 'compra_aprovada', label: 'Compra Aprovada' },
  { value: 'compra_aprovada_ob', label: 'Order Bump Aprovado' },
  { value: 'compra_aprovada_com_ob', label: 'Compra Aprovada + Order Bump' },
  { value: 'compra_aprovada_upsell', label: 'Compra Aprovada (Upsell)' },
  { value: 'compra_concluida', label: 'Compra Concluída (Pós-Garantia)' },
  { value: 'cartao_recusado', label: 'Cartão Recusado' },
  { value: 'compra_cancelada', label: 'Compra Cancelada' },
  { value: 'reembolso', label: 'Reembolso' },
  { value: 'chargeback', label: 'Chargeback' },
  { value: 'carrinho_abandonado', label: 'Carrinho Abandonado' },
  { value: 'checkout_pre_populado', label: 'Checkout Pré-populado' },
  { value: 'pix_gerado', label: 'Pix Gerado' },
  { value: 'pix_expirado', label: 'Pix Expirado' },
  { value: 'boleto_impresso', label: 'Boleto Gerado / Impresso' },
  { value: 'boleto_expirado', label: 'Boleto Expirado' },
  { value: 'assinatura_cancelada', label: 'Assinatura Cancelada' },
  { value: 'assinatura_atrasada', label: 'Assinatura Atrasada' },
  { value: 'assinatura_renovada', label: 'Assinatura Renovada' },
  { value: 'assinatura_vencida', label: 'Assinatura Vencida' },
  { value: 'formulario', label: 'Formulário' },
  { value: 'form_submission', label: 'Formulário / Elementor' },
  { value: 'inscricao', label: 'Inscrição' },
  { value: 'booking_reminder_morning', label: 'Lembrete de Agendamento (Manhã do Dia)' },
  { value: 'booking_reminder_before_meeting', label: 'Lembrete de Agendamento (Antes da Reunião)' },
  { value: 'voto_enquete', label: 'Voto em Enquete (ZapGroup)' },
  { value: 'lead_extraido', label: 'Lead Extraído (ZapGroup)' },
  { value: 'leitura_concluida', label: 'Leitura Concluída (Quiz Bússola)' },
  { value: 'quiz_oferta', label: 'Quiz — Viu a Oferta (Quiz Bússola)' },
  { value: 'lead_registered', label: 'Novo Inscrito (LiveFlow)' },
  { value: 'saw_offer', label: 'Viu a Oferta (LiveFlow)' },
  { value: 'clicked_offer', label: 'Clicou na Oferta (LiveFlow)' },
  { value: 'clicked_whatsapp', label: 'Clicou no WhatsApp (LiveFlow)' },
  { value: 'watched_end', label: 'Assistiu até o Final (LiveFlow)' },
  { value: 'sent_chat_message', label: 'Enviou Mensagem no Chat (LiveFlow)' },
  { value: 'evento_aluno', label: 'Evento de Aluno' },
  { value: 'alteracao_vencimento', label: 'Alteração de Vencimento' },
  { value: 'troca_de_plano', label: 'Troca de Plano' },
  { value: 'outros', label: 'Qualquer / Outro' }
];

// Rótulo em português de um event_type (ex.: 'saw_offer' -> 'Viu a Oferta (LiveFlow)').
// Eventos desconhecidos viram texto legível ('evento_novo' -> 'Evento novo').
export const getEventLabel = (eventType, fallback = '') => {
  if (!eventType) return fallback;
  const found = EVENT_TYPES.find(e => e.value === eventType);
  if (found) return found.label;
  const text = String(eventType).replace(/_/g, ' ').trim().toLowerCase();
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : fallback;
};


export const PLATFORM_EVENT_TYPES = {
  hotmart:   ['compra_aprovada','compra_aprovada_ob','compra_concluida','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','pix_expirado','boleto_impresso','alteracao_vencimento','troca_de_plano','evento_aluno','inscricao','outros'],
  kiwify:    ['compra_aprovada','compra_aprovada_ob','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','boleto_impresso','assinatura_cancelada','assinatura_atrasada','assinatura_renovada','inscricao','outros'],
  eduzz:     ['compra_aprovada','cartao_recusado','reembolso','carrinho_abandonado','checkout_pre_populado','pix_gerado','boleto_impresso','evento_aluno','inscricao','outros'],
  ticto:     ['compra_aprovada','compra_aprovada_ob','compra_cancelada','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','boleto_impresso','assinatura_cancelada','assinatura_atrasada','assinatura_vencida','assinatura_renovada','inscricao','outros'],
  pepper:    ['compra_aprovada','compra_aprovada_com_ob','compra_cancelada','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','boleto_impresso','inscricao','outros'],
  braip:     ['compra_aprovada','compra_aprovada_com_ob','compra_cancelada','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','boleto_impresso','inscricao','outros'],
  kirvano:   ['compra_aprovada','compra_aprovada_com_ob','reembolso','checkout_pre_populado','pix_gerado','pix_expirado','inscricao','outros'],
  monetizze: ['compra_aprovada','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','assinatura_cancelada','assinatura_renovada','inscricao','outros'],
  cakto:     ['compra_aprovada','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','pix_expirado','boleto_impresso','assinatura_cancelada','assinatura_atrasada','assinatura_renovada','inscricao','outros'],
  guru:      ['compra_aprovada','compra_aprovada_com_ob','compra_aprovada_upsell','compra_cancelada','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','pix_expirado','boleto_impresso','boleto_expirado','assinatura_cancelada','assinatura_atrasada','assinatura_renovada','inscricao','outros'],
  lastlink:  ['compra_aprovada_upsell','compra_cancelada','compra_concluida','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','pix_expirado','boleto_impresso','boleto_expirado','assinatura_cancelada','assinatura_atrasada','assinatura_renovada','inscricao','outros'],
  hubla:     ['compra_aprovada','compra_cancelada','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','pix_expirado','boleto_impresso','boleto_expirado','assinatura_cancelada','assinatura_atrasada','assinatura_renovada','inscricao','outros'],
  greenn:    ['compra_aprovada','compra_aprovada_com_ob','compra_aprovada_upsell','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','pix_expirado','boleto_impresso','boleto_expirado','assinatura_cancelada','assinatura_atrasada','assinatura_renovada','inscricao','outros'],
  herospark: ['compra_aprovada','compra_aprovada_com_ob','compra_aprovada_upsell','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','pix_expirado','boleto_expirado','assinatura_cancelada','assinatura_atrasada','assinatura_renovada','inscricao','outros'],
  pagtrust:  ['compra_aprovada','compra_aprovada_ob','compra_cancelada','cartao_recusado','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','pix_expirado','boleto_impresso','inscricao','outros'],
  elementor: ['form_submission','checkout_pre_populado','inscricao','outros'],
  formulario_personalizado: ['formulario','form_submission','inscricao','booking_reminder_morning','booking_reminder_before_meeting','outros'],
  yayforms:  ['formulario','form_submission','inscricao','outros'],
  checkout_jords: ['compra_aprovada','cartao_recusado','compra_cancelada','reembolso','chargeback','carrinho_abandonado','checkout_pre_populado','pix_gerado','pix_expirado','boleto_impresso','inscricao','outros'],
  zapgroup:  ['voto_enquete','lead_extraido','compra_aprovada','carrinho_abandonado','checkout_pre_populado','inscricao','outros'],
  bussola_quiz: ['leitura_concluida','quiz_oferta','checkout_pre_populado','compra_aprovada','carrinho_abandonado','inscricao','outros'],
  quiz_bussola: ['leitura_concluida','quiz_oferta','checkout_pre_populado','compra_aprovada','carrinho_abandonado','inscricao','outros'],
  liveflow:  ['lead_registered','saw_offer','clicked_offer','clicked_whatsapp','watched_end','sent_chat_message','outros'],
  outra:     ['compra_aprovada','cartao_recusado','reembolso','carrinho_abandonado','checkout_pre_populado','pix_gerado','boleto_impresso','inscricao','outros'],
};

export const HEADER_VAR_OPTIONS = [
  { value: 'checkout_url', label: 'URL do Checkout (Dinâmico)' },
  { value: 'pix_qrcode', label: 'QR Code Pix (Dinâmico)' },
  { value: 'product_image', label: 'Imagem do Produto (Dinâmico)' },
  { value: 'bussola_pdf_auto', label: 'PDF Automático da Leitura (Bússola Quiz)' },
  { value: 'bussola_cover_auto', label: 'Capa Visual Automática (Bússola Quiz - Imagem)' },
  { value: 'custom', label: 'URL Estática / Outro Campo' },
];

export const BODY_VAR_OPTIONS = [
  { value: 'name', label: 'Nome do Contato' },
  { value: 'first_name', label: 'Primeiro Nome do Contato' },
  { value: 'phone', label: 'Telefone' },
  { value: 'email', label: 'E-mail' },
  { value: 'product_name', label: 'Nome do Produto / Grupo' },
  { value: 'price', label: 'Valor da Compra (R$)' },
  { value: 'payment_method', label: 'Método de Pagamento' },
  { value: 'status', label: 'Status do Pedido (Ex: Abandoned)' },
  { value: 'checkout_url', label: 'URL do Checkout / Boleto / Pix' },
  { value: 'pix_qrcode', label: 'QR Code Pix (Copia e Cola)' },
  { value: 'titulo_enquete', label: '[ZapGroup] Título da Enquete' },
  { value: 'opcao_marcada', label: '[ZapGroup] Opção Marcada na Enquete' },
  { value: 'opcoes_marcadas', label: '[ZapGroup] Todas Opções Marcadas' },
  { value: 'mensagem', label: '[Quiz] Mensagem / Leitura Formatada' },
  { value: 'bussola_pdf_url', label: '[Quiz] Link do PDF da Leitura' },
  { value: 'leitura_id', label: '[Quiz] ID da Leitura' },
  { value: 'nascimento_data', label: '[Quiz] Data de Nascimento (DD/MM/AAAA)' },
  { value: 'nascimento_hora', label: '[Quiz] Hora de Nascimento (HH:MM)' },
  { value: 'nascimento_completo', label: '[Quiz] Nascimento Completo' },
  { value: 'cidade', label: '[Quiz] Cidade Completa (Ex: São Paulo - SP)' },
  { value: 'cidade_nome', label: '[Quiz] Nome da Cidade' },
  { value: 'cidade_uf', label: '[Quiz] UF / Estado' },
  { value: 'quiz_area', label: '[Quiz] Área (Ex: dinheiro)' },
  { value: 'quiz_espelho', label: '[Quiz] Espelho do Quiz' },
  { value: 'carta_titulo', label: '[Quiz] Título da Carta' },
  { value: 'carta_destaque', label: '[Quiz] Destaque da Carta' },
  { value: 'estrelas', label: '[Quiz] Avaliação / Estrelas (1 a 5)' },
  { value: 'feedback_estrelas', label: '[Quiz] Feedback Estrelas (1 a 5)' },
  { value: 'feedback_pulou', label: '[Quiz] Pulou Avaliação (Sim / Não)' },
  { value: 'buyer.name', label: '[Hotmart] Nome Completo' },
  { value: 'Customer.full_name', label: '[Kiwify] Nome Completo' },
  { value: 'form_id', label: '[Formulário] ID do Formulário' },
  { value: 'form_slug', label: '[Formulário] Slug do Formulário' },
  { value: 'form_title', label: '[Formulário] Título do Formulário' },
  { value: 'formatted_datetime', label: '[Agendamento] Data/Hora da Reunião' },
  { value: 'scheduled_for', label: '[Agendamento] Horário do Lembrete' },
  { value: 'reminder_label', label: '[Agendamento] Descrição do Lembrete' },
  { value: 'minutes_before', label: '[Agendamento] Minutos Antes da Reunião' },
  { value: 'scheduled_datetime', label: '[Agendamento] Data/Hora ISO da Reunião' },
  { value: 'response_id', label: '[YayForms] ID da Resposta' },
  { value: 'investimento', label: '[YayForms] Faixa de Investimento' },
  { value: 'link_cadastro', label: 'Link de Cadastro / Convite (Área de Membros)' },
  { value: 'link_bussola', label: 'Link do Convite (App Bússola Astrológica)' },
  { value: 'order.order_code', label: '[Checkout Jords] Código do Pedido' },
  { value: 'order.crypto_currency', label: '[Checkout Jords] Moeda Cripto (Ex: USDT)' },
  { value: 'order.crypto_amount', label: '[Checkout Jords] Valor Cripto' },
  { value: 'order.crypto_network', label: '[Checkout Jords] Rede Cripto (Ex: Polygon)' },
  { value: 'order.crypto_wallet_address', label: '[Checkout Jords] Endereço da Carteira' },
  { value: 'order.gateway_name', label: '[Checkout Jords] Gateway de Pagamento' },
  { value: 'webinar_title', label: '[LiveFlow] Título do Webinário' },
  { value: 'webinar_slug', label: '[LiveFlow] Slug do Webinário' },
  { value: 'webinar_id', label: '[LiveFlow] ID do Webinário' },
  { value: 'watch_time_formatted', label: '[LiveFlow] Tempo Assistido (MM:SS)' },
  { value: 'watch_time_seconds', label: '[LiveFlow] Tempo Assistido (Segundos)' },
  { value: 'chat_message', label: '[LiveFlow] Mensagem no Chat' },
  { value: 'status_label', label: '[LiveFlow] Descrição do Status' },
  { value: 'utm_source', label: '[LiveFlow] Origem (UTM Source)' },
  { value: 'saw_offer', label: '[LiveFlow] Viu a Oferta (Sim / Não)' },
  { value: 'clicked_offer', label: '[LiveFlow] Clicou na Oferta (Sim / Não)' },
  { value: 'clicked_whatsapp', label: '[LiveFlow] Clicou no WhatsApp (Sim / Não)' },
  { value: 'custom', label: 'Campo Personalizado / Fixo' },
];

export const BUSSOLA_FEEDBACK_OPTIONS = [
  { value: '', label: 'Qualquer Avaliação (Padrão - Todos)' },
  { value: 'skipped', label: 'Pulou Avaliação (Sem nota / Ignorado)' },
  { value: '5', label: '5 Estrelas (⭐⭐⭐⭐⭐)' },
  { value: '4', label: '4 Estrelas (⭐⭐⭐⭐)' },
  { value: '3', label: '3 Estrelas (⭐⭐⭐)' },
  { value: '2', label: '2 Estrelas (⭐⭐)' },
  { value: '1', label: '1 Estrela (⭐)' },
];

// Helper para normalizar chatwoot_label para sempre ser um array limpo de strings simples.
export const normalizeChatwootLabel = (value, depth = 0) => {
  if (depth > 10) return []; // prevent infinite recursion
  if (!value) return [];

  // Se for um array, processa cada elemento
  if (Array.isArray(value)) {
    const result = [];
    for (const item of value) {
      const normalized = normalizeChatwootLabel(item, depth + 1);
      result.push(...normalized);
    }
    // Filtra apenas strings simples (sem JSON chars), deduplica
    return [...new Set(result.filter(v => v && typeof v === 'string' && !v.startsWith('[') && !v.startsWith('{') && !v.startsWith('"')))];
  }

  // Se for uma string, tenta desempacotar
  if (typeof value === 'string') {
    const trimmed = value.trim();

    // Tenta fazer JSON.parse se parecido com JSON
    if (trimmed.startsWith('[') || trimmed.startsWith('"')) {
      try {
        const parsed = JSON.parse(trimmed);
        return normalizeChatwootLabel(parsed, depth + 1);
      } catch {
        // Se falhou, tenta remover artefatos e usar como string simples
        const cleaned = trimmed.replace(/^\[|\]$/g, '').replace(/^"|"$/g, '').trim();
        if (cleaned && !cleaned.startsWith('[')) return [cleaned];
        return [];
      }
    }

    // String simples, retorna diretamente
    if (trimmed) return [trimmed];
  }

  return [];
};

export const findPathInObject = (obj, targetKey, currentPath = "") => {
  if (!obj || typeof obj !== 'object') return null;
  for (const key in obj) {
    const newPath = currentPath ? `${currentPath}.${key}` : key;
    if (key === targetKey) return newPath;
    if (typeof obj[key] === 'object') {
      const found = findPathInObject(obj[key], targetKey, newPath);
      if (found) return found;
    }
  }
  return null;
};
