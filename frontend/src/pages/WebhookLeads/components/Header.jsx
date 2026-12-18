import React, { useState, useRef, useEffect } from 'react';
import {
  FiUser,
  FiTrash2,
  FiTag,
  FiSlash,
  FiUnlock,
  FiPlus,
  FiUpload,
  FiDownload,
  FiRefreshCw,
  FiClock,
  FiZap,
  FiSend,
  FiActivity,
  FiMessageCircle,
  FiMoreHorizontal,
  FiChevronDown
} from 'react-icons/fi';

export default function Header({
  selectedLeads,
  selectAllPages,
  total,
  setIsDeleteModalOpen,
  setLeadToDelete,
  setIsBulkTagModalOpen,
  onOpenBlockModal,
  onUnblockSelected,
  setIsCleanConfirmOpen,
  isCleaningTags,
  setIsCreateModalOpen,
  setIsImportModalOpen,
  handleExport,
  fetchLeads,
  fetchFilters,
  loading,
  onNavigateToImportHistory,
  onNavigateToIntegrations,
  onNavigateToBulk,
  onNavigateToDispatchHistory,
  onNavigateToChat,
}) {
  const [isMoreOpen, setIsMoreOpen] = useState(false);
  const moreMenuRef = useRef(null);

  useEffect(() => {
    if (!isMoreOpen) return;
    const handleOutside = (e) => {
      if (moreMenuRef.current && !moreMenuRef.current.contains(e.target)) {
        setIsMoreOpen(false);
      }
    };
    const handleEsc = (e) => {
      if (e.key === 'Escape') setIsMoreOpen(false);
    };
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleEsc);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleEsc);
    };
  }, [isMoreOpen]);

  const moreItems = [
    {
      key: 'export',
      label: 'Exportar CSV',
      icon: FiDownload,
      colorClass: 'text-emerald-400',
      onClick: handleExport,
      visible: typeof handleExport === 'function',
    },
    {
      key: 'integrations',
      label: 'Integrações',
      icon: FiZap,
      colorClass: 'text-yellow-400',
      onClick: onNavigateToIntegrations,
      visible: Boolean(onNavigateToIntegrations),
    },
    {
      key: 'bulk',
      label: 'Disparo em Massa',
      icon: FiSend,
      colorClass: 'text-blue-400',
      onClick: onNavigateToBulk,
      visible: Boolean(onNavigateToBulk),
    },
    {
      key: 'dispatch_history',
      label: 'Hist. de Disparos',
      icon: FiActivity,
      colorClass: 'text-indigo-400',
      onClick: onNavigateToDispatchHistory,
      visible: Boolean(onNavigateToDispatchHistory),
    },
    {
      key: 'chat',
      label: 'Atendimento',
      icon: FiMessageCircle,
      colorClass: 'text-cyan-400',
      onClick: onNavigateToChat,
      visible: Boolean(onNavigateToChat),
    },
    {
      key: 'import_history',
      label: 'Histórico de Importação',
      icon: FiClock,
      colorClass: 'text-slate-300',
      onClick: onNavigateToImportHistory,
      visible: Boolean(onNavigateToImportHistory),
    },
  ].filter((item) => item.visible);

  return (
    <div className="flex flex-col gap-4 mb-8">
      {/* Linha única: Título à esquerda + Ações principais alinhadas à direita */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-gray-900 dark:text-white flex items-center gap-3">
            <div className="p-2 bg-blue-600 rounded-xl shadow-lg shadow-blue-500/20">
              <FiUser className="text-white" />
            </div>
            Contatos
          </h1>
          <p className="text-gray-500 dark:text-gray-400 mt-2">
            Central de contatos capturados via integrações de webhook.
          </p>
        </div>

        {/* Botões principais + Mais opções */}
        <div className="flex flex-wrap items-center gap-2.5 lg:justify-end">
          <button
            type="button"
            onClick={() => setIsCleanConfirmOpen(true)}
            disabled={isCleaningTags}
            title="Sincronizar contatos: corrigir nomes e remover tags corrompidas"
            className="flex items-center gap-2 px-3.5 py-2 bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400 rounded-xl text-sm font-medium hover:bg-amber-200 dark:hover:bg-amber-900/50 transition-all border border-amber-200 dark:border-amber-800/30 disabled:opacity-50 cursor-pointer"
          >
            <FiRefreshCw className={isCleaningTags ? 'animate-spin' : ''} />
            {isCleaningTags ? 'Sincronizando...' : 'Sincronizar'}
          </button>

          <button
            type="button"
            onClick={() => setIsCreateModalOpen(true)}
            className="flex items-center gap-2 px-3.5 py-2 bg-emerald-600 text-white rounded-xl text-sm font-medium hover:bg-emerald-700 transition-all shadow-lg shadow-emerald-500/20 cursor-pointer"
          >
            <FiPlus /> Novo Contato
          </button>

          <button
            type="button"
            onClick={() => setIsImportModalOpen(true)}
            className="flex items-center gap-2 px-3.5 py-2 bg-blue-600 text-white rounded-xl text-sm font-medium hover:bg-blue-700 transition-all shadow-lg shadow-blue-500/20 cursor-pointer"
          >
            <FiUpload /> Importar
          </button>

          <button
            type="button"
            onClick={() => { fetchLeads(); fetchFilters(); }}
            className="flex items-center gap-2 px-3.5 py-2 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl text-sm font-medium hover:bg-gray-50 dark:hover:bg-gray-700 transition-all shadow-sm cursor-pointer"
          >
            <FiRefreshCw className={loading ? 'animate-spin' : ''} /> Atualizar
          </button>

          {moreItems.length > 0 && (
            <div ref={moreMenuRef} className="relative">
              <button
                type="button"
                aria-haspopup="menu"
                aria-expanded={isMoreOpen}
                onClick={() => setIsMoreOpen((prev) => !prev)}
                className="flex items-center gap-2 px-3.5 py-2 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl text-sm font-medium text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-700 transition-all shadow-sm cursor-pointer"
              >
                <FiMoreHorizontal size={16} />
                <span>Mais opções</span>
                <FiChevronDown size={14} className={`transition-transform ${isMoreOpen ? 'rotate-180' : ''}`} />
              </button>

              {isMoreOpen && (
                <div
                  role="menu"
                  className="absolute right-0 top-full mt-2 w-60 z-50 rounded-2xl bg-slate-900 border border-white/10 shadow-2xl py-1.5 overflow-hidden animate-in fade-in zoom-in-95 duration-150"
                >
                  {moreItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <button
                        key={item.key}
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setIsMoreOpen(false);
                          item.onClick();
                        }}
                        className="w-full px-4 py-2.5 text-left text-xs font-semibold text-slate-200 hover:bg-white/10 flex items-center gap-3 transition-colors cursor-pointer"
                      >
                        <Icon size={15} className={item.colorClass} />
                        <span>{item.label}</span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Ações em massa contextuais (apenas quando houver contatos selecionados) */}
      {selectedLeads.length > 0 && (
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => setIsBulkTagModalOpen(true)}
            className="flex items-center gap-2 px-4 py-2 bg-purple-100 text-purple-600 dark:bg-purple-900/30 dark:text-purple-400 rounded-xl text-sm font-medium hover:bg-purple-200 dark:hover:bg-purple-900/50 transition-all border border-purple-200 dark:border-purple-800/30 cursor-pointer"
          >
            <FiTag />
            Etiquetar ({selectAllPages ? total.toLocaleString('pt-BR') : selectedLeads.length})
          </button>

          <button
            type="button"
            onClick={() => onOpenBlockModal('bulk')}
            className="flex items-center gap-2 px-4 py-2 bg-orange-100 text-orange-600 dark:bg-orange-900/30 dark:text-orange-400 rounded-xl text-sm font-medium hover:bg-orange-200 dark:hover:bg-orange-900/50 transition-all border border-orange-200 dark:border-orange-800/30 cursor-pointer"
          >
            <FiSlash />
            Bloquear ({selectAllPages ? total.toLocaleString('pt-BR') : selectedLeads.length})
          </button>

          <button
            type="button"
            onClick={onUnblockSelected}
            className="flex items-center gap-2 px-4 py-2 bg-teal-100 text-teal-600 dark:bg-teal-900/30 dark:text-teal-400 rounded-xl text-sm font-medium hover:bg-teal-200 dark:hover:bg-teal-900/50 transition-all border border-teal-200 dark:border-teal-800/30 cursor-pointer"
          >
            <FiUnlock />
            Desbloquear ({selectAllPages ? total.toLocaleString('pt-BR') : selectedLeads.length})
          </button>

          <button
            type="button"
            onClick={() => { setLeadToDelete('bulk'); setIsDeleteModalOpen(true); }}
            className="flex items-center gap-2 px-4 py-2 bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400 rounded-xl text-sm font-medium hover:bg-red-200 dark:hover:bg-red-900/50 transition-all border border-red-200 dark:border-red-800/30 cursor-pointer"
          >
            <FiTrash2 />
            Excluir ({selectAllPages ? total.toLocaleString('pt-BR') : selectedLeads.length})
          </button>
        </div>
      )}
    </div>
  );
}
