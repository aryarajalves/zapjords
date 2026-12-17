import React from 'react';
import { FiGrid, FiList } from 'react-icons/fi';
import { SORT_OPTIONS } from './labelListUtils';

/** Visualização (cards ou lista), filtro "Sem uso" e ordenação. */
const LabelsToolbar = ({ view, onViewChange, onlyUnused, onOnlyUnusedChange, sort, onSortChange, unusedCount = 0 }) => {
    const viewBtn = (value, Icon, title) => (
        <button
            type="button"
            title={title}
            aria-pressed={view === value}
            onClick={() => onViewChange(value)}
            className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                view === value ? 'bg-blue-500/15 text-blue-600 dark:text-blue-400' : 'text-gray-400 hover:text-gray-600 dark:hover:text-gray-200'
            }`}
        >
            <Icon size={14} />
        </button>
    );

    return (
        <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-0.5 p-0.5 rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-white/5">
                {viewBtn('cards', FiGrid, 'Ver em cards')}
                {viewBtn('list', FiList, 'Ver em lista compacta')}
            </div>
            <button
                type="button"
                id="btn-filter-unused-labels"
                aria-pressed={onlyUnused}
                onClick={() => onOnlyUnusedChange(!onlyUnused)}
                title="Etiquetas com 0 contatos e sem uso em nenhuma configuração"
                className={`px-2.5 py-1.5 rounded-xl border text-xs font-bold transition-colors cursor-pointer ${
                    onlyUnused
                        ? 'border-amber-500 bg-amber-500/10 text-amber-600 dark:text-amber-400'
                        : 'border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-white/5 text-gray-600 dark:text-gray-300 hover:border-amber-400'
                }`}
            >
                Sem uso ({unusedCount})
            </button>
            <select
                id="select-sort-labels"
                value={sort}
                onChange={(e) => onSortChange(e.target.value)}
                className="px-2.5 py-1.5 rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-gray-800 text-xs font-bold text-gray-700 dark:text-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500 cursor-pointer"
            >
                {SORT_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
            </select>
        </div>
    );
};

export default LabelsToolbar;
