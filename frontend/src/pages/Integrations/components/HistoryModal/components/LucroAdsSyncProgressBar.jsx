import React from 'react';
import { FiTrendingUp, FiCheckCircle, FiAlertCircle, FiX } from 'react-icons/fi';

const LucroAdsSyncProgressBar = ({ progress, integrationId, onDismiss }) => {
  if (!progress || !progress.total || progress.status === 'idle') return null;
  if (progress.integration_id && integrationId && String(progress.integration_id) !== String(integrationId)) {
    return null;
  }

  const total = Number(progress.total) || 0;
  const scanned = Math.min(total, Number(progress.scanned) || 0);
  const remaining = Math.max(0, total - scanned);
  const sent = Number(progress.sent) || 0;
  const failed = Number(progress.failed) || 0;
  const skipped = Number(progress.skipped) || 0;
  const isCompleted = progress.status === 'completed';
  const isFailed = progress.status === 'failed';
  const isDone = isCompleted || isFailed;
  const percentage = total > 0 ? Math.round((scanned / total) * 100) : 0;

  return (
    <div
      role="status"
      aria-live="polite"
      className={`px-8 py-2.5 border-b flex flex-col gap-2 transition-colors ${
        isFailed
          ? 'bg-red-500/10 border-red-500/20'
          : 'bg-emerald-500/10 border-emerald-500/20'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <div className="flex items-center gap-2 font-bold">
          {isFailed ? (
            <FiAlertCircle size={14} className="text-red-400 shrink-0" />
          ) : isCompleted ? (
            <FiCheckCircle size={14} className="text-emerald-400 shrink-0" />
          ) : (
            <FiTrendingUp size={14} className="text-emerald-400 animate-pulse shrink-0" />
          )}
          <span className={isFailed ? 'text-red-300' : 'text-emerald-200'}>
            {isFailed
              ? `Erro na sincronização LucroAds: ${progress.last_error || 'falha inesperada'}`
              : isCompleted
                ? `Sincronização LucroAds concluída: ${scanned} / ${total} analisados`
                : `Enviando fila para LucroAds: ${scanned} / ${total} · Faltam ${remaining}`}
          </span>
        </div>

        <div className="flex items-center gap-3 text-[11px] font-bold">
          <span className="text-emerald-300" title="Vendas enviadas com sucesso">{sent} ✓</span>
          {skipped > 0 && (
            <span className="text-gray-300" title="Ignorados (não são vendas Hotmart v2 / testes)">
              {skipped} ignorados
            </span>
          )}
          {failed > 0 && (
            <span className="text-red-300" title="Falhas no envio">{failed} ✕</span>
          )}
          <span
            className={`px-1.5 py-0.5 rounded font-mono text-[10px] ${
              isFailed ? 'bg-red-500/20 text-red-200' : 'bg-emerald-500/20 text-emerald-200'
            }`}
          >
            {percentage}%
          </span>
          {isDone && onDismiss && (
            <button
              type="button"
              onClick={onDismiss}
              aria-label="Fechar barra de progresso LucroAds"
              className="text-gray-400 hover:text-white p-0.5 rounded hover:bg-white/10 transition-colors cursor-pointer"
              title="Fechar aviso"
            >
              <FiX size={13} />
            </button>
          )}
        </div>
      </div>

      <div className="w-full h-1.5 bg-white/10 rounded-full overflow-hidden">
        <div
          className={`h-full transition-all duration-300 ease-out ${
            isFailed ? 'bg-red-400' : 'bg-emerald-400'
          }`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
};

export default LucroAdsSyncProgressBar;
