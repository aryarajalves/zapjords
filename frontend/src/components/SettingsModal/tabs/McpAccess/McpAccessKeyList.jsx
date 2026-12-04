import React, { useState } from 'react';
import ReactDOM from 'react-dom';
import { FiEdit2, FiKey, FiSend, FiTrash2 } from 'react-icons/fi';
import { formatDateTime } from './mcpAccessUtils';
import McpAccessKeyEditor from './McpAccessKeyEditor';
import McpScopeTooltip from './McpScopeTooltip';

// Situação da chave para exibição (ativa, expirada ou revogada)
const keyStatus = (key) => {
    if (!key.is_active) return { label: 'Revogada', className: 'bg-gray-500/10 text-gray-500' };
    if (key.is_expired) return { label: 'Expirada', className: 'bg-red-500/10 text-red-500' };
    return { label: 'Ativa', className: 'bg-green-500/10 text-green-600 dark:text-green-400' };
};

// Lista de chaves MCP com escopos (tooltip detalhado), validade, último uso, edição e revogação
const McpAccessKeyList = ({ keys, catalog = [], loading, revokingId, onRevoke, savingKeyId, onUpdate }) => {
    const [keyToRevoke, setKeyToRevoke] = useState(null);
    const [editingId, setEditingId] = useState(null);
    const scopeInfo = (escopo) => catalog.find((s) => s.escopo === escopo);

    const confirmRevoke = async () => {
        const ok = await onRevoke(keyToRevoke);
        if (ok) setKeyToRevoke(null);
    };

    return (
        <div className="space-y-3">
            <h4 className="text-sm font-semibold text-gray-700 dark:text-gray-300 flex items-center gap-2">
                <FiKey className="text-indigo-500" /> Chaves MCP
            </h4>
            {loading ? (
                <div className="text-center py-6 text-sm text-gray-400">Carregando chaves...</div>
            ) : keys.length === 0 ? (
                <div className="text-center py-6 text-sm text-gray-400 border border-dashed border-gray-200 dark:border-white/10 rounded-2xl">
                    Nenhuma chave MCP criada ainda.
                </div>
            ) : (
                <ul className="space-y-2">
                    {keys.map((key) => {
                        const status = keyStatus(key);
                        return (
                            <li key={key.id} className="border border-gray-100 dark:border-white/5 rounded-2xl p-4 bg-white dark:bg-white/5 space-y-2">
                                <div className="flex items-start justify-between gap-3">
                                    <div className="min-w-0">
                                        <div className="flex items-center gap-2 flex-wrap">
                                            <span className="font-semibold text-sm text-gray-900 dark:text-white">{key.name}</span>
                                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${status.className}`}>{status.label}</span>
                                        </div>
                                        <span className="font-mono text-xs text-gray-400">{key.token_prefix}****</span>
                                    </div>
                                    {key.is_active && (
                                        <div className="flex items-center gap-1">
                                        {onUpdate && (
                                            <button
                                                type="button"
                                                onClick={() => setEditingId(editingId === key.id ? null : key.id)}
                                                disabled={savingKeyId === key.id}
                                                className={`p-2 rounded-lg transition-all disabled:opacity-50 ${editingId === key.id ? 'bg-indigo-500/15 text-indigo-500' : 'text-indigo-500 hover:bg-indigo-500/10'}`}
                                                title="Editar chave"
                                                aria-label={`Editar chave ${key.name}`}
                                                aria-expanded={editingId === key.id}
                                            >
                                                <FiEdit2 size={16} />
                                            </button>
                                        )}
                                        <button
                                            type="button"
                                            onClick={() => setKeyToRevoke(key)}
                                            disabled={revokingId === key.id}
                                            className="p-2 text-red-500 hover:bg-red-500/10 rounded-lg transition-all disabled:opacity-50"
                                            title="Revogar chave"
                                            aria-label={`Revogar chave ${key.name}`}
                                        >
                                            <FiTrash2 size={16} />
                                        </button>
                                        </div>
                                    )}
                                </div>
                                <div className="flex flex-wrap gap-1">
                                    {(key.scopes || []).map((scope) => (
                                        <McpScopeTooltip key={scope} scope={scopeInfo(scope)} escopo={scope}>
                                            <span
                                                tabIndex={0}
                                                data-testid={`scope-chip-${key.id}-${scope}`}
                                                className="font-mono text-[10px] px-2 py-0.5 rounded-md bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 cursor-help outline-none focus:ring-2 focus:ring-indigo-500"
                                            >
                                                {scope}
                                            </span>
                                        </McpScopeTooltip>
                                    ))}
                                </div>
                                <div className="grid grid-cols-1 sm:grid-cols-3 gap-1 text-[11px] text-gray-500 dark:text-gray-400">
                                    <span>Criada: {formatDateTime(key.created_at)}</span>
                                    <span>Validade: {key.expires_at ? formatDateTime(key.expires_at) : 'Sem expiração'}</span>
                                    <span>Último uso: {key.last_used_at ? formatDateTime(key.last_used_at) : 'Nunca usada'}</span>
                                </div>
                                {(key.scopes || []).includes('disparos:criar') && editingId !== key.id && (
                                    <div data-testid={`dispatch-summary-${key.id}`} className="flex items-center gap-1.5 text-[11px] text-gray-500 dark:text-gray-400">
                                        <FiSend className="text-indigo-500" />
                                        {key.dispatch_auto_confirm
                                            ? `Confirmação automática ligada: até ${key.dispatch_max_contacts} contatos por disparo${key.dispatch_daily_max_contacts ? `, ${key.dispatch_daily_max_contacts} em 24h` : ''}.`
                                            : 'Disparos desta chave aguardam aprovação na aba Aprovações.'}
                                    </div>
                                )}
                                {editingId === key.id && (
                                    <McpAccessKeyEditor
                                        apiKey={key}
                                        catalog={catalog}
                                        saving={savingKeyId === key.id}
                                        onSave={onUpdate}
                                        onCancel={() => setEditingId(null)}
                                    />
                                )}
                            </li>
                        );
                    })}
                </ul>
            )}

            {keyToRevoke && ReactDOM.createPortal(
                <div className="fixed inset-0 z-[200] flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
                    <div role="dialog" aria-modal="true" className="bg-white dark:bg-[#1e293b] w-full max-w-md rounded-[2rem] border border-gray-100 dark:border-white/5 shadow-2xl p-6 space-y-4">
                        <h4 className="text-lg font-bold text-red-500 flex items-center gap-2"><FiTrash2 /> Revogar chave MCP</h4>
                        <p className="text-sm text-gray-500 dark:text-gray-400 leading-relaxed">
                            Revogar a chave <strong>"{keyToRevoke.name}"</strong>? Os agentes que usam essa chave perdem o acesso
                            imediatamente. O histórico de uso é mantido.
                        </p>
                        <div className="flex justify-end gap-3 pt-2">
                            <button
                                type="button"
                                onClick={() => setKeyToRevoke(null)}
                                disabled={revokingId !== null}
                                className="px-4 py-2 border border-gray-200 dark:border-white/10 text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-white/5 rounded-xl text-sm font-semibold"
                            >
                                Cancelar
                            </button>
                            <button
                                type="button"
                                onClick={confirmRevoke}
                                disabled={revokingId !== null}
                                className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-xl text-sm font-semibold disabled:opacity-50"
                            >
                                {revokingId !== null ? 'Revogando...' : 'Revogar'}
                            </button>
                        </div>
                    </div>
                </div>,
                document.body,
            )}
        </div>
    );
};

export default McpAccessKeyList;
