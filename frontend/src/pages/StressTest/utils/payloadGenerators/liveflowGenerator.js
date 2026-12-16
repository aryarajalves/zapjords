import { getFakeContactData } from './common';

const LIVEFLOW_STATUS = {
    lead_registered: { status: 'inscrito', label: 'Novo inscrito' },
    saw_offer: { status: 'viu_a_oferta', label: 'Viu a oferta' },
    clicked_offer: { status: 'clicou_na_oferta', label: 'Clicou na oferta' },
    clicked_whatsapp: { status: 'clicou_no_whatsapp', label: 'Clicou no WhatsApp' },
    watched_end: { status: 'assistiu_ate_o_final', label: 'Chegou ao final do vídeo' },
    sent_chat_message: { status: 'enviou_mensagem_chat', label: 'Enviou mensagem no chat' },
};

// Payload no formato real do LiveFlow (dados do lead dentro de "lead").
// Não envia "test": true, senão o parser registra só no histórico e não dispara.
export function generateLiveflowPayload(eventType, index) {
    const { i, name, email, phone } = getFakeContactData(index);
    const info = LIVEFLOW_STATUS[eventType] || LIVEFLOW_STATUS.lead_registered;
    const payload = {
        event: eventType,
        status: info.status,
        status_label: info.label,
        test: false,
        lead: {
            id: i,
            name,
            email,
            phone,
            utm_source: 'teste_escala',
            saw_offer: ['saw_offer', 'clicked_offer', 'clicked_whatsapp', 'watched_end'].includes(eventType),
            clicked_offer: eventType === 'clicked_offer',
            clicked_whatsapp: eventType === 'clicked_whatsapp',
            watch_time_seconds: 645,
            watch_time_formatted: '10:45',
        },
        webinar: { id: 1, slug: 'webinario-scale-test', title: 'Webinário Scale Test' },
        timestamp: new Date().toISOString(),
    };
    if (eventType === 'sent_chat_message') {
        payload.extra = { chat_message: 'Mensagem de teste de escala' };
    }
    return payload;
}
