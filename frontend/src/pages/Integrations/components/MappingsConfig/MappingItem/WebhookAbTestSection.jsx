import React, { useState } from 'react';
import AbTestConfigSection from '../../../../../components/BulkSender/steps/AbTestConfigSection';
import WebhookAbStatsModal from './WebhookAbStatsModal';

export default function WebhookAbTestSection({
  mapping,
  mIndex,
  updateMapping,
  templates = [],
}) {
  const [statsOpen, setStatsOpen] = useState(false);

  const abCfg = mapping.ab_test_config;
  const abEnabled = Boolean(abCfg?.enabled);
  const abVariants = Array.isArray(abCfg?.variants) && abCfg.variants.length >= 2
    ? abCfg.variants
    : [
        { key: 'A', template_name: mapping.template_name || '', language: mapping.template_language || 'pt_BR', weight: 50, params: {} },
        { key: 'B', template_name: '', language: 'pt_BR', weight: 50, params: {} },
      ];
  const utilityGuardEnabled =
    mapping.abort_on_utility_to_marketing !== undefined
      ? Boolean(mapping.abort_on_utility_to_marketing)
      : true;

  const handleToggleAb = () => {
    if (abEnabled) {
      updateMapping(mIndex, 'ab_test_config', null);
    } else {
      const initialVariants = [
        { key: 'A', template_name: mapping.template_name || '', language: mapping.template_language || 'pt_BR', weight: 50, params: {} },
        { key: 'B', template_name: '', language: 'pt_BR', weight: 50, params: {} },
      ];
      updateMapping(mIndex, 'ab_test_config', { enabled: true, variants: initialVariants });
    }
  };

  const handleSetVariants = (nextVariantsOrUpdater) => {
    const resolved = typeof nextVariantsOrUpdater === 'function'
      ? nextVariantsOrUpdater(abVariants)
      : nextVariantsOrUpdater;
    const enriched = (resolved || []).map((v) => {
      const tplObj = templates.find((t) => t.name === v.template_name);
      const prev = abVariants.find((p) => p.key === v.key);
      const next = {
        ...v,
        category: tplObj?.category || v.category || 'MARKETING',
      };
      // Trocou o template da variante: o mapeamento de variáveis antigo não serve mais
      if (prev && prev.template_name !== v.template_name) delete next.variables_mapping;
      return next;
    });
    const firstTplName = enriched[0]?.template_name;
    const firstTplObj = templates.find((t) => t.name === firstTplName);
    updateMapping(mIndex, {
      ab_test_config: { enabled: true, variants: enriched },
      ...(firstTplName ? { template_name: firstTplName, template_id: firstTplObj?.id || mapping.template_id } : {}),
    });
  };

  const hasSavedMappingId = Boolean(mapping.id && Number(mapping.id) > 0 && Number(mapping.id) < 1_000_000_000);

  return (
    <div className="pt-3 border-t border-gray-100 dark:border-white/5 space-y-3" data-testid="webhook-ab-section">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-[11px] font-black text-indigo-400 uppercase tracking-wider">
            🧪 Teste A/B de Templates (Failover)
          </span>
          {abEnabled && hasSavedMappingId && (
            <button
              type="button"
              data-testid="webhook-ab-open-stats-btn"
              onClick={() => setStatsOpen(true)}
              className="px-2.5 py-1 rounded-lg bg-indigo-500/15 hover:bg-indigo-500/25 text-indigo-300 border border-indigo-500/30 text-[10px] font-black uppercase tracking-wider transition-all"
            >
              📊 Ver Placar A/B
            </button>
          )}
        </div>

        <button
          type="button"
          data-testid="webhook-ab-toggle-btn"
          onClick={handleToggleAb}
          className={`px-3 py-1.5 rounded-xl border text-[10px] font-black uppercase tracking-wider transition-all ${
            abEnabled
              ? 'bg-indigo-500/20 text-indigo-300 border-indigo-400/50'
              : 'bg-white/5 text-slate-400 border-white/10 hover:text-white'
          }`}
        >
          {abEnabled ? 'Ativado' : 'Ativar Teste A/B'}
        </button>
      </div>

      {abEnabled && (
        <>
          <AbTestConfigSection
            templates={templates}
            abVariants={abVariants}
            setAbVariants={handleSetVariants}
          />

          <div className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl bg-amber-500/10 border border-amber-500/25">
            <span className="text-[11px] font-bold text-amber-300">
              🛡️ Proteção Utilidade → Marketing (pausa variante de Utilidade se virar Marketing)
            </span>
            <button
              type="button"
              data-testid="webhook-utility-guard-toggle-btn"
              onClick={() => updateMapping(mIndex, 'abort_on_utility_to_marketing', !utilityGuardEnabled)}
              className={`px-3 py-1 rounded-lg border text-[10px] font-black uppercase tracking-wider ${
                utilityGuardEnabled
                  ? 'bg-amber-500/20 text-amber-200 border-amber-400/50'
                  : 'bg-slate-900/70 text-slate-400 border-white/10'
              }`}
            >
              {utilityGuardEnabled ? 'Ativada' : 'Desativada'}
            </button>
          </div>
        </>
      )}

      {hasSavedMappingId && (
        <WebhookAbStatsModal
          isOpen={statsOpen}
          onClose={() => setStatsOpen(false)}
          mappingId={mapping.id}
        />
      )}
    </div>
  );
}
