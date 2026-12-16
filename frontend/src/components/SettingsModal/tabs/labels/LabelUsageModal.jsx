import React from 'react';
import ReactDOM from 'react-dom';
import { FiTag, FiX } from 'react-icons/fi';
import LabelUsageList from './LabelUsageList';

const LabelUsageModal = ({ label, onClose }) => {
    if (!label) return null;
    const usedIn = label.used_in || [];

    return ReactDOM.createPortal(
        <div className="fixed inset-0 z-[200] flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm animate-in fade-in duration-200">
            <div className="bg-white dark:bg-[#1e293b] w-full max-w-md max-h-[80vh] flex flex-col rounded-3xl shadow-2xl border border-gray-100 dark:border-white/5 animate-in zoom-in-95 duration-200">
                <div className="flex items-center justify-between gap-3 p-5 border-b border-gray-100 dark:border-white/5">
                    <div className="flex items-center gap-2 min-w-0">
                        <FiTag className="text-blue-500 shrink-0" />
                        <h3 className="text-sm font-bold text-gray-900 dark:text-white truncate">
                            Onde "{label.name}" é usada ({usedIn.length})
                        </h3>
                    </div>
                    <button type="button" onClick={onClose} className="p-1.5 text-gray-400 hover:text-gray-600 dark:hover:text-white rounded-lg cursor-pointer" title="Fechar">
                        <FiX size={16} />
                    </button>
                </div>
                <div className="p-5 overflow-y-auto custom-scrollbar">
                    <LabelUsageList usedIn={usedIn} />
                </div>
            </div>
        </div>,
        document.body
    );
};

export default LabelUsageModal;
