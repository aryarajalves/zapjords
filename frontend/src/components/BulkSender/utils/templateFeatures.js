// Identifica o que um template da Meta contém: mídia no cabeçalho, botões e variáveis.

const MEDIA_FORMATS = ['IMAGE', 'VIDEO', 'DOCUMENT'];
const VAR_REGEX = /\{\{\s*([^}]+?)\s*\}\}/g;

const findComponent = (tpl, type) =>
    (tpl?.components || []).find((c) => String(c?.type || '').toUpperCase() === type);

export function getTemplateFeatures(tpl) {
    if (!tpl || !Array.isArray(tpl.components)) {
        return { media: null, buttons: [], variables: [] };
    }

    const header = findComponent(tpl, 'HEADER');
    const media = header && MEDIA_FORMATS.includes(header.format) ? header.format : null;

    const buttons = (findComponent(tpl, 'BUTTONS')?.buttons || [])
        .map((b) => b?.text)
        .filter(Boolean);

    const variables = [];
    const seen = new Set();
    const collect = (text) => {
        if (!text) return;
        for (const m of String(text).matchAll(VAR_REGEX)) {
            const key = `{{${m[1].trim()}}}`;
            if (!seen.has(key)) {
                seen.add(key);
                variables.push(key);
            }
        }
    };
    if (header?.format === 'TEXT') collect(header.text);
    collect(findComponent(tpl, 'BODY')?.text);
    (findComponent(tpl, 'BUTTONS')?.buttons || []).forEach((b, idx) => {
        if (b?.type === 'URL' && String(b?.url || '').includes('{{')) {
            const key = `URL do botão ${idx + 1}`;
            if (!seen.has(key)) {
                seen.add(key);
                variables.push(key);
            }
        }
    });

    return { media, buttons, variables };
}
