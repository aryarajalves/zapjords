import React, { useState } from 'react';
import { FiCheck, FiCheckCircle, FiCopy, FiMonitor, FiXCircle } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { buildUiAuditReportText } from '../utils/auditFormatters';

export default function UiAuditResultsSection({ audit }) {
  const [copied, setCopied] = useState(false);
  const uiAudit = audit?.perf_metrics?.ui_audit;
  const screens = uiAudit?.screens || [];

  const handleCopyReport = async () => {
    try {
      const text = buildUiAuditReportText(audit);
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
      }
      setCopied(true);
      toast.success('Relatório completo copiado!');
      setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error('Não foi possível copiar o relatório.');
    }
  };

  if (!uiAudit) {
    return (
      <div className="rounded-2xl bg-slate-900/75 border border-slate-800 p-5">
        <div className="flex items-center gap-2.5 text-slate-300">
          <FiMonitor size={18} className="text-sky-400" />
          <div>
            <h3 className="text-sm font-bold text-white">Varredura de Telas & Botões (UI)</h3>
            <p className="text-xs text-slate-400">
              Nenhuma varredura de interface registrada para esta execução.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-2xl bg-slate-900/75 border border-slate-800 overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <FiMonitor size={18} className="text-sky-400 shrink-0" />
          <div>
            <h3 className="text-sm font-bold text-white">Varredura de Telas & Botões (UI)</h3>
            <p className="text-xs text-slate-400">
              {uiAudit.total_screens} tela(s) auditada(s) · {uiAudit.total_buttons_tested} botão(ões) testado(s) em{' '}
              {uiAudit.duration_ms} ms
            </p>
          </div>
        </div>

        <button
          type="button"
          data-audit-ignore="true"
          data-testid="copy-ui-audit-report-btn"
          onClick={handleCopyReport}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition-colors cursor-pointer"
        >
          {copied ? <FiCheck size={14} className="text-emerald-400" /> : <FiCopy size={14} />}
          {copied ? 'Copiado!' : 'Copiar Relatório'}
        </button>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-800/90 text-[11px] font-bold uppercase tracking-wider text-slate-400">
              <th className="px-5 py-3">Seção / Entidade</th>
              <th className="px-5 py-3">Botões Testados</th>
              <th className="px-5 py-3">Tempo</th>
              <th className="px-5 py-3 text-right">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70 text-xs">
            {screens.map((screen) => {
              const hasErrors = screen.status === 'error' || (screen.errors && screen.errors.length > 0);
              return (
                <tr key={screen.id} className="hover:bg-slate-800/30 transition-colors">
                  <td className="px-5 py-3">
                    <div className="font-semibold text-slate-100">{screen.label}</div>
                    {hasErrors && (
                      <div className="mt-1 space-y-0.5">
                        {(screen.errors || []).map((err, idx) => (
                          <p key={idx} className="text-[11px] text-rose-400 break-words">
                            • [{err.type}] {err.message}
                          </p>
                        ))}
                      </div>
                    )}
                  </td>
                  <td className="px-5 py-3 font-semibold text-slate-200">{screen.buttons_tested}</td>
                  <td className="px-5 py-3 text-slate-400 font-mono">{screen.duration_ms} ms</td>
                  <td className="px-5 py-3 text-right">
                    {hasErrors ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-rose-500/15 text-rose-400 border border-rose-500/30">
                        <FiXCircle size={12} /> Erro
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                        <FiCheckCircle size={12} /> OK
                      </span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
