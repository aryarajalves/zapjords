import React from 'react';
import { FiFolder, FiChevronDown, FiChevronRight } from 'react-icons/fi';

/**
 * Cabeçalho de um grupo (pasta) dentro dos seletores de etiqueta.
 * `actions` são botões extras (ex.: "Marcar pasta"); o clique no nome recolhe/abre.
 */
const FolderGroupHeader = ({ name, count, collapsed, onToggle, actions, isNoFolder = false }) => (
    <div className="flex items-center justify-between gap-2 px-2 pt-2 pb-1">
        <button
            type="button"
            onClick={onToggle}
            className="flex items-center gap-1.5 min-w-0 text-[10px] font-black uppercase tracking-wider text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 cursor-pointer"
        >
            {collapsed ? <FiChevronRight size={12} className="shrink-0" /> : <FiChevronDown size={12} className="shrink-0" />}
            {!isNoFolder && <FiFolder size={11} className="shrink-0 text-amber-500" />}
            <span className="truncate" title={name}>{name}</span>
            <span className="font-semibold opacity-70 shrink-0">({count})</span>
        </button>
        {actions && <div className="flex items-center gap-1 shrink-0">{actions}</div>}
    </div>
);

export const folderActionClass = (active, tone = 'purple') => {
    const tones = {
        purple: active ? 'bg-purple-600 text-white' : 'bg-gray-200/60 dark:bg-gray-700 text-gray-500 hover:bg-purple-100 hover:text-purple-600',
        rose: active ? 'bg-rose-600 text-white' : 'bg-gray-200/60 dark:bg-gray-700 text-gray-500 hover:bg-rose-100 hover:text-rose-600',
        blue: active ? 'bg-blue-600 text-white' : 'bg-gray-200/60 dark:bg-gray-700 text-gray-500 hover:bg-blue-100 hover:text-blue-600',
    };
    return `px-2 py-0.5 rounded-lg text-[9px] font-black uppercase transition-all cursor-pointer ${tones[tone]}`;
};

export default FolderGroupHeader;
