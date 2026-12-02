export const hasMetaVarIssue = (text) => {
    if (!text || !/\{\{\d+\}\}/.test(text)) return false;
    const t = text.trim();
    return /^\{\{\d+\}\}/.test(t) || /\{\{\d+\}\}[\s\W]*$/.test(t);
};

export const parseMetaDeleteCooldownSeconds = (detail = '') => {
    const msg = String(detail || '');
    if (!/sendo exclu[ií]d|em exclus[aã]o|being deleted|n[aã]o pode alterar a categoria|cannot change the category/i.test(msg)) {
        return 0;
    }
    if (/less than 1 minute|menos de 1 minuto/i.test(msg)) {
        return 60;
    }
    const minMatch = msg.match(/(\d+)\s*(?:minutes?|minutos?|mins?)/i);
    if (minMatch) {
        return Math.min(3600, Math.max(60, Number(minMatch[1]) * 60));
    }
    const secMatch = msg.match(/(\d+)\s*(?:seconds?|segundos?|secs?)/i);
    if (secMatch) {
        return Math.max(10, Number(secMatch[1]));
    }
    return 60;
};

export const formatCooldownTimer = (seconds) => {
    const safe = Math.max(0, Number(seconds) || 0);
    if (safe >= 60) {
        const mins = Math.floor(safe / 60);
        const secs = safe % 60;
        return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    }
    return `${safe}s`;
};
