import React, { useState } from 'react';
import { FiFolder, FiFolderPlus, FiEdit2, FiTrash2, FiChevronDown, FiChevronRight } from 'react-icons/fi';
import { ALL_FOLDERS, NO_FOLDER } from './labelListUtils';

/**
 * Pastas recolhíveis da tela de Marcadores. Clicar escolhe qual pasta mostrar;
 * soltar uma etiqueta (arrastada) numa pasta adiciona a etiqueta nela.
 */
const LabelFolderBar = ({
    folders = [],
    totalCount = 0,
    noFolderCount = 0,
    selected = ALL_FOLDERS,
    onSelect,
    onCreate,
    onRename,
    onDelete,
    onDropLabel,
}) => {
    const [collapsed, setCollapsed] = useState(false);
    const [dragOver, setDragOver] = useState(null);

    const chipClass = (active, isOver) => `group inline-flex items-center gap-1.5 pl-3 pr-2 py-1.5 rounded-xl border text-xs font-bold transition-all cursor-pointer max-w-[220px] ${
        isOver
            ? 'border-emerald-500 bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 scale-105'
            : active
                ? 'border-blue-500 bg-blue-500/10 text-blue-600 dark:text-blue-400'
                : 'border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-white/5 text-gray-600 dark:text-gray-300 hover:border-blue-400'
    }`;

    const dropProps = (folder) => ({
        onDragOver: (e) => { e.preventDefault(); setDragOver(folder.id); },
        onDragLeave: () => setDragOver(null),
        onDrop: (e) => {
            e.preventDefault();
            setDragOver(null);
            const labelId = Number(e.dataTransfer.getData('text/label-id'));
            if (labelId) onDropLabel?.(folder, labelId);
        },
    });

    const count = (n) => (
        <span className="text-[10px] font-semibold opacity-70 bg-black/5 dark:bg-white/10 px-1.5 rounded-md shrink-0">{n}</span>
    );

    return (
        <div className="p-3 rounded-2xl border border-gray-100 dark:border-white/5 bg-white/50 dark:bg-white/[0.02]">
            <div className="flex items-center justify-between gap-2">
                <button
                    type="button"
                    onClick={() => setCollapsed((c) => !c)}
                    className="flex items-center gap-1.5 text-xs font-bold text-gray-700 dark:text-gray-300 cursor-pointer"
                >
                    {collapsed ? <FiChevronRight size={14} /> : <FiChevronDown size={14} />}
                    <FiFolder size={14} className="text-amber-500" />
                    Pastas
                    {count(folders.length)}
                </button>
                <button
                    type="button"
                    id="btn-new-label-folder"
                    onClick={onCreate}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-bold text-blue-600 dark:text-blue-400 hover:bg-blue-500/10 transition-colors cursor-pointer"
                >
                    <FiFolderPlus size={14} />
                    Nova pasta
                </button>
            </div>

            {!collapsed && (
                <div className="flex flex-wrap gap-2 mt-3">
                    <button type="button" onClick={() => onSelect(ALL_FOLDERS)} className={chipClass(selected === ALL_FOLDERS)}>
                        Todas {count(totalCount)}
                    </button>
                    <button type="button" onClick={() => onSelect(NO_FOLDER)} className={chipClass(selected === NO_FOLDER)}>
                        Sem pasta {count(noFolderCount)}
                    </button>
                    {folders.map((folder) => {
                        const active = String(selected) === String(folder.id);
                        return (
                            <div
                                key={folder.id}
                                role="button"
                                tabIndex={0}
                                data-testid={`label-folder-${folder.id}`}
                                onClick={() => onSelect(folder.id)}
                                onKeyDown={(e) => e.key === 'Enter' && onSelect(folder.id)}
                                className={chipClass(active, dragOver === folder.id)}
                                {...dropProps(folder)}
                            >
                                <FiFolder size={12} className="shrink-0 text-amber-500" />
                                <span className="truncate" title={folder.name}>{folder.name}</span>
                                {count((folder.label_ids || []).length)}
                                {active && (
                                    <span className="flex items-center gap-0.5 ml-0.5">
                                        <button
                                            type="button"
                                            title="Renomear pasta"
                                            onClick={(e) => { e.stopPropagation(); onRename(folder); }}
                                            className="p-1 rounded-md hover:bg-blue-500/20 cursor-pointer"
                                        >
                                            <FiEdit2 size={11} />
                                        </button>
                                        <button
                                            type="button"
                                            title="Excluir pasta"
                                            onClick={(e) => { e.stopPropagation(); onDelete(folder); }}
                                            className="p-1 rounded-md hover:bg-red-500/20 hover:text-red-500 cursor-pointer"
                                        >
                                            <FiTrash2 size={11} />
                                        </button>
                                    </span>
                                )}
                            </div>
                        );
                    })}
                    {folders.length === 0 && (
                        <span className="text-[11px] text-gray-400 self-center">
                            Crie pastas para organizar. Depois arraste as etiquetas para elas ou use o botão de pasta em cada etiqueta.
                        </span>
                    )}
                </div>
            )}
        </div>
    );
};

export default LabelFolderBar;
