import React from 'react';
import { createPortal } from 'react-dom';
import { FiCheckCircle, FiClock, FiLoader, FiXCircle } from 'react-icons/fi';
import { formatStopwatch } from '../utils/auditFormatters';

export default function AuditProgressModal({
  isOpen,
  stage, // 1 | 2 | 3
  stageLabel,
  elapsedMs,
  progressPercent,
  currentScreenLabel,
  completedScreens = [],
}) {
  if (!isOpen) return null;

  const modalContent = (
    <div
      data-testid="audit-progress-modal"
      className="fixed inset-0 z-[9999] m-0 w-screen h-screen flex items-center justify-center p-4 backdrop-blur-sm"
      style={{ backgroundColor: 'rgba(0, 0, 0, 0.78)' }}
    >
      <div className="w-full max-w-xl rounded-2xl bg-slate-900 border border-slate-700/80 shadow-2xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-sky-500/15 border border-sky-500/30 flex items-center justify-center text-sky-400">
              <FiLoader size={18} className="animate-spin" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-white">Executando Auditoria Completa</h3>
              <p className="text-xs text-slate-400">{stageLabel}</p>
            </div>
          </div>

          <div
            data-testid="audit-progress-timer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-800 border border-slate-700 font-mono text-sm font-bold text-sky-400"
          >
            <FiClock size={14} />
            {formatStopwatch(elapsedMs)}
          </div>
        </div>

        <div className="p-6 space-y-4">
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-300">
                Etapa {stage}/3 {currentScreenLabel ? `· ${currentScreenLabel}` : ''}
              </span>
              <span className="font-bold text-sky-400">{Math.round(progressPercent)}%</span>
            </div>
            <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-sky-500 to-emerald-400 transition-all duration-300"
                style={{ width: `${Math.min(100, Math.max(5, progressPercent))}%` }}
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2 text-[11px]">
            {[
              { id: 1, label: '1. Backend & SQL' },
              { id: 2, label: '2. Telas & Botões' },
              { id: 3, label: '3. Salvando' },
            ].map((step) => {
              const done = stage > step.id;
              const active = stage === step.id;
              return (
                <div
                  key={step.id}
                  className={`px-2.5 py-1.5 rounded-lg border text-center font-semibold ${
                    done
                      ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300'
                      : active
                        ? 'bg-sky-500/15 border-sky-500/40 text-sky-300'
                        : 'bg-slate-800/60 border-slate-700/70 text-slate-500'
                  }`}
                >
                  {step.label}
                </div>
              );
            })}
          </div>

          <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-3 max-h-56 overflow-y-auto space-y-1.5">
            {completedScreens.length === 0 ? (
              <p className="text-xs text-slate-500 text-center py-4">
                Aguardando início da varredura de telas em segundo plano...
              </p>
            ) : (
              completedScreens.map((screen) => (
                <div
                  key={screen.id}
                  className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-slate-900/90 border border-slate-800/80 text-xs"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {screen.status === 'error' ? (
                      <FiXCircle size={14} className="text-rose-400 shrink-0" />
                    ) : (
                      <FiCheckCircle size={14} className="text-emerald-400 shrink-0" />
                    )}
                    <span className="text-slate-200 font-medium truncate">{screen.label}</span>
                  </div>
                  <span className="text-[11px] text-slate-400 shrink-0 font-mono">
                    {screen.buttons_tested} btn · {screen.duration_ms} ms
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );

  return typeof document !== 'undefined' ? createPortal(modalContent, document.body) : modalContent;
}
