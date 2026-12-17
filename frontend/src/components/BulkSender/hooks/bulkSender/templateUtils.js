/**
 * Utilitários para inspeção de variáveis e botões de templates WhatsApp.
 */

export const extractTemplateButtons = (templateObj) => {
    if (!templateObj?.components) return [];
    const buttonsComp = templateObj.components.find(c => c.type === 'BUTTONS');
    if (!buttonsComp?.buttons) return [];
    // Filtra botões que NÃO sejam do tipo URL ou PHONE (ou seja, apenas os QUICK_REPLY/REPLY)
    return buttonsComp.buttons
        .filter(b => b.type !== 'URL' && b.type !== 'PHONE')
        .map(b => b.text)
        .filter(Boolean);
};

export const extractTemplateVariables = (templateObj) => {
    if (!templateObj) return [];
    const vars = [];
    
    // 1. Mídia no cabeçalho (IMAGE, VIDEO, DOCUMENT)
    const headerComp = templateObj.components?.find(c => c.type === 'HEADER');
    if (headerComp && ['IMAGE', 'VIDEO', 'DOCUMENT'].includes(headerComp.format)) {
        let mediaTypeLabel = 'Arquivo';
        if (headerComp.format === 'IMAGE') mediaTypeLabel = 'Imagem';
        else if (headerComp.format === 'VIDEO') mediaTypeLabel = 'Vídeo';
        else if (headerComp.format === 'DOCUMENT') mediaTypeLabel = 'Documento';

        vars.push({
            key: 'HEADER_0',
            label: `Link do Cabeçalho (${mediaTypeLabel})`
        });
    }
    
    // 2. Variáveis do Corpo
    const bodyComp = templateObj.components?.find(c => c.type === 'BODY');
    if (bodyComp && bodyComp.text) {
        const matches = bodyComp.text.match(/\{\{\d+\}\}/g);
        if (matches) {
            const uniqueMatches = [...new Set(matches)];
            uniqueMatches.forEach(match => {
                vars.push({
                    key: `BODY_${parseInt(match.replace(/[{}]/g, '')) - 1}`,
                    label: match,
                    // Texto do corpo: usado para avisar quando a mensagem final passa do limite da Meta
                    bodyText: bodyComp.text
                });
            });
        }
    }
    
    return vars;
};

/**
 * Unifica todas as variáveis necessárias de todas as variantes ativas do Teste A/B.
 * Ignora HEADER_0 de uma variante caso ela já possua mídia configurada em params.HEADER_0.
 */
export const extractAbCombinedVariables = (abVariants = [], templates = []) => {
    const byKey = new Map();

    (abVariants || []).forEach((variant, idx) => {
        if (!variant?.template_name) return;
        const tplObj = (templates || []).find((t) => t.name === variant.template_name);
        if (!tplObj) return;

        const varKeyLabel = variant.key || ['A', 'B', 'C', 'D'][idx] || String(idx + 1);
        const variantVars = extractTemplateVariables(tplObj);

        variantVars.forEach((v) => {
            if (v.key === 'HEADER_0' && variant.params?.HEADER_0) {
                return;
            }
            if (!byKey.has(v.key)) {
                byKey.set(v.key, {
                    key: v.key,
                    baseLabel: v.label,
                    variants: [varKeyLabel],
                });
            } else {
                const entry = byKey.get(v.key);
                if (!entry.variants.includes(varKeyLabel)) {
                    entry.variants.push(varKeyLabel);
                }
            }
        });
    });

    return Array.from(byKey.values()).map((entry) => ({
        key: entry.key,
        label: `${entry.baseLabel} (Var. ${entry.variants.join(', ')})`,
    }));
};
