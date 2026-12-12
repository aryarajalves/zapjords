import React, { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { FiClock, FiEye, FiTrash2 } from 'react-icons/fi';
import { formatBrasiliaDateTime } from '../utils/auditFormatters';

function statusBadge(status) {
  if (status === 'critical') {
    return (
      <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-rose-500/15 text-rose-400 border border-rose-500/30">
        Crítico
      </span>
    );
  }
  if (status === 'warning') {
    return (
      <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/15 text-amber-300 border border-amber-500/30">
        Atenção
      </span>
    );
  }
  return (
    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
      Saudável
    </span>
  );
}

export default function AuditHistorySection({
  items = [],
  total = 0,
  page = 1,
  totalPages = 1,
  selectedId,
  deletingId,
  onSelect,
  onPageChange,
  onDelete,
}) {
  const [confirmTarget, setConfirmTarget] = useState(null);

  useEffect(() => {
    if (!confirmTarget) return undefined;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') setConfirmTarget(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [confirmTarget]);

  return (
    <>
      <div className="rounded-2xl bg-slate-900/75 border border-slate-800 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center gap-2.5">
          <FiClock size={17} className="text-slate-400 shrink-0" />
          <div>
            <h3 className="text-sm font-bold text-white">Histórico de Auditorias ({total})</h3>
            <p className="text-xs text-slate-400">
              Clique em qualquer execução anterior para inspecionar o relatório detalhado.
            </p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-800/90 text-[11px] font-bold uppercase tracking-wider text-slate-400">
                <th className="px-5 py-3">ID</th>
                <th className="px-5 py-3">Data / Hora (Brasília)</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Erros / Avisos</th>
                <th className="px-5 py-3">Duração</th>
                <th className="px-5 py-3 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 text-xs">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-5 py-8 text-center text-slate-500">
                    Nenhuma auditoria executada ainda. Clique em &quot;Executar Auditoria Completa&quot; acima.
                  </td>
                </tr>
              ) : (
                items.map((item) => {
                  const isSelected = item.id === selectedId;
                  return (
                    <tr
                      key={item.id}
                      onClick={() => onSelect(item)}
                      className={`cursor-pointer transition-colors ${
                        isSelected ? 'bg-sky-500/10' : 'hover:bg-slate-800/40'
                      }`}
                    >
                      <td className="px-5 py-3 font-bold text-white">#{item.id}</td>
                      <td className="px-5 py-3 text-slate-300 font-mono">
                        {formatBrasiliaDateTime(item.created_at)}
                      </td>
                      <td className="px-5 py-3">{statusBadge(item.status)}</td>
                      <td className="px-5 py-3 text-slate-300">
                        {item.error_count} erro(s) / {item.warning_count} aviso(s)
                      </td>
                      <td className="px-5 py-3 text-slate-400 font-mono">{item.duration_ms} ms</td>
                      <td
                        className="px-5 py-3 text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="inline-flex items-center gap-2">
                          <button
                            type="button"
                            data-audit-ignore="true"
                            onClick={() => onSelect(item)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 font-semibold cursor-pointer"
                          >
                            <FiEye size={12} /> Ver
                          </button>
                          <button
                            type="button"
                            data-audit-ignore="true"
                            disabled={deletingId === item.id}
                            onClick={() => setConfirmTarget(item)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 text-rose-400 border border-rose-500/30 font-semibold disabled:opacity-50 cursor-pointer"
                          >
                            <FiTrash2 size={12} /> Excluir
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        <div className="px-5 py-3 border-t border-slate-800 flex items-center justify-between text-xs text-slate-400">
          <span>
            Página {page} de {totalPages} ({total} registro(s))
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 disabled:opacity-40 cursor-pointer"
            >
              Anterior
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 disabled:opacity-40 cursor-pointer"
            >
              Próxima
            </button>
          </div>
        </div>
      </div>

      {/* Pop-up de confirmação de exclusão centralizado (sem fechar ao clicar fora, 1 botão Cancelar + Excluir) */}
      {confirmTarget &&
        createPortal(
          <div
            data-testid="audit-delete-confirm-modal"
            className="fixed inset-0 z-[9999] m-0 w-screen h-screen flex items-center justify-center p-4 backdrop-blur-sm"
            style={{ backgroundColor: 'rgba(0, 0, 0, 0.78)' }}
          >
            <div className="w-full max-w-md rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl p-6 space-y-4">
              <h3 className="text-base font-bold text-white">Excluir Registro de Auditoria</h3>
              <p className="text-xs text-slate-300 leading-relaxed">
                Tem certeza que deseja excluir o registro <strong>#{confirmTarget.id}</strong> (
                {formatBrasiliaDateTime(confirmTarget.created_at)})? Esta ação não pode ser desfeita.
              </p>
              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  data-audit-ignore="true"
                  onClick={() => setConfirmTarget(null)}
                  className="px-4 py-2 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer"
                >
                  Cancelar
                </button>
                <button
                  type="button"
                  data-audit-ignore="true"
                  onClick={async () => {
                    const id = confirmTarget.id;
                    setConfirmTarget(null);
                    await onDelete(id);
                  }}
                  className="px-4 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white cursor-pointer"
                >
                  Excluir
                </button>
              </div>
            </div>
          </div>,
          document.body
        )}
    </>
  );
}
