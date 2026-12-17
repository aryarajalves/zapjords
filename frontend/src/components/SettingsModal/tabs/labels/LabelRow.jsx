import React from 'react';
import { FiFolder } from 'react-icons/fi';
import LabelActions, { dragProps } from './LabelActions';
import { LabelMeta } from './LabelCard';

/** Etiqueta em uma linha só (visualização em lista compacta). */
const LabelRow = ({ label, onEdit, onDelete, onTransfer, onShowUsage, labelFolders = [], allFolders = [], onSaveFolders, savingFolder }) => (
    <div
        {...dragProps(label)}
        data-testid="label-row"
        className="flex items-center gap-3 px-3 py-2 bg-white dark:bg-gray-800 hover:bg-gray-50 dark:hover:bg-white/5 transition-colors"
    >
        <span className="w-3 h-3 rounded-full shrink-0" style={{ backgroundColor: label.color }} />
        <span className="flex-1 min-w-0 text-sm font-bold text-gray-800 dark:text-gray-200 truncate" title={label.name}>
            {label.name}
        </span>
        {labelFolders.length > 0 && (
            <span
                className="hidden md:inline-flex items-center gap-1 max-w-[160px] text-[10px] font-bold text-amber-600 dark:text-amber-400"
                title={labelFolders.map((f) => f.name).join(', ')}
            >
                <FiFolder size={10} className="shrink-0" />
                <span className="truncate">{labelFolders.map((f) => f.name).join(', ')}</span>
            </span>
        )}
        <span className="hidden sm:block shrink-0 text-right">
            <LabelMeta label={label} onShowUsage={onShowUsage} />
        </span>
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

export default LabelRow;
