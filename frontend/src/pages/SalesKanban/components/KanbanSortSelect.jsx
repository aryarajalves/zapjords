import React from 'react';

export const KANBAN_SORT_OPTIONS = [
    { value: 'recent', label: 'Mais recente na etapa' },
    { value: 'oldest', label: 'Mais antigo na etapa' },
    { value: 'name_asc', label: 'Nome A → Z' },
    { value: 'name_desc', label: 'Nome Z → A' },
    { value: 'value_desc', label: 'Maior valor' }
];

export function KanbanSortSelect({ value = 'recent', onChange }) {
    if (!onChange) return null;
    return (
        <div className="relative">
            <select
                data-testid="kanban-sort-select"
                value={value}
                onChange={(e) => onChange(e.target.value)}
                title="Ordenar os cards de cada coluna"
                className="px-2.5 py-1 rounded-lg text-[11px] font-bold border transition-all cursor-pointer appearance-none pr-6 bg-slate-950/60 text-slate-300 border-white/10 hover:border-blue-500/30 hover:text-blue-300"
            >
                {KANBAN_SORT_OPTIONS.map(opt => (
                    <option key={opt.value} value={opt.value} className="bg-slate-900 text-white">
                        ↕ {opt.label}
                    </option>
                ))}
            </select>
            <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-1.5 text-slate-400 text-[8px]">
                ▼
            </div>
        </div>
    );
}
