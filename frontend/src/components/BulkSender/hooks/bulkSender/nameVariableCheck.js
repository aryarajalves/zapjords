/**
 * Detecta contatos que receberiam o nome em branco: a variável usa {{nome}}/{{primeiro_nome}}
 * (ou o atalho "1"), mas o contato não tem nome. Espelha a regra do backend
 * (_resolve_dynamic_text_var), que troca o vazio por um espaço em branco.
 */
const NAME_TOKENS = ['{{nome}}', '{{name}}', '{{primeiro_nome}}', '{{first_name}}'];

const usesContactName = (value) => {
    const str = String(value ?? '').trim();
    if (str === '1') return true;
    const lower = str.toLowerCase();
    return NAME_TOKENS.some(token => lower.includes(token));
};

export const getContactName = (contact) => {
    const raw = String(contact?.name ?? '').trim();
    const phoneDigits = String(contact?.phone ?? '').replace(/\D/g, '');
    const rawDigits = raw.replace(/\D/g, '');
    const isPlaceholder = !raw
        || raw === '1'
        || (raw.startsWith('{{') && raw.endsWith('}}'))
        || (rawDigits && rawDigits === phoneDigits);
    const name = isPlaceholder ? '' : raw;
    return name || String(contact?.vars?.nome ?? contact?.vars?.name ?? '').trim();
};

/**
 * Retorna [{ label, count }] das variáveis que sairiam sem nome em algum contato.
 */
export const findMissingNameVars = (reqVars = [], contacts = [], globalParams = {}) => {
    const result = [];
    for (const v of reqVars) {
        let count = 0;
        for (const c of contacts) {
            const own = c.vars ? c.vars[v.key] : undefined;
            const value = own !== undefined && own !== null && String(own).trim() !== '' ? own : globalParams[v.key];
            if (usesContactName(value) && !getContactName(c)) count++;
        }
        if (count > 0) result.push({ label: v.label, count });
    }
    return result;
};
