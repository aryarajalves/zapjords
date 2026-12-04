import React from 'react';
import { FiAlertTriangle } from 'react-icons/fi';
import { groupScopes } from './mcpAccessUtils';
import McpScopeTooltip from './McpScopeTooltip';

// Escopos em grade compacta por área; avisos de LGPD (sensível) e de custo (disparos) quando marcados
const McpScopeSelector = ({ catalog, selected, onToggle, disabled }) => {
    const groups = groupScopes(catalog);
    const hasSensitiveSelected = catalog.some((s) => s.sensivel && selected.includes(s.escopo));
    const hasCostSelected = catalog.some((s) => s.custo && selected.includes(s.escopo));

    return (
        <div className="space-y-3">
            <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-gray-600 dark:text-gray-300">Escopos</span>
                <span className="text-[11px] text-gray-400">{selected.length} de {catalog.length} selecionados</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
                {groups.map((group) => (
                    <fieldset key={group.name} className="min-w-0 border border-gray-100 dark:border-white/5 bg-white/60 dark:bg-white/[0.02] rounded-xl p-2.5 space-y-1">
                        <legend className="sr-only">{group.name}</legend>
                        <div aria-hidden="true" className="text-[10px] font-bold uppercase tracking-wide text-gray-400 px-1">{group.name}</div>
                        {group.scopes.map((scope) => {
                            const checked = selected.includes(scope.escopo);
                            return (
                                <McpScopeTooltip key={scope.escopo} scope={scope} escopo={scope.escopo} className="block min-w-0">
                                <label
                                    className={`flex items-start gap-2 min-w-0 px-1.5 py-1 rounded-lg text-xs cursor-pointer transition-colors
                                        ${checked ? 'bg-indigo-500/10' : 'hover:bg-gray-100 dark:hover:bg-white/5'}`}
                                >
                                    <input
                                        type="checkbox"
                                        className="mt-0.5 accent-indigo-600"
                                        checked={checked}
                                        onChange={() => onToggle(scope.escopo)}
                                        disabled={disabled}
                                        aria-label={scope.escopo}
                                    />
                                    <span className="min-w-0 flex-1">
                                        <span className="flex items-center gap-1 flex-wrap">
                                            <span className="font-mono font-semibold text-indigo-600 dark:text-indigo-400">{scope.escopo}</span>
                                            {scope.escrita && <span className="text-[9px] font-bold uppercase px-1 rounded bg-amber-500/15 text-amber-500">escrita</span>}
                                            {scope.sensivel && <span className="text-[9px] font-bold uppercase px-1 rounded bg-red-500/15 text-red-500">LGPD</span>}
                                            {scope.custo && <span className="text-[9px] font-bold uppercase px-1 rounded bg-orange-500/15 text-orange-500">custo</span>}
                                        </span>
                                        <span className="block text-[11px] text-gray-500 dark:text-gray-400 truncate">{scope.descricao}</span>
                                    </span>
                                </label>
                                </McpScopeTooltip>
                            );
                        })}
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
            {hasCostSelected && (
                <div role="alert" data-testid="mcp-cost-warning" className="flex gap-2 bg-amber-500/10 border border-amber-500/30 text-amber-700 dark:text-amber-300 rounded-xl p-3 text-xs">
                    <FiAlertTriangle className="flex-shrink-0 mt-0.5" />
                    <span>
                        O escopo <strong>disparos:criar</strong> permite preparar disparos em massa, que geram custo na Meta.
                        Por padrão nada é enviado sem a sua aprovação na aba Aprovações.
                    </span>
                </div>
            )}
        </div>
    );
};

export default McpScopeSelector;
