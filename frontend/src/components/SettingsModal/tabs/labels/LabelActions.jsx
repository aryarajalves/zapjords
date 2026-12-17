import React, { useRef, useState } from 'react';
import { FiEdit2, FiTrash2, FiRepeat, FiFolder } from 'react-icons/fi';
import LabelFoldersMenu from './folders/LabelFoldersMenu';

const btn = 'p-1.5 text-gray-400 rounded-lg transition-colors cursor-pointer';

/** Botões de cada etiqueta (pastas, transferir, editar, excluir), usados no card e na linha compacta. */
const LabelActions = ({ label, labelFolders = [], allFolders = [], onSaveFolders, savingFolder, onEdit, onDelete, onTransfer }) => {
    const [menuOpen, setMenuOpen] = useState(false);
    const canUseFolders = label.id > 0 && !!onSaveFolders;
    const folderBtnRef = useRef(null);

    return (
        <div className="relative flex items-center gap-0.5 shrink-0">
            {canUseFolders && (
                <button
                    ref={folderBtnRef}
                    type="button"
                    onClick={() => setMenuOpen((o) => !o)}
                    className={`${btn} hover:text-amber-500 hover:bg-amber-500/10 ${labelFolders.length ? 'text-amber-500' : ''}`}
                    title="Escolher pastas desta etiqueta"
                >
                    <FiFolder size={14} />
                </button>
            )}
            <button
                type="button"
                onClick={() => onTransfer && onTransfer(label)}
                className={`${btn} hover:text-emerald-500 hover:bg-emerald-500/10 dark:hover:bg-emerald-500/20`}
                title="Transferir contatos para outra etiqueta"
            >
                <FiRepeat size={14} />
            </button>
            <button
                type="button"
                onClick={() => onEdit(label)}
                className={`${btn} hover:text-blue-500 hover:bg-blue-500/10 dark:hover:bg-blue-500/20`}
                title="Editar Marcador"
            >
                <FiEdit2 size={14} />
            </button>
            <button
                type="button"
                onClick={() => onDelete(label)}
                className={`${btn} hover:text-red-500 hover:bg-red-500/10 dark:hover:bg-red-500/20`}
                title="Excluir Marcador"
            >
                <FiTrash2 size={14} />
            </button>
            {menuOpen && (
                <LabelFoldersMenu
                    label={label}
                    anchorRef={folderBtnRef}
                    folders={allFolders}
                    currentIds={labelFolders.map((f) => f.id)}
                    saving={savingFolder}
                    onClose={() => setMenuOpen(false)}
                    onSave={async (ids) => {
                        const ok = await onSaveFolders(label, ids);
                        if (ok) setMenuOpen(false);
                    }}
                />
            )}
        </div>
    );
};

/** Nomes das pastas da etiqueta, em selos pequenos. */
export const LabelFolderBadges = ({ labelFolders = [] }) => {
    if (!labelFolders.length) return null;
    return (
        <span className="flex flex-wrap gap-1 mt-1">
            {labelFolders.map((f) => (
                <span
                    key={f.id}
                    title={f.name}
                    className="inline-flex items-center gap-1 max-w-[120px] text-[9px] font-bold text-amber-600 dark:text-amber-400 bg-amber-500/10 px-1.5 py-0.5 rounded-md"
                >
                    <FiFolder size={9} className="shrink-0" />
                    <span className="truncate">{f.name}</span>
                </span>
            ))}
        </span>
    );
};

/** Props de arrastar (para soltar a etiqueta numa pasta). */
export const dragProps = (label) => (label.id > 0 ? {
    draggable: true,
    onDragStart: (e) => {
        e.dataTransfer.setData('text/label-id', String(label.id));
        e.dataTransfer.effectAllowed = 'copy';
    },
} : {});

export default LabelActions;
