// Utilitários do mapeamento de variáveis por variante no Teste A/B dos gatilhos.
// Regra: a Variante A usa o `variables_mapping` principal do gatilho; as demais
// guardam o próprio `variables_mapping` dentro de `ab_test_config.variants[i]`.

const MEDIA_FORMATS = ['IMAGE', 'VIDEO', 'DOCUMENT'];

const extractNumericVars = (text) => {
  const matches = String(text || '').match(/\{\{(\d+)\}\}/g);
  if (!matches) return [];
  return [...new Set(matches.map((m) => m.replace(/\{\{|\}\}/g, '')))];
};

/** Variáveis {{n}} do corpo e do cabeçalho de texto de um template. */
export function getTemplateVarsFromTpl(tpl) {
  if (!tpl) return [];
  const vars = [];
  extractNumericVars(tpl.body_text).forEach((v) =>
    vars.push({ key: v, type: 'body', label: `Corpo {{${v}}}` })
  );
  extractNumericVars(tpl.header_text).forEach((v) =>
    vars.push({ key: v, type: 'header_text', label: `Cabeçalho {{${v}}}` })
  );
  return vars.sort((a, b) => a.key - b.key);
}

export function getMediaHeaderFormat(tpl) {
  const header = tpl?.components?.find((c) => String(c?.type || '').toUpperCase() === 'HEADER');
  return header && MEDIA_FORMATS.includes(header.format) ? header.format : null;
}

export const isAbEnabled = (mapping) =>
  Boolean(mapping?.ab_test_config?.enabled) && Array.isArray(mapping?.ab_test_config?.variants);

export const findTemplateByName = (templates, name) =>
  (templates || []).find((t) => t && name && t.name === name);

/** Lista de variáveis (mapeamento) usada por uma variante. */
export function getVariantVariablesMapping(mapping, variant) {
  if (!variant || String(variant.key || '').toUpperCase() === 'A') return mapping?.variables_mapping || [];
  return Array.isArray(variant.variables_mapping) ? variant.variables_mapping : [];
}

const matchesTplVar = (entry, tplVar) =>
  entry.key === tplVar.key && (entry.type === tplVar.type || (tplVar.type === 'body' && !entry.type));

const hasValue = (entry) =>
  Boolean(entry && entry.value && (entry.value !== 'custom' || String(entry.custom_value || '').trim()));

/** Quantas variáveis/mídia do template ficaram sem mapeamento. */
export function countUnmapped(variablesMapping, tpl) {
  const list = Array.isArray(variablesMapping) ? variablesMapping : [];
  let missing = getTemplateVarsFromTpl(tpl).filter(
    (tv) => !hasValue(list.find((e) => matchesTplVar(e, tv)))
  ).length;
  if (getMediaHeaderFormat(tpl)) {
    const header = list.find((e) => e.type === 'header');
    if (!header || !(String(header.custom_value || '').trim() || (header.value && header.value !== 'custom'))) {
      missing += 1;
    }
  }
  return missing;
}

/** Total de variáveis detectadas somando todas as variantes (contador da aba). */
export function countAbTemplateVars(mapping, templates) {
  if (!isAbEnabled(mapping)) return 0;
  return mapping.ab_test_config.variants.reduce(
    (acc, v) => acc + getTemplateVarsFromTpl(findTemplateByName(templates, v.template_name)).length,
    0
  );
}

/** Variantes com variável sem mapear: [{ key, template_name, missing }]. */
export function findUnmappedAbVariants(mapping, templates) {
  if (!isAbEnabled(mapping)) return [];
  return mapping.ab_test_config.variants
    .map((variant) => {
      const tpl = findTemplateByName(templates, variant.template_name);
      if (!tpl) return null;
      const missing = countUnmapped(getVariantVariablesMapping(mapping, variant), tpl);
      return missing > 0 ? { key: variant.key, template_name: variant.template_name, missing } : null;
    })
    .filter(Boolean);
}

/**
 * Copia o mapeamento da Variante A para outra variante: só as variáveis que
 * existem no template de destino e a mídia do cabeçalho, se os dois templates
 * tiverem o mesmo tipo de mídia (imagem, vídeo ou documento).
 */
export function copyMappingFromA(mainMapping, targetTpl, sourceTpl) {
  const source = Array.isArray(mainMapping) ? mainMapping : [];
  const targetVars = getTemplateVarsFromTpl(targetTpl);
  const copied = source
    .filter((e) => e.type !== 'header' && targetVars.some((tv) => matchesTplVar(e, tv)))
    .map((e) => ({ ...e }));
  const targetMedia = getMediaHeaderFormat(targetTpl);
  if (targetMedia && targetMedia === getMediaHeaderFormat(sourceTpl)) {
    const header = source.find((e) => e.type === 'header');
    if (header) copied.push({ ...header });
  }
  return copied;
}
