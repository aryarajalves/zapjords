import React from 'react';
import {
  FiRefreshCw,
  FiTrash2,
  FiEdit2,
  FiAlertTriangle,
  FiCheckCircle,
  FiChevronDown,
  FiChevronUp,
} from 'react-icons/fi';

export default function McpServerList({
  servers,
  loadingList,
  syncingId,
  expandedToolsId,
  setExpandedToolsId,
  onSync,
  onEdit,
  onRequestDelete,
  serverToDelete,
  deletingId,
  onCancelDelete,
  onConfirmDelete,
}) {
  return (
    <>
      <div className="space-y-3">
        <h4 className="text-xs font-bold uppercase tracking-wider text-gray-500 dark:text-gray-400">
          Servidores Cadastrados ({servers.length})
        </h4>

        {loadingList ? (
          <div className="text-xs text-gray-500 py-4">Carregando servidores MCP...</div>
        ) : servers.length === 0 ? (
          <div className="text-xs text-gray-500 dark:text-gray-400 bg-gray-50 dark:bg-white/5 border border-dashed border-gray-200 dark:border-white/10 rounded-xl p-6 text-center">
            Nenhum servidor MCP externo cadastrado ainda.
          </div>
        ) : (
          servers.map((srv) => {
            const tools = srv.cached_tools || [];
            const isExpanded = expandedToolsId === srv.id;
            return (
              <div
                key={srv.id}
                className="bg-white dark:bg-[#0f172a]/60 border border-gray-200 dark:border-white/10 rounded-2xl p-4 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-bold text-gray-800 dark:text-white">{srv.name}</span>
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                          srv.is_active ? 'bg-emerald-500/15 text-emerald-500' : 'bg-gray-500/15 text-gray-400'
                        }`}
                      >
                        {srv.is_active ? 'Ativo' : 'Inativo'}
                      </span>
                      {srv.token_preview && (
                        <span className="text-[10px] font-mono text-gray-400">{srv.token_preview}</span>
                      )}
                    </div>
                    <p className="text-[11px] font-mono text-gray-500 dark:text-gray-400 mt-0.5 break-all">{srv.url}</p>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onSync(srv)}
                      disabled={syncingId === srv.id}
                      className="px-3 py-1.5 bg-indigo-600/15 hover:bg-indigo-600/25 text-indigo-500 dark:text-indigo-400 text-xs font-bold rounded-lg flex items-center gap-1.5 disabled:opacity-60 cursor-pointer"
                    >
                      <FiRefreshCw size={12} className={syncingId === srv.id ? 'animate-spin' : ''} />
                      {syncingId === srv.id ? 'Sincronizando...' : 'Sincronizar Ferramentas'}
                    </button>
                    <button
                      type="button"
                      onClick={() => onEdit(srv)}
                      aria-label={`Editar ${srv.name}`}
                      className="p-2 text-gray-500 hover:text-blue-500 hover:bg-blue-500/10 rounded-lg cursor-pointer"
                    >
                      <FiEdit2 size={14} />
                    </button>
                    <button
                      type="button"
                      onClick={() => onRequestDelete(srv)}
                      aria-label={`Excluir ${srv.name}`}
                      className="p-2 text-gray-500 hover:text-red-500 hover:bg-red-500/10 rounded-lg cursor-pointer"
                    >
                      <FiTrash2 size={14} />
                    </button>
                  </div>
                </div>

                {srv.last_error && (
                  <div className="text-[11px] text-red-400 bg-red-500/10 border border-red-500/20 rounded-xl px-3 py-2">
                    Último erro: {srv.last_error}
                  </div>
                )}

                <div className="flex items-center justify-between text-[11px] text-gray-500 dark:text-gray-400">
                  <span className="flex items-center gap-1.5">
                    <FiCheckCircle className={tools.length > 0 ? 'text-emerald-500' : 'text-gray-400'} size={12} />
                    {tools.length} ferramenta(s) sincronizada(s)
                  </span>
                  {tools.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setExpandedToolsId(isExpanded ? null : srv.id)}
                      className="flex items-center gap-1 text-blue-500 font-semibold cursor-pointer"
                    >
                      {isExpanded ? 'Ocultar tools' : 'Ver tools'}
                      {isExpanded ? <FiChevronUp size={12} /> : <FiChevronDown size={12} />}
                    </button>
                  )}
                </div>

                {isExpanded && tools.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                    {tools.map((tool) => (
                      <div
                        key={tool.name}
                        className="p-2.5 rounded-xl bg-gray-50 dark:bg-white/5 border border-gray-100 dark:border-white/5"
                      >
                        <div className="text-xs font-bold font-mono text-blue-500">{tool.name}</div>
                        {tool.description && (
                          <div className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5">{tool.description}</div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>

      {serverToDelete && (
        <div className="fixed inset-0 z-[200] flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Confirmar exclusão de servidor MCP"
            className="bg-white dark:bg-[#1e293b] border border-gray-200 dark:border-white/10 rounded-2xl max-w-md w-full p-6 shadow-2xl space-y-4"
          >
            <div className="flex items-center gap-3 text-red-500">
              <FiAlertTriangle size={22} />
              <h3 className="text-base font-bold text-gray-900 dark:text-white">Excluir Servidor MCP</h3>
            </div>
            <p className="text-xs text-gray-600 dark:text-gray-300 leading-relaxed">
              Tem certeza que deseja remover <strong>{serverToDelete.name}</strong>? Webhooks que dependem desse servidor deixarão de executar suas ações MCP.
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={onCancelDelete}
                disabled={deletingId === serverToDelete.id}
                className="px-4 py-2 text-xs font-semibold text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-white/10 rounded-xl cursor-pointer"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={onConfirmDelete}
                disabled={deletingId === serverToDelete.id}
                className="px-4 py-2 text-xs font-bold bg-red-600 hover:bg-red-700 text-white rounded-xl disabled:opacity-60 cursor-pointer"
              >
                {deletingId === serverToDelete.id ? 'Excluindo...' : 'Excluir'}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
