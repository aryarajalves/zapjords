import React from 'react';
import { FiGitBranch, FiRefreshCw, FiShield } from 'react-icons/fi';
import { useClient } from '../../../contexts/ClientContext';
import { useStressAbReport } from '../hooks/useStressAbReport';
import { getEventLabel } from '../../Integrations/constants';

const VARIANT_STYLE = {
  A: { badge: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30', bar: 'bg-emerald-500' },
  B: { badge: 'bg-sky-500/15 text-sky-400 border-sky-500/30', bar: 'bg-sky-500' },
  C: { badge: 'bg-purple-500/15 text-purple-400 border-purple-500/30', bar: 'bg-purple-500' },
  D: { badge: 'bg-amber-500/15 text-amber-400 border-amber-500/30', bar: 'bg-amber-500' },
};

// Tolerância (pontos percentuais) para considerar a distribuição dentro do esperado
const TOLERANCE_PP = 5;

function VariantRow({ v, total }) {
  const style = VARIANT_STYLE[v.key] || VARIANT_STYLE.A;
  const blocked = v.variant_status === 'blocked';
  const withinTolerance = total === 0 || Math.abs(v.diff_pct) <= TOLERANCE_PP;
  return (
    <div className="space-y-1.5" data-testid={`ab-variant-${v.key}`}>
      <div className="flex items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-2 min-w-0">
          <span className={`px-2 py-0.5 rounded-lg border font-black ${style.badge}`}>{v.key}</span>
          <span className="font-mono text-gray-400 truncate">{v.template_name}</span>
          {blocked && (
            <span className="flex items-center gap-1 text-red-400 font-bold" title={v.blocked_reason || ''}>
              <FiShield /> bloqueada
            </span>
          )}
        </div>
        <div className="flex items-center gap-3 shrink-0 font-bold">
          <span className="text-gray-900 dark:text-white">{v.count}</span>
          <span className={withinTolerance ? 'text-emerald-500' : 'text-amber-400'}>
            {v.real_pct}% <span className="text-gray-500 font-normal">/ {v.expected_pct}% esperado</span>
          </span>
        </div>
      </div>
      <div className="relative w-full bg-gray-100 dark:bg-gray-800 h-2.5 rounded-full overflow-hidden">
        <div className={`${style.bar} h-full rounded-full transition-all duration-300`} style={{ width: `${Math.min(100, v.real_pct)}%` }} />
        <div className="absolute top-0 h-full w-0.5 bg-white/70" style={{ left: `${Math.min(100, v.expected_pct)}%` }} title="Esperado" />
      </div>
      <div className="flex flex-wrap gap-x-3 text-[10px] text-gray-500">
        <span className="text-emerald-500">✓ {v.completed} simulados</span>
        <span className="text-violet-400">⏳ {v.pending} pendentes</span>
        <span className="text-red-400">✗ {v.failed} falhas</span>
        {v.cancelled > 0 && <span>⊘ {v.cancelled} cancelados</span>}
        <span>entregues {v.delivered} · lidos {v.read} · interações {v.interactions}</span>
      </div>
    </div>
  );
}

export default function StressAbReportPanel({ integrationId, startedAt, isRunning }) {
  const { activeClient } = useClient();
  const { report, loading, refresh } = useStressAbReport(activeClient, integrationId, startedAt, isRunning);

  if (!integrationId || !startedAt) return null;

  return (
    <div className="space-y-4 bg-gray-50 dark:bg-gray-800/40 p-4 rounded-2xl border border-gray-100 dark:border-white/5">
      <div className="flex items-center justify-between">
        <h4 className="text-xs font-bold uppercase tracking-wider text-gray-500 dark:text-gray-400 flex items-center gap-2">
          <FiGitBranch className="text-violet-400" /> Distribuição do Teste A/B
        </h4>
        <button
          type="button"
          onClick={refresh}
          disabled={loading}
          className="text-[10px] text-gray-400 hover:text-violet-400 transition-colors flex items-center gap-1 disabled:opacity-50"
        >
          <FiRefreshCw className={loading ? 'animate-spin' : ''} /> Atualizar
        </button>
      </div>

      {!report ? (
        <div className="text-xs text-gray-500 text-center py-3">Carregando distribuição...</div>
      ) : report.ab_mappings_count === 0 ? (
        <div className="text-xs text-gray-500 text-center py-3">
          Nenhum gatilho desta integração tem Teste A/B ativo. Ative o A/B no gatilho (Integração → Gatilho → Teste A/B) para ver a distribuição aqui.
        </div>
      ) : (
        <>
          {report.mappings.map((m) => (
            <div key={m.mapping_id} className="space-y-3">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-bold text-violet-400">{getEventLabel(m.event_type)}{m.product_name ? ` · ${m.product_name}` : ''}</span>
                <span className="text-gray-500">{m.total} disparo(s) simulado(s)</span>
              </div>
              {m.variants.map((v) => <VariantRow key={v.key} v={v} total={m.total} />)}
            </div>
          ))}
          <p className="text-[10px] text-gray-500 leading-relaxed">
            Envio simulado (dry-run): nenhuma mensagem vai para a Meta e o placar A/B real do gatilho não é afetado.
            {report.without_ab > 0 && ` ${report.without_ab} disparo(s) desta rodada vieram de gatilhos sem A/B.`}
            {' '}Eventos sem gatilho correspondente, ou ignorados pela trava de duplicidade, não geram disparo.
          </p>
        </>
      )}
    </div>
  );
}
