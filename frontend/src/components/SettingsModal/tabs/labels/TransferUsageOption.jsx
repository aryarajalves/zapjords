import React from 'react';
import { FiAlertTriangle } from 'react-icons/fi';
import LabelUsageList from './LabelUsageList';

/**
 * Na transferência, oferece aplicar a mudança também nos lugares onde a
 * etiqueta de origem é usada (configurações ativas).
 */
const TransferUsageOption = ({ usedIn = [], action, sourceName, targetName, checked, onChange }) => {
    if (!usedIn.length) return null;
    const target = targetName || 'a nova etiqueta';
    const places = usedIn.length === 1 ? '1 lugar' : `${usedIn.length} lugares`;
    const optionText = action === 'copy'
        ? `Adicionar "${target}" junto de "${sourceName}" nesses lugares`
        : `Trocar "${sourceName}" por "${target}" também nesses lugares`;

    return (
        <div className="mb-6 p-3 rounded-2xl bg-amber-500/10 border border-amber-500/30 text-left">
            <p className="flex items-center gap-1.5 text-xs font-bold text-amber-600 dark:text-amber-400 mb-3">
                <FiAlertTriangle size={14} />
                "{sourceName}" está em uso em {places}.
            </p>
            <LabelUsageList usedIn={usedIn} />
            <label className="mt-3 flex items-start gap-2 cursor-pointer text-xs font-semibold text-gray-700 dark:text-gray-200">
                <input
                    type="checkbox"
                    data-testid="transfer-update-configs"
                    checked={checked}
                    onChange={(e) => onChange(e.target.checked)}
                    className="mt-0.5 accent-blue-600"
                />
                <span>
                    {optionText}
                    {action === 'copy' && (
                        <span className="block text-[10px] font-normal opacity-75 mt-0.5">
                            Onde só cabe uma etiqueta, nada muda.
                        </span>
                    )}
                </span>
            </label>
        </div>
    );
};

export default TransferUsageOption;
