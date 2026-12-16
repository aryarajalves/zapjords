import { getFakeContactData } from './common';

const hex = (n, len = 24) => n.toString(16).padStart(len, '0').slice(-len);

// Bússola Astrológica (Quiz): mesmo formato enviado pelo quiz, incluindo o bloco "data" de automação.
export function generateBussolaQuizPayload(eventType, index) {
    const { i, name, email, phone, ddd, phoneNum } = getFakeContactData(index);
    const now = new Date();
    const tipo = eventType === 'checkout_pre_populado' ? 'checkout_pre_populado' : 'leitura_concluida';
    const mensagem = `Olá, ${name.split(' ')[0]}! Aqui está a sua leitura da Bússola Astrológica (teste de escala).`;
    const whatsapp = `+55 (${ddd}) ${phoneNum.slice(0, 5)}-${phoneNum.slice(5)}`;
    return {
        event: tipo === 'checkout_pre_populado' ? 'PURCHASE_OUT_OF_SHOPPING_CART' : 'LEITURA_CONCLUIDA',
        tipo,
        origem: 'quiz_bussola',
        leitura_id: `${now.toISOString().slice(0, 10).replace(/-/g, '')}-${hex(i, 8)}`,
        data_hora_brasilia: now.toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo' }),
        nome_completo: name,
        whatsapp,
        phone: phone.replace('+', ''),
        email,
        nascimento: { ano: 1990, mes: 5, dia: 20, hora: 14, minuto: 30, precisao: 'exata' },
        cidade: { nome: 'São Paulo', uf: 'SP', lat: -23.5505, lng: -46.6333, tz: 'America/Sao_Paulo' },
        quiz: { area: 'dinheiro', espelho: 'Insegurança ao cobrar', quebra: 'sim' },
        mensagem,
        carta: {
            titulo: 'Leitura de teste de escala',
            destaque: 'Payload simulado pelo Teste de Escala.',
            identificacao: { elemento: 'fogo' },
            porta: { numero: 1 },
        },
        data: {
            buyer: { name, phone: whatsapp, email },
            custom_fields: {
                nome_completo: name,
                numero: whatsapp,
                email,
                mensagem,
                nascimento: { ano: 1990, mes: 5, dia: 20 },
                cidade: { nome: 'São Paulo' },
            },
        },
    };
}

// YayForms: resposta com "answers" indexado pelo id do campo (content/answerId/fieldTitle).
export function generateYayFormsPayload(eventType, index) {
    const { i, name, email, phone } = getFakeContactData(index);
    const now = new Date().toISOString();
    const answer = (n, fieldTitle, content, fieldDescription = '') => [
        `6a93b94${hex(n, 17)}`,
        { content, answerId: `6abd55${hex(i * 10 + n, 18)}`, fieldTitle, fieldDescription },
    ];
    return {
        response: {
            id: `6abd54${hex(i, 18)}`,
            formId: '6a93b311e15b56ba18088b62',
            userId: '6a8ca1ad8c3f06b5ab0bd103',
            formTitle: 'Formulário Scale Test',
            submittedAt: now,
            createdAt: now,
            answers: Object.fromEntries([
                answer(1, 'Qual é o seu nome completo? *', name),
                answer(2, 'Qual é o seu WhatsApp? *', phone, 'Inclua DDD + código do país, se necessário.'),
                answer(3, 'Qual é o seu e-mail? *', email),
                answer(4, 'Onde você mora atualmente? *', 'São Paulo', 'Cidade • Estado/Província • País'),
                answer(5, 'Qual área da sua vida mais pede transformação neste momento? *', ['Corpo e presença']),
            ]),
            geolocation: { city: 'São Paulo', state: 'SP', country_name: 'Brazil', country_code: 'BR', zipcode: '01000-000' },
            ipAddress: '127.0.0.1',
            browser: 'Chrome',
            deviceType: 'desktop',
            operatingSystem: 'Windows',
        },
    };
}

const FORM_EVENT = {
    formulario: 'form_submission',
    form_submission: 'form_submission',
};

// Formulário Personalizado: lista "answers" com question/answer + metadados do formulário.
// is_test fica false para o disparo não ser ignorado.
export function generateFormularioPersonalizadoPayload(eventType, index) {
    const { i, name, email, phone } = getFakeContactData(index);
    const now = new Date().toISOString();
    const event = FORM_EVENT[eventType] || eventType || 'form_submission';
    const payload = {
        event,
        answers: [
            { question: 'Qual é o seu nome completo?', answer: name },
            { question: 'Qual é o seu WhatsApp?', answer: phone },
            { question: 'Qual é o seu e-mail?', answer: email },
            { question: 'Qual a sua cidade?', answer: 'São Paulo' },
        ],
        form_id: 1,
        is_test: false,
        form_slug: 'scaletst',
        form_title: 'Formulário Scale Test',
        created_at: now,
    };
    if (event.startsWith('booking_reminder')) {
        const meeting = new Date(Date.now() + 2 * 3600 * 1000);
        payload.response_id = String(i);
        payload.reminder_type = event === 'booking_reminder_morning' ? 'morning' : 'before_meeting';
        payload.reminder_label = event === 'booking_reminder_morning' ? 'Lembrete da manhã' : 'Lembrete antes da reunião';
        payload.scheduled_for = meeting.toISOString();
        payload.scheduled_datetime = meeting.toISOString();
        payload.formatted_datetime = meeting.toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo' });
        payload.minutes_before = 30;
        payload.manual_dispatch = false;
        payload.dispatched_at = now;
    }
    return payload;
}
