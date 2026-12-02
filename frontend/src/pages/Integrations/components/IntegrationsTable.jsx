import React, { useState } from 'react';
import { FiCopy, FiCheck, FiActivity, FiPlay, FiZap, FiEdit2, FiTrash2 } from 'react-icons/fi';
import { BsPinAngle, BsPinAngleFill } from 'react-icons/bs';
import { toast } from 'react-hot-toast';
import { WEBHOOK_BASE_URL } from '../../../config';
import { useHorizontalDragScroll } from '../hooks/useHorizontalDragScroll';

export default function IntegrationsTable({
  loading,
  filteredIntegrations,
  paginatedIntegrations,
  listPageSize,
  setListPageSize,
  listCurrentPage,
  setListCurrentPage,
  safePage,
  totalPages,
  filterPlatform,
  totalIntegrationsCount,
  recentUpdatedIntegrationIds,
  onOpenHistory,
  onOpenDispatchHistory,
  onOpenTestModal,
  onOpenEditModal,
  onOpenDeleteModal,
  onTogglePin,
  pinningId
}) {
  const [copiedId, setCopiedId] = useState(null);
  const { isDragging, dragScrollProps } = useHorizontalDragScroll();

  const handleCopyUrl = async (item) => {
    const url = `${WEBHOOK_BASE_URL}/api/webhooks/${item.custom_slug || item.id}`;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(url);
      } else {
        const textArea = document.createElement('textarea');
        textArea.value = url;
        textArea.style.position = 'fixed';
        textArea.style.opacity = '0';
        document.body.appendChild(textArea);
        textArea.select();
        document.execCommand('copy');
        document.body.removeChild(textArea);
      }
    } catch {
      try {
        const textArea = document.createElement('textarea');
        textArea.value = url;
        textArea.style.position = 'fixed';
        textArea.style.opacity = '0';
        document.body.appendChild(textArea);
        textArea.select();
        document.execCommand('copy');
        document.body.removeChild(textArea);
      } catch {
        // Fallback silencioso
      }
    }
    setCopiedId(item.id);
    toast.success('URL copiada!');
    setTimeout(() => {
      setCopiedId((prev) => (prev === item.id ? null : prev));
    }, 2000);
  };

  return (
    <>
      <div
        {...dragScrollProps}
        data-testid="integrations-table-scroll-container"
        className={`overflow-x-auto w-full ${isDragging ? 'cursor-grabbing select-none' : 'cursor-grab'}`}
      >
        <table className="w-full text-left min-w-[720px]">
        <thead>
          <tr className="border-b border-gray-100 dark:border-gray-800/50">
            <th className="px-4 py-3 text-[9px] font-black text-gray-400 dark:text-gray-500 uppercase tracking-[0.2em]">Nome</th>
            <th className="px-4 py-3 text-[9px] font-black text-gray-400 dark:text-gray-500 uppercase tracking-[0.2em]">Plataforma</th>
            <th className="px-4 py-3 text-[9px] font-black text-gray-400 dark:text-gray-500 uppercase tracking-[0.2em]">Webhook URL</th>
            <th className="px-4 py-3 text-[9px] font-black text-gray-400 dark:text-gray-500 uppercase tracking-[0.2em]">Gatilhos</th>
            <th className="px-4 py-3 text-[9px] font-black text-gray-400 dark:text-gray-500 uppercase tracking-[0.2em]">Histórico</th>
            <th className="px-4 py-3 text-[9px] font-black text-gray-400 dark:text-gray-500 uppercase tracking-[0.2em] text-right">Ações</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
          {loading ? (
            <tr><td colSpan="6" className="px-8 py-20 text-center text-gray-500 italic">Carregando integrações...</td></tr>
          ) : filteredIntegrations.length === 0 ? (
            <tr><td colSpan="6" className="px-8 py-20 text-center text-gray-500 italic">Nenhuma integração encontrada.</td></tr>
          ) : paginatedIntegrations.map((item) => {
            const isRecentlyUpdated = Boolean(recentUpdatedIntegrationIds && recentUpdatedIntegrationIds.has(String(item.id)));
            const isPinned = Boolean(item.is_pinned);
            const isPinningThis = pinningId === item.id;
            return (
            <tr key={item.id} className={`transition-all group ${
              isRecentlyUpdated
                ? 'bg-emerald-500/[0.04] dark:bg-emerald-500/[0.06]'
                : isPinned
                ? 'bg-amber-500/[0.025] dark:bg-amber-500/[0.04] hover:bg-amber-500/[0.05]'
                : 'hover:bg-gray-50 dark:hover:bg-white/[0.01]'
            }`}>
              <td className="px-4 py-4">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onTogglePin?.(item);
                    }}
                    disabled={isPinningThis}
                    title={isPinned ? "Desafixar do topo" : "Fixar no topo (máximo 5)"}
                    aria-label={isPinned ? "Desafixar do topo" : "Fixar no topo"}
                    className={`p-1.5 rounded-lg transition-all shrink-0 cursor-pointer active:scale-90 ${
                      isPinned
                        ? 'text-amber-400 bg-amber-400/10 hover:bg-amber-400/20 shadow-sm shadow-amber-400/10'
                        : 'text-gray-400 hover:text-amber-400 hover:bg-white/5 opacity-50 hover:opacity-100'
                    }`}
                  >
                    {isPinningThis ? (
                      <span className="w-3.5 h-3.5 border-2 border-amber-400 border-t-transparent rounded-full animate-spin inline-block" />
                    ) : isPinned ? (
                      <BsPinAngleFill size={14} className="text-amber-400" />
                    ) : (
                      <BsPinAngle size={14} />
                    )}
                  </button>

                  <div className="w-8 h-8 rounded-lg bg-blue-500/10 flex items-center justify-center text-blue-500 font-bold text-xs shrink-0 relative">
                    {(item.name || '?').charAt(0).toUpperCase()}
                    {isPinned && (
                      <span className="absolute -top-1 -right-1 w-2.5 h-2.5 bg-amber-400 rounded-full border-2 border-gray-900" title="Fixado no topo" />
                    )}
                  </div>

                  <div className="flex items-center gap-1.5 min-w-0">
                    <span className="font-bold text-sm text-gray-900 dark:text-white whitespace-nowrap">{item.name}</span>
                    {isPinned && (
                      <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[9px] font-black uppercase tracking-wider bg-amber-500/10 text-amber-400 border border-amber-500/20 shrink-0">
                        Fixado
                      </span>
                    )}
                  </div>
                </div>
              </td>
              <td className="px-4 py-4">
                <span className="px-2 py-1 bg-gray-100 dark:bg-gray-800 text-blue-600 dark:text-blue-400 rounded-lg text-[10px] font-black uppercase tracking-widest whitespace-nowrap">
                  {item.platform}
                </span>
              </td>
              <td className="px-4 py-4">
                <button
                  type="button"
                  title="Clique para copiar a URL do Webhook"
                  onClick={() => handleCopyUrl(item)}
                  className={`flex items-center justify-between gap-1.5 bg-gray-100 dark:bg-gray-800 px-2.5 py-1.5 rounded-lg border transition-all w-[190px] cursor-pointer active:scale-95 ${
                    copiedId === item.id
                      ? 'border-emerald-500/50 bg-emerald-500/10 text-emerald-500'
                      : 'border-transparent hover:border-blue-500/30 group-hover:border-blue-500/20'
                  }`}
                >
                  <span className={`truncate text-[10px] font-mono ${
                    copiedId === item.id ? 'text-emerald-500 font-bold' : 'text-gray-500 dark:text-gray-400'
                  }`}>
                    {copiedId === item.id ? 'Copiado!' : `${WEBHOOK_BASE_URL}/api/webhooks/${item.custom_slug || item.id}`}
                  </span>
                  {copiedId === item.id ? (
                    <FiCheck size={12} className="text-emerald-500 shrink-0" />
                  ) : (
                    <FiCopy size={12} className="text-gray-400 hover:text-blue-500 transition-colors shrink-0" />
                  )}
                </button>
              </td>
              <td className="px-4 py-4">
                <span className="text-xs font-bold text-gray-700 dark:text-gray-300 whitespace-nowrap">
                  {(item.mappings || []).length} gatilhos
                </span>
              </td>
              <td className="px-4 py-4">
                <span className={`inline-flex items-center gap-1 text-xs font-black px-2 py-1 rounded-lg whitespace-nowrap transition-all duration-300 ${
                  isRecentlyUpdated
                    ? 'bg-emerald-500/20 text-emerald-400 ring-2 ring-emerald-500/40 shadow-lg shadow-emerald-500/20 animate-pulse'
                    : (item.history_count || 0) > 0
                    ? 'bg-blue-500/10 text-blue-400'
                    : 'bg-white/5 text-gray-500'
                }`}>
                  <FiActivity size={10} className={isRecentlyUpdated ? 'animate-bounce text-emerald-400' : ''} />
                  {(item.history_count || 0).toLocaleString('pt-BR')}
                </span>
              </td>
              <td className="px-4 py-4">
                <div className="flex items-center justify-end gap-1.5 flex-nowrap">
                  <button
                    onClick={() => onOpenDispatchHistory(item)}
                    className="shrink-0 text-[9px] font-black bg-indigo-500/10 text-indigo-500 px-2 py-1 rounded-md hover:bg-indigo-500 hover:text-white transition-all flex items-center gap-1 uppercase tracking-tighter whitespace-nowrap cursor-pointer"
                  >
                    <FiPlay size={10} /> Disparos
                  </button>
                  <button
                    onClick={() => onOpenHistory(item)}
                    title={isRecentlyUpdated ? 'Novo dado recebido no histórico via WebSocket!' : 'Ver Histórico'}
                    className={`shrink-0 text-[9px] font-black px-2 py-1 rounded-md transition-all flex items-center gap-1 uppercase tracking-tighter whitespace-nowrap cursor-pointer ${
                      isRecentlyUpdated
                        ? 'bg-emerald-500/20 text-emerald-400 ring-1 ring-emerald-500/50 shadow-md shadow-emerald-500/20 animate-pulse'
                        : 'bg-blue-500/10 text-blue-500 hover:bg-blue-500 hover:text-white'
                    }`}
                  >
                    <FiActivity size={10} className={isRecentlyUpdated ? 'animate-bounce text-emerald-400' : ''} />
                    Histórico
                    {isRecentlyUpdated && (
                      <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping ml-0.5" />
                    )}
                  </button>
                  <button
                    onClick={() => onOpenTestModal(item)}
                    className="shrink-0 text-[9px] font-black bg-emerald-500/10 text-emerald-500 px-2 py-1 rounded-md hover:bg-emerald-500 hover:text-white transition-all flex items-center gap-1 uppercase tracking-tighter whitespace-nowrap cursor-pointer"
                  >
                    <FiZap size={10} fill="currentColor" /> Testar
                  </button>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onTogglePin?.(item);
                    }}
                    disabled={isPinningThis}
                    className={`shrink-0 p-1 transition-all active:scale-90 cursor-pointer ${
                      isPinned
                        ? 'text-amber-400 hover:text-amber-300'
                        : 'text-gray-400 hover:text-amber-400'
                    }`}
                    title={isPinned ? "Desafixar do topo" : "Fixar no topo (máximo 5)"}
                    aria-label={isPinned ? "Desafixar do topo" : "Fixar no topo"}
                  >
                    {isPinned ? <BsPinAngleFill size={13} /> : <BsPinAngle size={13} />}
                  </button>
                  <button
                    onClick={() => onOpenEditModal(item)}
                    className="shrink-0 p-1 text-gray-400 hover:text-blue-500 transition-all active:scale-90 cursor-pointer"
                    title="Editar"
                  >
                    <FiEdit2 size={13} />
                  </button>
                  <button
                    onClick={() => onOpenDeleteModal(item)}
                    className="shrink-0 p-1 text-gray-400 hover:text-red-500 transition-all active:scale-90 cursor-pointer"
                    title="Excluir"
                  >
                    <FiTrash2 size={13} />
                  </button>
                </div>
              </td>
            </tr>
          ); })}
        </tbody>
      </table>
      </div>

      {/* Rodapé de Paginação */}
      {!loading && totalIntegrationsCount > 0 && (
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 px-3.5 sm:px-5 py-3 border-t border-gray-100 dark:border-white/5">
          <div className="flex items-center gap-2">
            <span className="text-[10px] text-gray-400 uppercase tracking-widest font-bold">Exibir</span>
            <select
              value={listPageSize}
              onChange={e => { setListPageSize(Number(e.target.value)); setListCurrentPage(1); }}
              className="bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-white/10 text-gray-700 dark:text-gray-300 text-[11px] font-bold rounded-lg px-2 py-1 outline-none cursor-pointer"
            >
              {[5, 10, 20].map(n => <option key={n} value={n}>{n}</option>)}
            </select>
            <span className="text-[10px] text-gray-400 font-medium">
              de {filteredIntegrations.length}{filterPlatform ? ` (${totalIntegrationsCount} total)` : ''} integrações
            </span>
          </div>

          <div className="flex items-center gap-1">
            <button
              onClick={() => setListCurrentPage(p => Math.max(1, p - 1))}
              disabled={safePage === 1}
              className="w-7 h-7 flex items-center justify-center rounded-lg text-gray-400 hover:text-white hover:bg-white/10 disabled:opacity-30 disabled:cursor-not-allowed transition-all text-xs font-black cursor-pointer"
            >‹</button>

            {Array.from({ length: totalPages }, (_, i) => i + 1).map(p => (
              <button
                key={p}
                onClick={() => setListCurrentPage(p)}
                className={`w-7 h-7 flex items-center justify-center rounded-lg text-[11px] font-black transition-all cursor-pointer ${
                  p === safePage
                    ? 'bg-blue-600 text-white shadow-lg shadow-blue-600/20'
                    : 'text-gray-400 hover:text-white hover:bg-white/10'
                }`}
              >{p}</button>
            ))}

            <button
              onClick={() => setListCurrentPage(p => Math.min(totalPages, p + 1))}
              disabled={safePage === totalPages}
              className="w-7 h-7 flex items-center justify-center rounded-lg text-gray-400 hover:text-white hover:bg-white/10 disabled:opacity-30 disabled:cursor-not-allowed transition-all text-xs font-black cursor-pointer"
            >›</button>
          </div>
        </div>
      )}
    </>
  );
}
