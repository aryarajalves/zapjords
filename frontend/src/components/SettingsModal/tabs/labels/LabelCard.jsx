import React from 'react';
import LabelActions, { LabelFolderBadges, dragProps } from './LabelActions';

export const LabelMeta = ({ label, onShowUsage }) => {
    const contacts = label.contact_count || 0;
    const places = (label.used_in || []).length;
    return (
        <span className="text-xs text-gray-400 dark:text-gray-500 leading-tight">
            {contacts === 1 ? '1 contato' : `${contacts} contatos`}
            {places > 0 && (
                <>
                    {' · '}
                    <button
                        type="button"
                        onClick={() => onShowUsage && onShowUsage(label)}
                        className="text-blue-500 hover:underline font-semibold cursor-pointer"
                        title="Ver onde esta etiqueta está configurada"
                    >
                        {places === 1 ? 'usada em 1 lugar' : `usada em ${places} lugares`}
                    </button>
                </>
            )}
        </span>
    );
};

const LabelCard = ({ label, onEdit, onDelete, onTransfer, onShowUsage, labelFolders = [], allFolders = [], onSaveFolders, savingFolder }) => (
    <div
        {...dragProps(label)}
        className="flex items-center justify-between p-3.5 bg-white dark:bg-gray-800 border border-gray-100 dark:border-white/5 rounded-xl hover:shadow-md transition-all group"
    >
        <div className="flex items-center gap-2.5 min-w-0 flex-1">
            <span
                className="w-3.5 h-3.5 rounded-full shrink-0"
                style={{ backgroundColor: label.color }}
            />
            <div className="flex flex-col min-w-0">
                <span className="text-sm font-bold text-gray-800 dark:text-gray-200 break-words pr-2 leading-tight">
                    {label.name}
                </span>
                {/* Cadastro único: contatos com a etiqueta e configurações ativas que a usam */}
                <LabelMeta label={label} onShowUsage={onShowUsage} />
                {label.is_legacy && (
                    <span className="text-[9px] font-bold text-blue-500 bg-blue-500/10 px-1.5 py-0.5 rounded-md mt-0.5 w-max">
                        Nas Conversas
                    </span>
                )}
                <LabelFolderBadges labelFolders={labelFolders} />
            </div>
        </div>
        <LabelActions
            label={label}
            labelFolders={labelFolders}
            allFolders={allFolders}
            onSaveFolders={onSaveFolders}
            savingFolder={savingFolder}
            onEdit={onEdit}
            onDelete={onDelete}
            onTransfer={onTransfer}
        />
    </div>
);

export default LabelCard;
