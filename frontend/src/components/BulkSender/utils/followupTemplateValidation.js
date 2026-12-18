/**
 * Extrai e valida mídia e variáveis de texto obrigatórias de um template de Follow-up.
 */

export function getFollowupTemplateRequirements(templateObj) {
    if (!templateObj || !Array.isArray(templateObj.components)) {
        return { mediaFormat: null, textVariables: [] };
    }

    let mediaFormat = null;
    const textVariables = [];

    const headerComp = templateObj.components.find((c) => c.type === 'HEADER');
    if (headerComp) {
        if (['IMAGE', 'VIDEO', 'DOCUMENT'].includes(headerComp.format)) {
            mediaFormat = headerComp.format;
        } else if (headerComp.format === 'TEXT' && headerComp.text) {
            const matches = [...new Set(headerComp.text.match(/\{\{\d+\}\}/g) || [])];
            matches.forEach((m) => {
                const idx = parseInt(m.replace(/\D/g, ''), 10) - 1;
                textVariables.push({ key: `HEADER_${idx}`, label: `Cabeçalho ${m}` });
            });
        }
    }

    const bodyComp = templateObj.components.find((c) => c.type === 'BODY');
    if (bodyComp?.text) {
        const matches = [...new Set(bodyComp.text.match(/\{\{\d+\}\}/g) || [])];
        matches.forEach((m) => {
            const idx = parseInt(m.replace(/\D/g, ''), 10) - 1;
            textVariables.push({ key: `BODY_${idx}`, label: m });
        });
    }

    const buttonsComp = templateObj.components.find((c) => c.type === 'BUTTONS');
    if (Array.isArray(buttonsComp?.buttons)) {
        buttonsComp.buttons.forEach((btn, idx) => {
            if (btn?.type === 'URL' && btn.url?.includes('{{1}}')) {
                textVariables.push({ key: `BUTTONS_${idx}`, label: `URL do botão "${btn.text || idx + 1}"` });
            }
        });
    }

    return { mediaFormat, textVariables };
}

export function validateFollowupStepConfig(followup, templateObj, stepLabel = '') {
    const prefix = stepLabel ? `${stepLabel}: ` : '';
    const params = followup?.template_params || {};
    const { mediaFormat, textVariables } = getFollowupTemplateRequirements(templateObj);

    if (mediaFormat && !String(params.HEADER_0 || '').trim()) {
        const mediaLabel =
            mediaFormat === 'VIDEO' ? 'vídeo' : mediaFormat === 'IMAGE' ? 'imagem' : 'documento';
        return `${prefix}Envie ou selecione o ${mediaLabel} obrigatório do cabeçalho do template.`;
    }

    for (const v of textVariables) {
        if (!String(params[v.key] || '').trim()) {
            return `${prefix}Preencha a variável obrigatória ${v.label} do template.`;
        }
    }

    return null;
}
