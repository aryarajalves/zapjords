import React from 'react';
import { FiExternalLink } from 'react-icons/fi';

// Abre a tela onde a etiqueta está configurada e fecha as Configurações
export const openUsagePlace = (view) => {
    if (!view || view === 'settings') return;
    window.dispatchEvent(new CustomEvent('close-settings'));
    window.dispatchEvent(new CustomEvent('navigate-view', { detail: view }));
};

export const groupUsages = (usedIn = []) => usedIn.reduce((acc, item) => {
    (acc[item.place] = acc[item.place] || []).push(item);
    return acc;
}, {});

const LabelUsageList = ({ usedIn = [] }) => {
    const groups = groupUsages(usedIn);
    return (
        <div className="space-y-3 text-left">
            {Object.entries(groups).map(([place, items]) => (
                <div key={place}>
                    <p className="text-[10px] font-black uppercase tracking-widest text-gray-400 dark:text-gray-500 mb-1">
                        {place} ({items.length})
                    </p>
                    <ul className="space-y-1">
                        {items.map((item, idx) => (
                            <li
                                key={`${place}-${idx}`}
                                className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-gray-50 dark:bg-white/5 border border-gray-100 dark:border-white/5"
                            >
                                <div className="min-w-0">
                                    <p className="text-xs font-bold text-gray-800 dark:text-gray-200 truncate" title={item.title}>{item.title}</p>
                                    <p className="text-[10px] text-gray-500 dark:text-gray-400">{item.field}</p>
                                </div>
                                {item.view && item.view !== 'settings' ? (
                                    <button
                                        type="button"
                                        onClick={() => openUsagePlace(item.view)}
                                        className="shrink-0 flex items-center gap-1 px-2 py-1 text-[10px] font-bold text-blue-500 hover:bg-blue-500/10 rounded-lg transition-colors cursor-pointer"
                                    >
                                        <FiExternalLink size={11} /> Abrir
                                    </button>
                                ) : (
                                    <span className="shrink-0 text-[10px] text-gray-400">Nesta janela</span>
                                )}
                            </li>
                        ))}
                    </ul>
                </div>
            ))}
        </div>
    );
};

export default LabelUsageList;
