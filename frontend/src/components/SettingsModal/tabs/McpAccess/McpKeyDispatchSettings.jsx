import React from 'react';
import { FiSend, FiAlertTriangle } from 'react-icons/fi';
import { dispatchProblem } from './mcpAccessUtils';

// Opção B por chave: confirmação automática de disparos via MCP, com teto de contatos.
// Desligada (padrão), todo disparo preparado pela chave precisa ser aprovado na aba Aprovações.
const McpKeyDispatchSettings = ({ keyName, value, onChange, disabled }) => {
    const set = (field, v) => onChange({ ...value, [field]: v });
    const problem = dispatchProblem(value);
    const inputClass = 'w-28 p-2 border border-gray-200 dark:border-white/10 rounded-lg bg-white dark:bg-[#1f2937]/50 text-gray-900 dark:text-white text-xs outline-none focus:ring-2 focus:ring-indigo-500 disabled:opacity-50';

    return (
        <div className="border border-gray-100 dark:border-white/5 rounded-xl p-3 space-y-2">
            <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs font-semibold text-gray-700 dark:text-gray-300">
                    <FiSend className="text-indigo-500" /> Confirmação automática de disparos
                </div>
                <button
                    type="button"
                    role="switch"
                    aria-checked={value.auto_confirm}
                    aria-label={`Confirmação automática de disparos da chave ${keyName}`}
                    onClick={() => set('auto_confirm', !value.auto_confirm)}
                    disabled={disabled}
                    className={`relative w-10 h-5 rounded-full transition-colors disabled:opacity-50 ${value.auto_confirm ? 'bg-indigo-600' : 'bg-gray-300 dark:bg-white/15'}`}
                >
                    <span className={`absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white shadow transition-transform ${value.auto_confirm ? 'translate-x-5' : ''}`} />
                </button>
            </div>
            <p className="text-[11px] text-gray-500 dark:text-gray-400">
                {value.auto_confirm
                    ? 'A IA pode confirmar sozinha (com o código da prévia) disparos dentro dos tetos abaixo. Acima deles, continua precisando de aprovação.'
                    : 'Desligada: todo disparo preparado por esta chave aguarda sua aprovação na aba Aprovações.'}
            </p>
            {value.auto_confirm && (
                <>
                    <div className="flex flex-wrap items-end gap-3">
                        <label className="flex flex-col gap-1 text-[11px] text-gray-600 dark:text-gray-300">
                            Teto por disparo *
                            <input type="number" min="1" value={value.max_contacts} onChange={(e) => set('max_contacts', e.target.value)}
                                disabled={disabled} aria-label="Teto de contatos por disparo" className={inputClass} />
                        </label>
                        <label className="flex flex-col gap-1 text-[11px] text-gray-600 dark:text-gray-300">
                            Teto em 24h (opcional)
                            <input type="number" min="1" value={value.daily_max_contacts} onChange={(e) => set('daily_max_contacts', e.target.value)}
                                disabled={disabled} aria-label="Teto de contatos em 24 horas" className={inputClass} />
                        </label>
                    </div>
                    <div className="flex gap-2 text-[11px] text-amber-600 dark:text-amber-400">
                        <FiAlertTriangle className="flex-shrink-0 mt-0.5" />
                        <span>Disparos geram custo na Meta e não podem ser desfeitos depois de enviados.</span>
                    </div>
                </>
            )}
            {problem && <div data-testid="dispatch-settings-problem" className="text-[11px] text-red-500">{problem}</div>}
        </div>
    );
};

export default McpKeyDispatchSettings;
