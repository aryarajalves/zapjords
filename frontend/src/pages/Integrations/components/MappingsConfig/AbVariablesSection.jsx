import React from 'react';
import { FiCopy, FiAlertTriangle, FiCheckCircle } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import VariablesSection from './VariablesSection';
import {
  countUnmapped,
  copyMappingFromA,
  findTemplateByName,
  getTemplateVarsFromTpl,
  getVariantVariablesMapping,
} from './abVariablesUtils';

const VARIANT_COLORS = {
  A: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  B: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
  C: 'bg-purple-500/15 text-purple-400 border-purple-500/30',
  D: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
};

/**
 * Aba Variáveis com o Teste A/B ligado: uma seção por variante, cada uma com as
 * variáveis detectadas no próprio template. A Variante A edita o mapeamento
 * principal do gatilho; B, C e D editam o mapeamento salvo na própria variante.
 */
export default function AbVariablesSection({
  mapping,
  mIndex,
  updateMapping,
  updateVariable,
  addVariable,
  removeVariable,
  customFieldsMapping,
  templates = [],
}) {
  const variants = mapping.ab_test_config?.variants || [];
  const tplA = findTemplateByName(templates, variants[0]?.template_name);

  const setVariantVars = (vIdx, nextVars) => {
    const cfg = mapping.ab_test_config || {};
    updateMapping(mIndex, 'ab_test_config', {
      ...cfg,
      variants: (cfg.variants || []).map((v, i) => (i === vIdx ? { ...v, variables_mapping: nextVars } : v)),
    });
  };

  // Adaptadores: a VariablesSection opera sobre "mapping.variables_mapping";
  // para B/C/D apontamos essas operações para a lista da própria variante.
  const buildVariantHandlers = (vIdx, currentVars) => ({
    updateMapping: (_mIdx, field, value) => {
      if (field === 'variables_mapping') setVariantVars(vIdx, value);
      else updateMapping(mIndex, field, value);
    },
    updateVariable: (_mIdx, varIdx, field, value) => {
      const next = [...currentVars];
      next[varIdx] = { ...next[varIdx], [field]: value };
      setVariantVars(vIdx, next);
    },
    addVariable: () => setVariantVars(vIdx, [...currentVars, { key: '', value: '', type: 'body' }]),
    removeVariable: (_mIdx, varIdx) => {
      const next = [...currentVars];
      next.splice(varIdx, 1);
      setVariantVars(vIdx, next);
    },
  });

  const handleCopyFromA = (vIdx, targetTpl) => {
    const copied = copyMappingFromA(mapping.variables_mapping, targetTpl, tplA);
    setVariantVars(vIdx, copied);
    toast.success(`Mapeamento da Variante A copiado (${copied.length} campo(s)).`);
  };

  return (
    <div className="space-y-5" data-testid="ab-variables-section">
      <p className="text-[11px] text-indigo-300 bg-indigo-500/10 border border-indigo-500/20 rounded-xl px-4 py-3 leading-relaxed">
        🧪 Teste A/B ativo: cada variante usa o próprio template, então mapeie as variáveis de cada uma.
      </p>

      {variants.map((variant, vIdx) => {
        const key = String(variant.key || '').toUpperCase();
        const tpl = findTemplateByName(templates, variant.template_name);
        const varsMapping = getVariantVariablesMapping(mapping, variant);
        const missing = tpl ? countUnmapped(varsMapping, tpl) : 0;
        const isMain = key === 'A';
        const handlers = isMain
          ? { updateMapping, updateVariable, addVariable, removeVariable }
          : buildVariantHandlers(vIdx, varsMapping);

        return (
          <div
            key={key}
            data-testid={`ab-variables-variant-${key}`}
            className="rounded-2xl border border-gray-100 dark:border-white/10 bg-gray-50/40 dark:bg-slate-950/40 p-4 space-y-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <span className={`px-2.5 py-1 rounded-lg border text-[10px] font-black uppercase tracking-wider flex-shrink-0 ${VARIANT_COLORS[key] || VARIANT_COLORS.A}`}>
                  Var. {key}
                </span>
                <span className="text-xs font-bold text-gray-800 dark:text-white truncate" title={variant.template_name}>
                  {variant.template_name || 'Sem template'}
                </span>
                {tpl && (
                  missing > 0 ? (
                    <span
                      data-testid={`ab-variables-missing-${key}`}
                      className="flex items-center gap-1 text-[10px] font-black px-2 py-0.5 rounded-lg bg-amber-500/15 text-amber-400 border border-amber-500/30 flex-shrink-0"
                    >
                      <FiAlertTriangle size={11} /> {missing} sem mapear
                    </span>
                  ) : (
                    <span className="flex items-center gap-1 text-[10px] font-black px-2 py-0.5 rounded-lg bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex-shrink-0">
                      <FiCheckCircle size={11} /> Completo
                    </span>
                  )
                )}
              </div>

              {!isMain && tpl && (
                <button
                  type="button"
                  data-testid={`ab-variables-copy-a-${key}`}
                  onClick={() => handleCopyFromA(vIdx, tpl)}
                  title="Copia os campos da Variante A que existem neste template"
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-bold uppercase tracking-wider bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 transition-all cursor-pointer"
                >
                  <FiCopy size={12} /> Copiar mapeamento da A
                </button>
              )}
            </div>

            {tpl ? (
              <VariablesSection
                mapping={{ ...mapping, template_id: tpl.id, variables_mapping: varsMapping }}
                mIndex={mIndex}
                updateMapping={handlers.updateMapping}
                updateVariable={handlers.updateVariable}
                addVariable={handlers.addVariable}
                removeVariable={handlers.removeVariable}
                templateVars={getTemplateVarsFromTpl(tpl)}
                customFieldsMapping={customFieldsMapping}
                templates={templates}
              />
            ) : (
              <p className="text-[11px] text-gray-500 italic">
                Escolha o template desta variante na aba Disparo para mapear as variáveis.
              </p>
            )}
          </div>
        );
      })}
    </div>
  );
}
