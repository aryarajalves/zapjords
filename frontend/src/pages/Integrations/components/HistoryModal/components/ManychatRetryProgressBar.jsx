import React from 'react';
import { FiZap, FiCheckCircle, FiX } from 'react-icons/fi';

const ManychatRetryProgressBar = ({ progress, integrationId, onDismiss }) => {
  if (!progress || !progress.total) return null;
  if (progress.integration_id && integrationId && String(progress.integration_id) !== String(integrationId)) {
    return null;
  }

  const total = Number(progress.total) || 0;
  const processed = Math.min(total, Number(progress.processed) || 0);
  const remaining = Math.max(0, total - processed);
  const success = Number(progress.success) || 0;
  const failed = Number(progress.failed) || 0;
  const isCompleted = progress.status === 'completed' || remaining === 0;
  const percentage = total > 0 ? Math.round((processed / total) * 100) : 0;

  return (
    <div
      role="status"
      aria-live="polite"
      className={`px-8 py-2.5 border-b flex flex-col gap-2 transition-colors ${
        isCompleted
          ? 'bg-emerald-500/10 border-emerald-500/20'
          : 'bg-indigo-500/10 border-indigo-500/20'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <div className="flex items-center gap-2 font-bold">
          {isCompleted ? (
            <FiCheckCircle size={14} className="text-emerald-400 shrink-0" />
          ) : (
            <FiZap size={14} className="text-indigo-400 animate-pulse shrink-0" />
          )}
          <span className={isCompleted ? 'text-emerald-300' : 'text-indigo-200'}>
            {isCompleted
              ? `Re-tentativa ManyChat concluída: ${processed} / ${total}`
              : `Re-tentando ManyChat: ${processed} / ${total} · Faltam ${remaining}`}
          </span>
        </div>

        <div className="flex items-center gap-3 text-[11px] font-bold">
          <span className="text-emerald-300">{success} ✓</span>
          <span className="text-red-300">{failed} ✕</span>
          <span className={`px-1.5 py-0.5 rounded font-mono text-[10px] ${
            isCompleted ? 'bg-emerald-500/20 text-emerald-200' : 'bg-indigo-500/20 text-indigo-200'
          }`}>
            {percentage}%
          </span>
          {isCompleted && onDismiss && (
            <button
              type="button"
              onClick={onDismiss}
              aria-label="Fechar barra de progresso ManyChat"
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
            isCompleted ? 'bg-emerald-400' : 'bg-indigo-400'
          }`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
};

export default ManychatRetryProgressBar;
