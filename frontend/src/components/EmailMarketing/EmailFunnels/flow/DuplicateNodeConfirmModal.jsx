import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { FiCopy } from 'react-icons/fi';

const NODE_LABELS = {
  emailNode: 'Disparo de E-mail',
  delayNode: 'Delay / Espera',
  tagNode: 'Aplicar Etiqueta (Tag)',
  conditionNode: 'Condição / Filtro',
  splitNode: 'Divisor Teste A/B',
  webhookNode: 'Disparo de Webhook',
  kanbanNode: 'Mover no Kanban',
  whatsappNode: 'Disparo no WhatsApp',
  waitUntilNode: 'Aguardar Até Data/Hora',
  subFunnelNode: 'Executar Sub-Funil',
  triggerNode: 'Gatilho de Início',
};

export default function DuplicateNodeConfirmModal({ node, onCancel, onConfirm }) {
  useEffect(() => {
    if (!node) return;
    const handleEsc = (e) => {
      if (e.key === 'Escape') onCancel?.();
    };
    document.addEventListener('keydown', handleEsc);
    return () => document.removeEventListener('keydown', handleEsc);
  }, [node, onCancel]);

  if (!node) return null;

  const nodeLabel = NODE_LABELS[node.type] || 'Nó do Funil';
  const nodeSubDetail =
    node.data?.subject ||
    node.data?.tag ||
    (node.data?.days != null || node.data?.hours != null || node.data?.minutes != null
      ? `${node.data?.days || 0}d ${node.data?.hours || 0}h ${node.data?.minutes || 0}m`
      : null);

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="duplicate-node-modal-title"
      data-testid="duplicate-node-confirm-modal"
      className="fixed inset-0 z-[999999] bg-black/85 backdrop-blur-md flex items-center justify-center p-4 animate-in fade-in duration-200"
    >
      <div
        className="w-full max-w-md bg-[#0e131f] border border-indigo-500/30 rounded-2xl p-6 shadow-2xl shadow-indigo-950/50 text-white relative flex flex-col gap-5"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start gap-4">
          <div className="p-3 bg-indigo-500/15 border border-indigo-500/30 rounded-xl text-indigo-400 shrink-0">
            <FiCopy size={22} />
          </div>
          <div className="flex-1 min-w-0">
            <h3 id="duplicate-node-modal-title" className="text-base font-bold text-white tracking-tight">
              Duplicar Nó do Funil?
            </h3>
            <p className="text-xs text-slate-400 mt-1 leading-relaxed">
              Uma cópia será criada ao lado deste bloco com as mesmas configurações (sem copiar as conexões).
            </p>
          </div>
        </div>

        <div className="p-3.5 bg-slate-900/90 border border-white/10 rounded-xl flex items-center gap-3">
          <div className="p-2 bg-indigo-500/20 text-indigo-400 rounded-lg shrink-0">
            <FiCopy size={16} />
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-xs font-bold text-indigo-200 uppercase tracking-wide truncate">
              {nodeLabel}
            </p>
            {nodeSubDetail && (
              <p className="text-[11px] text-slate-400 truncate mt-0.5">
                {nodeSubDetail}
              </p>
            )}
            <p className="text-[10px] text-slate-500 font-mono mt-0.5">
              ID: {node.id}
            </p>
          </div>
        </div>

        <div className="flex items-center justify-end gap-3 pt-2 border-t border-white/5">
          <button
            type="button"
            onClick={onCancel}
            className="px-4 py-2.5 rounded-xl text-xs font-semibold text-slate-300 hover:text-white bg-slate-800/80 hover:bg-slate-700/80 border border-white/10 transition-all cursor-pointer"
          >
            Cancelar
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className="px-4 py-2.5 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-500 active:bg-indigo-700 shadow-lg shadow-indigo-600/30 transition-all flex items-center gap-1.5 cursor-pointer"
          >
            <FiCopy size={14} /> Sim, Duplicar
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
}
