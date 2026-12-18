// Formata uma data no padrão aceito por <input type="datetime-local"> (YYYY-MM-DDTHH:mm),
// usando o fuso do navegador. Não usar toISOString() aqui: ele converte para UTC e,
// no Brasil (UTC-3), faria o mínimo do seletor ficar 3h à frente do horário real.
export const toDateTimeLocalValue = (date = new Date()) => {
    const pad = (n) => String(n).padStart(2, '0');
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
};
