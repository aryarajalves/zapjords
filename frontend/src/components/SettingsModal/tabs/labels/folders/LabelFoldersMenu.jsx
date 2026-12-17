import React, { useEffect, useRef, useState } from 'react';
import { FiFolder, FiCheck } from 'react-icons/fi';

/**
 * Menu "Pastas" de uma etiqueta: marca/desmarca em quais pastas ela fica
 * (pode ficar em várias). Salva ao clicar em "Salvar".
 */
const LabelFoldersMenu = ({ label, folders = [], currentIds = [], onSave, onClose, saving }) => {
    const [selected, setSelected] = useState(new Set(currentIds));
    const ref = useRef(null);

    useEffect(() => {
        const onClick = (e) => { if (ref.current && !ref.current.contains(e.target)) onClose(); };
        const onKey = (e) => { if (e.key === 'Escape') onClose(); };
        document.addEventListener('mousedown', onClick);
        document.addEventListener('keydown', onKey);
        return () => {
            document.removeEventListener('mousedown', onClick);
            document.removeEventListener('keydown', onKey);
        };
    }, [onClose]);

    const toggle = (id) => setSelected((prev) => {
        const next = new Set(prev);
        if (next.has(id)) next.delete(id); else next.add(id);
        return next;
    });

    return (
        <div
            ref={ref}
            data-testid="label-folders-menu"
            className="absolute right-0 top-full mt-1 z-50 w-60 p-2 rounded-xl bg-white dark:bg-gray-900 border border-gray-200 dark:border-white/10 shadow-2xl"
        >
            <p className="px-2 pb-1.5 text-[10px] font-bold uppercase tracking-wider text-gray-400 truncate" title={label.name}>
                Pastas de "{label.name}"
            </p>
            {folders.length === 0 ? (
                <p className="px-2 py-2 text-xs text-gray-500">Nenhuma pasta criada ainda. Use "Nova pasta" acima.</p>
            ) : (
                <div className="space-y-0.5 max-h-64 overflow-x-hidden overflow-y-auto no-scrollbar">
                    {folders.map((folder) => {
                        const on = selected.has(folder.id);
                        return (
                            <button
                                key={folder.id}
                                type="button"
                                onClick={() => toggle(folder.id)}
                                className={`w-full flex items-center gap-2 px-2 py-1.5 rounded-lg text-xs font-semibold text-left cursor-pointer transition-colors outline-none focus:outline-none ${
                                    on ? 'bg-blue-500/10 text-blue-600 dark:text-blue-400' : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-white/5'
                                }`}
                            >
                                <span className={`w-4 h-4 rounded border flex items-center justify-center shrink-0 ${on ? 'bg-blue-600 border-blue-600 text-white' : 'border-gray-300 dark:border-white/20'}`}>
                                    {on && <FiCheck size={11} />}
                                </span>
                                <FiFolder size={12} className="text-amber-500 shrink-0" />
                                <span className="truncate" title={folder.name}>{folder.name}</span>
                            </button>
                        );
                    })}
                </div>
            )}
            {folders.length > 0 && (
                <div className="flex justify-end gap-1.5 pt-2 mt-1 border-t border-gray-100 dark:border-white/5">
                    <button type="button" onClick={onClose} className="px-2.5 py-1 text-xs font-bold text-gray-500 hover:text-gray-700 dark:hover:text-gray-200 cursor-pointer">
                        Cancelar
                    </button>
                    <button
                        type="button"
                        disabled={saving}
                        onClick={() => onSave([...selected])}
                        className="px-3 py-1 text-xs font-bold text-white bg-blue-600 hover:bg-blue-700 rounded-lg disabled:opacity-50 cursor-pointer"
                    >
                        {saving ? 'Salvando...' : 'Salvar'}
                    </button>
                </div>
            )}
        </div>
    );
};

export default LabelFoldersMenu;
