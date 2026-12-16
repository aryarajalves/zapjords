import React from 'react';
import { FiPlus, FiTrash2, FiRefreshCw, FiShield } from 'react-icons/fi';

const VARIANT_KEYS = ['A', 'B', 'C', 'D'];

const VARIANT_BADGE = {
  A: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  B: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
  C: 'bg-purple-500/15 text-purple-400 border-purple-500/30',
  D: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
};

export default function StressAbTestSection({
  abTestEnabled,
  setAbTestEnabled,
  abVariants = [],
  setAbVariants,
  abSimulateBlockMode = 'none',
  setAbSimulateBlockMode,
  abSimulateBlockAfter = 5,
  setAbSimulateBlockAfter,
}) {
  const totalWeight = abVariants.reduce((acc, v) => acc + (Number(v.weight) || 0), 0);
  const isTotalValid = Math.abs(totalWeight - 100) <= 1;

  const handleDivideEqually = () => {
    const count = abVariants.length || 2;
    const base = Math.floor(100 / count);
    const remainder = 100 - base * count;
    setAbVariants(
      abVariants.map((v, idx) => ({
        ...v,
        weight: base + (idx < remainder ? 1 : 0),
      }))
    );
  };

  const handleAddVariant = () => {
    if (abVariants.length >= 4) return;
    const nextKey = VARIANT_KEYS[abVariants.length];
    const nextList = [
      ...abVariants,
      { key: nextKey, template_name: `template_${nextKey.toLowerCase()}`, weight: 0 },
    ];
    const count = nextList.length;
    const base = Math.floor(100 / count);
    const remainder = 100 - base * count;
    setAbVariants(
      nextList.map((v, idx) => ({
        ...v,
        key: VARIANT_KEYS[idx],
        weight: base + (idx < remainder ? 1 : 0),
      }))
    );
  };

  const handleRemoveVariant = (idxToRemove) => {
    if (abVariants.length <= 2) return;
    const filtered = abVariants.filter((_, idx) => idx !== idxToRemove);
    const count = filtered.length;
    const base = Math.floor(100 / count);
    const remainder = 100 - base * count;
    setAbVariants(
      filtered.map((v, idx) => ({
        ...v,
        key: VARIANT_KEYS[idx],
        weight: base + (idx < remainder ? 1 : 0),
      }))
    );
  };

  return (
    <div className="p-3.5 rounded-2xl bg-indigo-500/5 border border-indigo-500/25 space-y-3" data-testid="stress-ab-section">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-black text-indigo-300 uppercase tracking-wider flex items-center gap-1.5">
          <span>🧪</span> Teste A/B (Failover)
        </span>
        <button
          type="button"
          data-testid="stress-ab-toggle"
          onClick={() => setAbTestEnabled(!abTestEnabled)}
          className={`px-3 py-1 rounded-xl text-[11px] font-black uppercase tracking-wider border transition-all ${
            abTestEnabled
              ? 'bg-indigo-600 text-white border-indigo-400'
              : 'bg-gray-900/60 text-gray-400 border-white/10 hover:text-white'
          }`}
        >
          {abTestEnabled ? 'Ativado' : 'Desativado'}
        </button>
      </div>

      {abTestEnabled && (
        <div className="space-y-3 pt-1">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <span
              className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                isTotalValid
                  ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                  : 'bg-amber-500/10 text-amber-300 border-amber-500/30'
              }`}
            >
              Variantes: {abVariants.length}/4 • Soma: {Math.round(totalWeight)}%
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={handleDivideEqually}
                className="px-2 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-gray-300 border border-white/10 text-[10px] font-bold flex items-center gap-1"
              >
                <FiRefreshCw className="w-3 h-3" /> Igualar
              </button>
              {abVariants.length < 4 && (
                <button
                  type="button"
                  data-testid="stress-ab-add-variant"
                  onClick={handleAddVariant}
                  className="px-2 py-1 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-400 border border-emerald-500/30 text-[10px] font-bold flex items-center gap-1"
                >
                  <FiPlus className="w-3 h-3" /> Variante
                </button>
              )}
            </div>
          </div>

          <div className="space-y-2">
            {abVariants.map((v, idx) => {
              const key = v.key || VARIANT_KEYS[idx];
              return (
                <div key={key} className="flex items-center gap-2">
                  <span className={`px-2 py-1.5 rounded-lg border text-[10px] font-black w-10 text-center flex-shrink-0 ${VARIANT_BADGE[key] || VARIANT_BADGE.A}`}>
                    {key}
                  </span>
                  <input
                    type="text"
                    autoComplete="off"
                    aria-label={`Nome do template Variante ${key}`}
                    value={v.template_name || ''}
                    onChange={(e) =>
                      setAbVariants(
                        abVariants.map((item, i) =>
                          i === idx ? { ...item, template_name: e.target.value } : item
                        )
                      )
                    }
                    placeholder={`template_${key.toLowerCase()}`}
                    className="flex-1 min-w-0 bg-gray-900/70 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-white focus:border-indigo-500/50 outline-none"
                  />
                  <input
                    type="number"
                    min="1"
                    max="100"
                    aria-label={`Peso Variante ${key}`}
                    value={v.weight ?? 0}
                    onChange={(e) =>
                      setAbVariants(
                        abVariants.map((item, i) =>
                          i === idx ? { ...item, weight: Math.max(0, Math.min(100, Number(e.target.value) || 0)) } : item
                        )
                      )
                    }
                    className="w-14 bg-gray-900/70 border border-white/10 rounded-lg px-2 py-1.5 text-xs text-white text-center font-bold outline-none"
                  />
                  <span className="text-[10px] font-bold text-gray-400">%</span>
                  {abVariants.length > 2 && (
                    <button
                      type="button"
                      onClick={() => handleRemoveVariant(idx)}
                      className="p-1.5 rounded-lg bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/20"
                      title={`Remover Variante ${key}`}
                    >
                      <FiTrash2 className="w-3 h-3" />
                    </button>
                  )}
                </div>
              );
            })}
          </div>

          {/* Simulador de Bloqueio #132015 ou Troca Utilidade -> Marketing */}
          <div className="pt-2 border-t border-white/10 space-y-2">
            <label className="text-[10px] font-black text-amber-300 uppercase tracking-wider flex items-center gap-1.5">
              <FiShield className="w-3.5 h-3.5" /> Simular Queda / Proteção Meta
            </label>
            <select
              aria-label="Modo de simulação de bloqueio A/B"
              data-testid="stress-ab-sim-block-mode"
              value={abSimulateBlockMode}
              onChange={(e) => setAbSimulateBlockMode(e.target.value)}
              className="w-full bg-gray-900/80 border border-white/10 rounded-lg px-2.5 py-2 text-xs text-white outline-none focus:border-amber-500/50"
            >
              <option value="none" className="bg-[#131722]">Não simular bloqueio (envio normal A/B)</option>
              <option value="variant_A" className="bg-[#131722]">Simular #132015 na Variante A (testar Failover)</option>
              <option value="variants_AB" className="bg-[#131722]">Simular #132015 nas Variantes A e B</option>
              <option value="all" className="bg-[#131722]">Simular #132015 em TODAS (testar Aborto total)</option>
              <option value="utility_to_marketing_A" className="bg-[#131722]">🛡️ Simular Utilidade → Marketing na Variante A (Failover)</option>
              <option value="utility_to_marketing_all" className="bg-[#131722]">🛡️ Simular Utilidade → Marketing em TODAS (Aborto explicado)</option>
            </select>

            {abSimulateBlockMode !== 'none' && (
              <div className="flex items-center gap-2">
                <span className="text-[11px] text-gray-400">Disparar #132015 após</span>
                <input
                  type="number"
                  min="0"
                  max="10000"
                  aria-label="Envios antes de simular bloqueio"
                  value={abSimulateBlockAfter}
                  onChange={(e) => setAbSimulateBlockAfter(Math.max(0, Number(e.target.value) || 0))}
                  className="w-16 bg-gray-900/80 border border-white/10 rounded-lg px-2 py-1 text-xs text-white text-center font-bold outline-none"
                />
                <span className="text-[11px] text-gray-400">envio(s) na variante</span>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
