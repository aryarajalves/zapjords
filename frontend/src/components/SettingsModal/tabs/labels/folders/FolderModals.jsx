import React, { useEffect, useState } from 'react';
import ReactDOM from 'react-dom';
import { FiFolderPlus, FiTrash2 } from 'react-icons/fi';

const Spinner = () => (
    <svg className="animate-spin h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
    </svg>
);

const Shell = ({ children }) => ReactDOM.createPortal(
    <div className="fixed inset-0 z-[200] flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm animate-in fade-in duration-200">
        <div className="bg-white dark:bg-[#1e293b] w-full max-w-sm p-6 rounded-3xl shadow-2xl border border-gray-100 dark:border-white/5 animate-in zoom-in-95 duration-200">
            {children}
        </div>
    </div>,
    document.body
);

export const FOLDER_NAME_MAX = 25;

const cancelClass = 'px-5 py-2.5 bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300 font-bold text-sm rounded-xl hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors';

/** Criar (folder = null) ou renomear pasta. Abre quando `open` é true. */
export const FolderFormModal = ({ open, folder, onClose, onSave, saving }) => {
    const [name, setName] = useState('');
    useEffect(() => { if (open) setName(folder?.name || ''); }, [open, folder]);
    if (!open) return null;
    const clean = name.trim();
    const submit = (e) => {
        e.preventDefault();
        if (clean && !saving) onSave(clean);
    };
    return (
        <Shell>
            <form onSubmit={submit}>
                <div className="flex items-center gap-3 mb-4">
                    <div className="w-11 h-11 bg-amber-500/10 text-amber-500 rounded-2xl flex items-center justify-center shrink-0">
                        <FiFolderPlus size={20} />
                    </div>
                    <h3 className="text-base font-bold text-gray-900 dark:text-white">
                        {folder ? 'Renomear pasta' : 'Nova pasta'}
                    </h3>
                </div>
                <input
                    autoFocus
                    id="input-label-folder-name"
                    type="text"
                    maxLength={FOLDER_NAME_MAX}
                    placeholder="Ex.: AstroWake, Bússola, Disparos..."
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="w-full px-3.5 py-2.5 mb-1 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white rounded-xl text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
                <p className="text-[10px] text-right text-gray-400 mb-4">{name.length}/{FOLDER_NAME_MAX}</p>
                <div className="flex gap-3 justify-end">
                    <button type="button" onClick={onClose} disabled={saving} className={cancelClass}>Cancelar</button>
                    <button
                        type="submit"
                        id="btn-save-label-folder"
                        disabled={!clean || saving}
                        className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-bold text-sm rounded-xl transition-all active:scale-95 disabled:opacity-50 flex items-center gap-2"
                    >
                        {saving && <Spinner />}
                        {folder ? 'Salvar' : 'Criar pasta'}
                    </button>
                </div>
            </form>
        </Shell>
    );
};

/** Confirmação de exclusão da pasta (as etiquetas continuam no cadastro). */
export const DeleteFolderModal = ({ folder, onClose, onConfirm, saving }) => {
    if (!folder) return null;
    const total = (folder.label_ids || []).length;
    return (
        <Shell>
            <div className="text-center">
                <div className="w-14 h-14 bg-red-100 dark:bg-red-900/30 rounded-2xl flex items-center justify-center text-red-500 mx-auto mb-4">
                    <FiTrash2 size={24} />
                </div>
                <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-2">Excluir pasta</h3>
                <p className="text-sm text-gray-500 dark:text-gray-400 mb-6">
                    Excluir a pasta <strong className="text-gray-700 dark:text-gray-200">"{folder.name}"</strong>?
                    {total > 0 && ` As ${total === 1 ? 'etiqueta dela continua' : `${total} etiquetas dela continuam`} no cadastro, só saem da pasta.`}
                </p>
                <div className="flex gap-3 justify-center">
                    <button type="button" onClick={onClose} disabled={saving} className={cancelClass}>Cancelar</button>
                    <button
                        type="button"
                        id="btn-confirm-delete-folder"
                        disabled={saving}
                        onClick={onConfirm}
                        className="px-5 py-2.5 bg-red-600 hover:bg-red-700 text-white font-bold text-sm rounded-xl transition-all active:scale-95 disabled:opacity-50 flex items-center gap-1.5"
                    >
                        {saving && <Spinner />}
                        Excluir pasta
                    </button>
                </div>
            </div>
        </Shell>
    );
};
