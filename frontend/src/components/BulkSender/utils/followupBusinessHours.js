// Horário comercial da Sequência de Follow-up.
// Dias no padrão do backend (Python weekday): 0 = Segunda ... 6 = Domingo.

export const WEEK_DAYS = [
    { id: 0, label: 'Seg' },
    { id: 1, label: 'Ter' },
    { id: 2, label: 'Qua' },
    { id: 3, label: 'Qui' },
    { id: 4, label: 'Sex' },
    { id: 5, label: 'Sáb' },
    { id: 6, label: 'Dom' }
];

export const DEFAULT_FOLLOWUP_BUSINESS_HOURS = {
    enabled: false,
    start: '08:00',
    end: '18:00',
    days: [0, 1, 2, 3, 4, 5, 6]
};

const toMinutes = (hhmm) => {
    const [h, m] = String(hhmm || '').split(':').map(Number);
    if (Number.isNaN(h) || Number.isNaN(m)) return null;
    return h * 60 + m;
};

// Retorna a mensagem de erro, ou null se a configuração for válida (ou estiver desligada)
export function validateBusinessHours(bh) {
    if (!bh || !bh.enabled) return null;
    const start = toMinutes(bh.start);
    const end = toMinutes(bh.end);
    if (start === null || end === null) return 'Informe o início e o fim do horário comercial.';
    if (start >= end) return 'O fim do horário comercial precisa ser depois do início.';
    if (!Array.isArray(bh.days) || bh.days.length === 0) return 'Escolha pelo menos um dia da semana no horário comercial.';
    return null;
}

export function toggleBusinessDay(days = [], dayId) {
    return days.includes(dayId)
        ? days.filter((d) => d !== dayId)
        : [...days, dayId].sort((a, b) => a - b);
}
