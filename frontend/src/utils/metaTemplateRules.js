/**
 * Regras da Meta (WhatsApp Cloud API) para valores de variáveis de template.
 * - Parâmetro não pode ter quebra de linha, tab nem mais de 4 espaços seguidos (erro 132018).
 * - Corpo final (com as variáveis preenchidas) tem no máximo 1.024 caracteres.
 */

export const META_BODY_MAX_CHARS = 1024;

const INVALID_FORMAT_REGEX = /[\r\n\t]| {5,}/;

export const hasInvalidMetaFormat = (val) => {
    if (val === null || val === undefined) return false;
    return INVALID_FORMAT_REGEX.test(String(val));
};

// Troca quebras de linha/tabs por espaço e junta espaços repetidos
export const fixMetaFormat = (val) => {
    if (val === null || val === undefined) return val;
    return String(val).replace(/[\r\n\t]+/g, ' ').replace(/ {2,}/g, ' ').trim();
};

/**
 * Tamanho do corpo final para um contato.
 * getValue(key) devolve o valor da variável BODY_n (contato ou valor global).
 */
export const computeBodyLength = (bodyText, getValue) => {
    if (!bodyText) return 0;
    const filled = String(bodyText).replace(/\{\{(\d+)\}\}/g, (_, n) => {
        const v = getValue(`BODY_${parseInt(n, 10) - 1}`);
        return v === null || v === undefined ? '' : String(v);
    });
    return Array.from(filled).length;
};

/**
 * Problema da Meta numa célula da tabela (ou null).
 * column.bodyText vem de extractTemplateVariables para variáveis do corpo.
 */
export const getMetaCellIssue = (contact, column) => {
    const val = contact?.vars?.[column.key];
    if (hasInvalidMetaFormat(val)) {
        return 'Tem quebra de linha, tab ou mais de 4 espaços seguidos: a Meta recusa o envio (erro 132018).';
    }
    if (column.bodyText) {
        const len = computeBodyLength(column.bodyText, (k) => contact?.vars?.[k]);
        if (len > META_BODY_MAX_CHARS) {
            return `A mensagem final ficaria com ${len} caracteres (máximo da Meta: ${META_BODY_MAX_CHARS}). Encurte o valor.`;
        }
    }
    return null;
};

export const contactHasMetaIssue = (contact, columns = []) =>
    columns.some(col => getMetaCellIssue(contact, col) !== null);
