import React, { useState } from 'react';
import { FiSend, FiAlertTriangle } from 'react-icons/fi';

// Opção B por chave: confirmação automática de disparos via MCP, com teto de contatos.
// Desligada (padrão), todo disparo preparado pela chave precisa ser aprovado na aba Aprovações.
const McpKeyDispatchSettings = ({ apiKey, saving, onSave }) => {
    const [autoConfirm, setAutoConfirm] = useState(Boolean(apiKey.dispatch_auto_confirm));
    const [maxContacts, setMaxContacts] = useState(apiKey.dispatch_max_contacts ? String(apiKey.dispatch_max_contacts) : '');
    const [dailyMax, setDailyMax] = useState(apiKey.dispatch_daily_max_contacts ? String(apiKey.dispatch_daily_max_contacts) : '');

    const max = Number(maxContacts) || 0;
    const daily = Number(dailyMax) || 0;
    let problem = null;
    if (autoConfirm && max <= 0) problem = 'Informe o teto de contatos por disparo.';
    else if (autoConfirm && daily > 0 && daily < max) problem = 'O teto em 24h deve ser maior ou igual ao teto por disparo.';

    const changed = autoConfirm !== Boolean(apiKey.dispatch_auto_confirm)
        || (maxContacts || '') !== (apiKey.dispatch_max_contacts ? String(apiKey.dispatch_max_contacts) : '')
        || (dailyMax || '') !== (apiKey.dispatch_daily_max_contacts ? String(apiKey.dispatch_daily_max_contacts) : '');

    const handleSave = () => {
        if (problem) return;
        onSave(apiKey, {
            auto_confirm: autoConfirm,
            max_contacts: max > 0 ? max : null,
            daily_max_contacts: daily > 0 ? daily : null,
        });
    };

    const inputClass = 'w-28 p-2 border border-gray-200 dark:border-white/10 rounded-lg bg-white dark:bg-[#1f2937]/50 text-gray-900 dark:text-white text-xs outline-none focus:ring-2 focus:ring-indigo-500 disabled:opacity-50';

    return (
        <div className="border-t border-gray-100 dark:border-white/5 pt-3 space-y-2">
            <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs font-semibold text-gray-700 dark:text-gray-300">
                    <FiSend className="text-indigo-500" /> Confirmação automática de disparos
                </div>
                <button
                    type="button"
                    role="switch"
                    aria-checked={autoConfirm}
                    aria-label={`Confirmação automática de disparos da chave ${apiKey.name}`}
                    onClick={() => setAutoConfirm((v) => !v)}
                    disabled={saving}
                    className={`relative w-10 h-5 rounded-full transition-colors disabled:opacity-50 ${autoConfirm ? 'bg-indigo-600' : 'bg-gray-300 dark:bg-white/15'}`}
                >
                    <span className={`absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white shadow transition-transform ${autoConfirm ? 'translate-x-5' : ''}`} />
                </button>
            </div>
            <p className="text-[11px] text-gray-500 dark:text-gray-400">
                {autoConfirm
                    ? 'A IA pode confirmar sozinha (com o código da prévia) disparos dentro dos tetos abaixo. Acima deles, continua precisando de aprovação.'
                    : 'Desligada: todo disparo preparado por esta chave aguarda sua aprovação na aba Aprovações.'}
            </p>
            {autoConfirm && (
                <div className="flex flex-wrap items-end gap-3">
                    <label className="flex flex-col gap-1 text-[11px] text-gray-600 dark:text-gray-300">
                        Teto por disparo *
                        <input type="number" min="1" value={maxContacts} onChange={(e) => setMaxContacts(e.target.value)}
                            disabled={saving} aria-label="Teto de contatos por disparo" className={inputClass} />
                    </label>
                    <label className="flex flex-col gap-1 text-[11px] text-gray-600 dark:text-gray-300">
                        Teto em 24h (opcional)
                        <input type="number" min="1" value={dailyMax} onChange={(e) => setDailyMax(e.target.value)}
                            disabled={saving} aria-label="Teto de contatos em 24 horas" className={inputClass} />
                    </label>
                </div>
            )}
            {autoConfirm && (
                <div className="flex gap-2 text-[11px] text-amber-600 dark:text-amber-400">
                    <FiAlertTriangle className="flex-shrink-0 mt-0.5" />
                    <span>Disparos geram custo na Meta e não podem ser desfeitos depois de enviados.</span>
                </div>
            )}
            {(changed || problem) && (
                <div className="flex items-center justify-end gap-3">
                    {problem && <span data-testid="dispatch-settings-problem" className="text-[11px] text-red-500">{problem}</span>}
                    <button
                        type="button"
                        onClick={handleSave}
                        disabled={saving || Boolean(problem) || !changed}
                        className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-semibold disabled:opacity-50"
                    >
                        {saving ? 'Salvando...' : 'Salvar'}
                    </button>
                </div>
            )}
        </div>
    );
};

export default McpKeyDispatchSettings;
