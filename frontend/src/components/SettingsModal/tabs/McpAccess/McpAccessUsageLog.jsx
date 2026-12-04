import React from 'react';
import { FiActivity, FiRefreshCw } from 'react-icons/fi';
import { formatDateTime } from './mcpAccessUtils';

// Registro recente de chamadas de ferramentas MCP (auditoria)
const McpAccessUsageLog = ({ usage, loading, onReload }) => (
    <div className="space-y-3">
        <div className="flex items-center justify-between">
            <h4 className="text-sm font-semibold text-gray-700 dark:text-gray-300 flex items-center gap-2">
                <FiActivity className="text-indigo-500" /> Uso recente
            </h4>
            <button
                type="button"
                onClick={onReload}
                disabled={loading}
                className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 flex items-center gap-1 hover:underline disabled:opacity-50"
            >
                <FiRefreshCw size={12} className={loading ? 'animate-spin' : ''} /> Atualizar
            </button>
        </div>
        {usage.length === 0 ? (
            <div className="text-center py-6 text-sm text-gray-400 border border-dashed border-gray-200 dark:border-white/10 rounded-2xl">
                {loading ? 'Carregando registros...' : 'Nenhuma chamada MCP registrada.'}
            </div>
        ) : (
            <div className="overflow-x-auto border border-gray-100 dark:border-white/5 rounded-2xl">
                <table className="w-full text-xs">
                    <thead className="bg-gray-50 dark:bg-white/5 text-gray-500 dark:text-gray-400">
                        <tr>
                            <th className="text-left p-2.5 font-semibold">Quando</th>
                            <th className="text-left p-2.5 font-semibold">Chave</th>
                            <th className="text-left p-2.5 font-semibold">Ferramenta</th>
                            <th className="text-left p-2.5 font-semibold">Resultado</th>
                            <th className="text-left p-2.5 font-semibold">IP</th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100 dark:divide-white/5 text-gray-700 dark:text-gray-300">
                        {usage.map((log) => (
                            <tr key={log.id}>
                                <td className="p-2.5 whitespace-nowrap">{formatDateTime(log.created_at)}</td>
                                <td className="p-2.5">{log.key_name || `#${log.key_id}`}</td>
                                <td className="p-2.5">
                                    <span className="font-mono">{log.tool === 'painel:editar_chave' ? 'Edição da chave (painel)' : log.tool}</span>
                                    {log.detail && <div data-testid="usage-detail" className="text-[10px] text-gray-400 mt-0.5 max-w-md">{log.detail}</div>}
                                </td>
                                <td className="p-2.5">
                                    {log.success ? (
                                        <span className="text-green-600 dark:text-green-400 font-semibold">Sucesso</span>
                                    ) : (
                                        <span className="text-red-500 font-semibold" title={log.error || ''}>Erro</span>
                                    )}
                                </td>
                                <td className="p-2.5 font-mono text-gray-400">{log.ip || '—'}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        )}
    </div>
);

export default McpAccessUsageLog;
