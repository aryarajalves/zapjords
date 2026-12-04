import React from 'react';
import { FiAlertTriangle } from 'react-icons/fi';
import { groupScopes } from './mcpAccessUtils';

// Checkboxes de escopos agrupados por área, com aviso nos escopos sensíveis (LGPD)
const McpScopeSelector = ({ catalog, selected, onToggle, disabled }) => {
    const groups = groupScopes(catalog);
    const hasSensitiveSelected = catalog.some((s) => s.sensivel && selected.includes(s.escopo));

    return (
        <div className="space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {groups.map((group) => (
                    <fieldset key={group.name} className="border border-gray-100 dark:border-white/5 rounded-xl p-3 space-y-2">
                        <legend className="px-1 text-[11px] font-bold uppercase text-gray-400">{group.name}</legend>
                        {group.scopes.map((scope) => (
                            <label key={scope.escopo} className="flex items-start gap-2 text-xs text-gray-700 dark:text-gray-300 cursor-pointer">
                                <input
                                    type="checkbox"
                                    className="mt-0.5 accent-indigo-600"
                                    checked={selected.includes(scope.escopo)}
                                    onChange={() => onToggle(scope.escopo)}
                                    disabled={disabled}
                                    aria-label={scope.escopo}
                                />
                                <span>
                                    <span className="font-mono font-semibold text-indigo-600 dark:text-indigo-400">{scope.escopo}</span>
                                    {scope.escrita && <span className="ml-1 text-[10px] font-bold text-amber-500">(escrita)</span>}
                                    {scope.sensivel && <span className="ml-1 text-[10px] font-bold text-red-500">(sensível)</span>}
                                    <span className="block text-gray-500 dark:text-gray-400">{scope.descricao}</span>
                                </span>
                            </label>
                        ))}
                    </fieldset>
                ))}
            </div>
            {hasSensitiveSelected && (
                <div role="alert" className="flex gap-2 bg-red-500/10 border border-red-500/30 text-red-600 dark:text-red-400 rounded-xl p-3 text-xs">
                    <FiAlertTriangle className="flex-shrink-0 mt-0.5" />
                    <span>
                        O escopo <strong>conversas:ler</strong> libera o conteúdo das conversas (dados pessoais protegidos pela LGPD).
                        Conceda apenas a integrações confiáveis e com finalidade definida.
                    </span>
                </div>
            )}
        </div>
    );
};

export default McpScopeSelector;
