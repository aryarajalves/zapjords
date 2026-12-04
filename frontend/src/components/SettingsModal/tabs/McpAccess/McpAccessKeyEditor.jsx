import React, { useState } from 'react';
import { FiEdit2, FiInfo } from 'react-icons/fi';
import McpScopeSelector from './McpScopeSelector';
import McpSelect from './McpSelect';
import McpKeyDispatchSettings from './McpKeyDispatchSettings';
import {
    EXPIRATION_OPTIONS, formatDateTime, dispatchFormFromKey, dispatchPayload, dispatchProblem,
} from './mcpAccessUtils';

const KEEP = 'keep';
const NO_EXPIRATION = 'none';

// Validade na edição: manter, renovar a partir de hoje ou remover (nunca data no passado)
const expirationOptions = (key) => [
    { value: KEEP, label: key.expires_at ? `Manter (${key.is_expired ? 'expirou' : 'até'} ${formatDateTime(key.expires_at).slice(0, 10)})` : 'Manter (sem expiração)' },
    ...EXPIRATION_OPTIONS.filter((o) => o.value).map((o) => ({ value: o.value, label: `${o.label} a partir de hoje` })),
    ...(key.expires_at ? [{ value: NO_EXPIRATION, label: 'Sem expiração' }] : []),
];

const sameSet = (a, b) => a.length === b.length && a.every((x) => b.includes(x));

// Editor inline da chave MCP: nome, escopos, validade e opção B. O token não muda.
const McpAccessKeyEditor = ({ apiKey, catalog, saving, onSave, onCancel }) => {
    const [name, setName] = useState(apiKey.name);
    const [scopes, setScopes] = useState(apiKey.scopes || []);
    const [expiration, setExpiration] = useState(KEEP);
    const [dispatch, setDispatch] = useState(dispatchFormFromKey(apiKey));

    const hasDispatchScope = scopes.includes('disparos:criar');
    const losingDispatch = (apiKey.scopes || []).includes('disparos:criar') && !hasDispatchScope && apiKey.dispatch_auto_confirm;

    const missing = [
        !name.trim() && 'o nome da chave',
        scopes.length === 0 && 'ao menos um escopo',
        hasDispatchScope && dispatchProblem(dispatch) && 'ajustar a confirmação automática',
    ].filter(Boolean);

    const toggleScope = (scope) => {
        setScopes((prev) => (prev.includes(scope) ? prev.filter((s) => s !== scope) : [...prev, scope]));
    };

    const buildChanges = () => {
        const changes = {};
        if (name.trim() !== apiKey.name) changes.name = name.trim();
        if (!sameSet(scopes, apiKey.scopes || [])) changes.scopes = scopes;
        if (expiration === NO_EXPIRATION) changes.remove_expiration = true;
        else if (expiration !== KEEP) changes.expires_in_days = Number(expiration);
        if (hasDispatchScope) {
            const next = dispatchPayload(dispatch);
            const current = dispatchPayload(dispatchFormFromKey(apiKey));
            if (JSON.stringify(next) !== JSON.stringify(current)) changes.dispatch = next;
        }
        return changes;
    };

    const changes = buildChanges();
    const hasChanges = Object.keys(changes).length > 0;

    const handleSave = async () => {
        if (missing.length || !hasChanges) return;
        const ok = await onSave(apiKey, changes);
        if (ok) onCancel();
    };

    return (
        <div role="group" aria-label={`Editar chave ${apiKey.name}`} className="border-t border-gray-100 dark:border-white/5 pt-3 space-y-3">
            <div className="flex items-center gap-2 text-xs font-bold text-gray-700 dark:text-gray-300">
                <FiEdit2 className="text-indigo-500" /> Editar chave
            </div>
            <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
                <label className="flex-1 flex flex-col gap-1">
                    <span className="text-xs font-semibold text-gray-600 dark:text-gray-300">Nome da chave *</span>
                    <input
                        type="text"
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        onKeyDown={(e) => {
                            // Enter salva sem submeter o formulário externo das Configurações
                            if (e.key === 'Enter') { e.preventDefault(); handleSave(); }
                        }}
                        maxLength={100}
                        disabled={saving}
                        aria-label="Novo nome da chave MCP"
                        className="w-full p-2.5 border border-gray-200 dark:border-white/10 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none bg-white dark:bg-[#1f2937]/50 text-gray-900 dark:text-white text-sm"
                    />
                </label>
                <div className="flex flex-col gap-1 sm:w-64">
                    <span className="text-xs font-semibold text-gray-600 dark:text-gray-300">Validade</span>
                    <McpSelect value={expiration} options={expirationOptions(apiKey)} onChange={setExpiration} disabled={saving} ariaLabel="Nova validade da chave" />
                </div>
            </div>
            <McpScopeSelector catalog={catalog} selected={scopes} onToggle={toggleScope} disabled={saving} />
            {hasDispatchScope && (
                <McpKeyDispatchSettings keyName={apiKey.name} value={dispatch} onChange={setDispatch} disabled={saving} />
            )}
            {losingDispatch && (
                <div className="flex gap-2 text-[11px] text-amber-600 dark:text-amber-400">
                    <FiInfo className="flex-shrink-0 mt-0.5" />
                    <span>Sem <span className="font-mono">disparos:criar</span>, a confirmação automática de disparos será desligada.</span>
                </div>
            )}
            <p className="text-[11px] text-gray-500 dark:text-gray-400">
                O token continua o mesmo. As mudanças valem na próxima chamada da IA e ficam no registro de uso.
            </p>
            <div className="flex items-center justify-end gap-3">
                {missing.length > 0 && !saving && (
                    <span data-testid="mcp-edit-missing" className="text-xs text-amber-600 dark:text-amber-400">Falta: {missing.join(' e ')}</span>
                )}
                <button type="button" onClick={onCancel} disabled={saving}
                    className="px-4 py-2 border border-gray-200 dark:border-white/10 text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-white/5 rounded-xl text-xs font-semibold">
                    Cancelar
                </button>
                <button type="button" onClick={handleSave} disabled={saving || missing.length > 0 || !hasChanges}
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-semibold disabled:opacity-50">
                    {saving ? 'Salvando...' : 'Salvar alterações'}
                </button>
            </div>
        </div>
    );
};

export default McpAccessKeyEditor;
