import React from 'react';
import { FiFolder } from 'react-icons/fi';

export const ALL_FOLDERS = 'all';
export const NO_FOLDER = 'none';

/**
 * Chips de pasta no topo do dropdown de "Etiquetas do Contato".
 * Clicar numa pasta mostra só as etiquetas dela (mesmo padrão da tela de Marcadores).
 */
const ContactLabelFolderFilter = ({ groups = [], noFolderCount = 0, totalCount = 0, selected = ALL_FOLDERS, onSelect }) => {
    if (groups.length === 0) return null;

    const chipClass = (active) => `inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl border text-[11px] font-bold transition-all cursor-pointer max-w-[180px] ${
        active
            ? 'border-emerald-500/60 bg-emerald-500/15 text-emerald-300'
            : 'border-white/10 bg-white/5 text-slate-400 hover:border-emerald-500/40 hover:text-slate-200'
    }`;

    const count = (n) => (
        <span className="text-[10px] font-semibold opacity-70 bg-white/10 px-1.5 rounded-md shrink-0">{n}</span>
    );

    const chip = (key, label, n, active, withIcon = false) => (
        <button
            key={key}
            type="button"
            data-testid={`contact-label-folder-${key}`}
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => onSelect(key)}
            className={chipClass(active)}
        >
            {withIcon && <FiFolder size={11} className="shrink-0 text-amber-500" />}
            <span className="truncate" title={label}>{label}</span>
            {count(n)}
        </button>
    );

    return (
        <div className="flex flex-wrap gap-1.5 px-1 pb-2 mb-1 border-b border-white/5">
            {chip(ALL_FOLDERS, 'Todas', totalCount, selected === ALL_FOLDERS)}
            {groups.map((g) => chip(String(g.id), g.name, g.items.length, String(selected) === String(g.id), true))}
            {noFolderCount > 0 && chip(NO_FOLDER, 'Sem pasta', noFolderCount, selected === NO_FOLDER)}
        </div>
    );
};

export default ContactLabelFolderFilter;
