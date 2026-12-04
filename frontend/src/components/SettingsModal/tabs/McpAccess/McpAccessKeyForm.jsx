import React, { useState } from 'react';
import { FiPlus, FiAlertTriangle, FiCopy } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import McpScopeSelector from './McpScopeSelector';
import McpSelect from './McpSelect';
import { EXPIRATION_OPTIONS, copyText } from './mcpAccessUtils';

// Formulário de criação de chave MCP + caixa de exibição única da chave criada
const McpAccessKeyForm = ({ catalog, creating, createdKey, onCreate, onDismissCreated }) => {
    const [name, setName] = useState('');
    const [scopes, setScopes] = useState([]);
    const [expiresInDays, setExpiresInDays] = useState('90');

    // O que ainda falta para liberar o botão (mostrado ao lado dele)
    const missing = [
        !name.trim() && 'o nome da chave',
        scopes.length === 0 && 'ao menos um escopo',
    ].filter(Boolean);

    const toggleScope = (scope) => {
        setScopes((prev) => (prev.includes(scope) ? prev.filter((s) => s !== scope) : [...prev, scope]));
    };

    // Sem <form>: esta seção fica dentro do <form> do SettingsModal e forms aninhados
    // fazem o clique submeter o formulário externo (recarregando a página).
    const handleSubmit = async (e) => {
        if (e) {
            e.preventDefault();
            e.stopPropagation();
        }
        if (!name.trim()) {
            toast.error('Dê um nome para a chave MCP.');
            return;
        }
        if (scopes.length === 0) {
            toast.error('Selecione ao menos um escopo.');
            return;
        }
        const ok = await onCreate({ name, scopes, expiresInDays });
        if (ok) {
            setName('');
            setScopes([]);
        }
    };

    const handleCopy = async () => {
        if (await copyText(createdKey?.api_key)) toast.success('Chave copiada!');
        else toast.error('Não foi possível copiar a chave.');
    };

    return (
        <div className="space-y-4">
            <div role="group" aria-label="Criar chave MCP" className="bg-gray-50 dark:bg-white/5 p-5 rounded-[1.5rem] border border-gray-100 dark:border-white/5 space-y-4">
                <h4 className="text-sm font-semibold text-gray-700 dark:text-gray-300">Criar chave MCP</h4>
                <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
                    <label className="flex-1 flex flex-col gap-1">
                        <span className="text-xs font-semibold text-gray-600 dark:text-gray-300">Nome da chave *</span>
                        <input
                            type="text"
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                            onKeyDown={(e) => {
                                // Enter cria a chave sem submeter o formulário externo das Configurações
                                if (e.key === 'Enter') handleSubmit(e);
                            }}
                            placeholder="Ex: Assistente de IA do comercial"
                            maxLength={100}
                            disabled={creating}
                            aria-label="Nome da chave MCP"
                            className="w-full p-2.5 border border-gray-200 dark:border-white/10 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none bg-white dark:bg-[#1f2937]/50 text-gray-900 dark:text-white placeholder:text-gray-400 text-sm"
                        />
                    </label>
                    <div className="flex flex-col gap-1 sm:w-44">
                        <span className="text-xs font-semibold text-gray-600 dark:text-gray-300">Validade</span>
                        <McpSelect
                            value={expiresInDays}
                            options={EXPIRATION_OPTIONS}
                            onChange={setExpiresInDays}
                            disabled={creating}
                            ariaLabel="Validade da chave"
                        />
                    </div>
                </div>
                <McpScopeSelector catalog={catalog} selected={scopes} onToggle={toggleScope} disabled={creating} />
                <div className="flex items-center justify-end gap-3">
                    {missing.length > 0 && !creating && (
                        <span data-testid="mcp-missing-hint" className="text-xs text-amber-600 dark:text-amber-400">
                            Falta: {missing.join(' e ')}
                        </span>
                    )}
                    <button
                        type="button"
                        onClick={handleSubmit}
                        disabled={creating || !name.trim() || scopes.length === 0}
                        className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl font-semibold text-sm transition-all flex items-center gap-2 disabled:opacity-50"
                    >
                        <FiPlus size={16} /> {creating ? 'Criando...' : 'Criar chave MCP'}
                    </button>
                </div>
            </div>

            {createdKey && (
                <div className="bg-amber-500/10 border-2 border-amber-500/30 p-5 rounded-[1.5rem] space-y-3">
                    <div className="flex gap-2 text-amber-600 dark:text-amber-400">
                        <FiAlertTriangle className="w-5 h-5 flex-shrink-0 mt-0.5" />
                        <div>
                            <h5 className="font-bold text-sm">Copie a chave agora</h5>
                            <p className="text-xs mt-1">Ela é exibida uma única vez. Depois só será possível revogá-la e criar outra.</p>
                        </div>
                    </div>
                    <div className="flex items-center gap-2 bg-white dark:bg-[#1a2234] border border-amber-500/20 p-3 rounded-xl font-mono text-sm text-gray-800 dark:text-white">
                        <span data-testid="mcp-created-key" className="flex-1 select-all break-all">{createdKey.api_key}</span>
                        <button type="button" onClick={handleCopy} title="Copiar chave" aria-label="Copiar chave MCP"
                            className="p-2 bg-amber-500/10 hover:bg-amber-500/20 text-amber-600 dark:text-amber-400 rounded-lg">
                            <FiCopy size={16} />
                        </button>
                    </div>
                    <div className="flex justify-end">
                        <button type="button" onClick={onDismissCreated} className="text-xs font-semibold text-amber-600 dark:text-amber-400 hover:underline">
                            Já copiei, ocultar
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
};

export default McpAccessKeyForm;
