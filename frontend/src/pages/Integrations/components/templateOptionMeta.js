/**
 * Extrai metadados visuais de um template WhatsApp (categoria, variáveis, botões e mídia)
 * para exibição de ícones/badges nos dropdowns de seleção de templates.
 */
export function buildTemplateOption(t) {
  const components = Array.isArray(t?.components) ? t.components : [];
  let varsCount = 0;
  let mediaType = null;
  let buttonsCount = 0;

  components.forEach((comp) => {
    const typeUpper = String(comp?.type || '').toUpperCase();
    if (typeUpper === 'HEADER') {
      const fmt = String(comp?.format || '').toUpperCase();
      if (['IMAGE', 'VIDEO', 'DOCUMENT'].includes(fmt)) {
        mediaType = fmt;
      } else if (fmt === 'TEXT' && comp?.text) {
        const matches = comp.text.match(/\{\{\d+\}\}/g) || [];
        varsCount += new Set(matches).size;
      }
    }
    if (typeUpper === 'BODY' && comp?.text) {
      const matches = comp.text.match(/\{\{\d+\}\}/g) || [];
      varsCount += new Set(matches).size;
    }
    if (typeUpper === 'BUTTONS' && Array.isArray(comp?.buttons)) {
      buttonsCount = comp.buttons.length;
      comp.buttons.forEach((btn) => {
        if (String(btn?.type || '').toUpperCase() === 'URL' && btn?.url && btn.url.includes('{{')) {
          const matches = btn.url.match(/\{\{\d+\}\}/g) || [];
          varsCount += new Set(matches).size;
        }
      });
    }
  });

  const rawCategory = String(t?.category || '').toUpperCase();
  const category = rawCategory === 'UTILITY'
    ? 'UTILITY'
    : rawCategory === 'AUTHENTICATION'
      ? 'AUTHENTICATION'
      : rawCategory === 'MARKETING'
        ? 'MARKETING'
        : null;

  return {
    value: t.id,
    label: t.name,
    tags: t.tags,
    is_pinned: t.is_pinned,
    templateMeta: {
      category,
      varsCount,
      buttonsCount,
      mediaType,
    },
  };
}
