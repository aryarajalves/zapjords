import React, { useState } from 'react';
import { FiZap, FiRefreshCw, FiChevronDown, FiTrash2 } from 'react-icons/fi';

const PRIORITIES = [
    { value: 'Baixa', label: 'Baixa', activeClass: 'bg-slate-500/30 text-slate-100 border-slate-400/50' },
    { value: 'Média', label: 'Média', activeClass: 'bg-orange-500/25 text-orange-200 border-orange-400/50' },
    { value: 'Alta', label: 'Alta', activeClass: 'bg-red-500/25 text-red-200 border-red-400/50' },
];

/**
 * Item "Marcar como Lead Quente" do menu ⋮ da conversa.
 * Abre inline a escolha de prioridade (Baixa/Média/Alta) e, se já for lead, permite trocar ou remover.
 */
export default function HotLeadMenuItem({ lead, isLoading, isSaving, canRemove, onSelectPriority, onRequestRemove }) {
    const [isExpanded, setIsExpanded] = useState(false);

    const label = lead ? `Lead Quente · ${lead.priority}` : 'Marcar como Lead Quente';

    return (
        <div data-testid="hot-lead-menu-item">
            <button
                type="button"
                disabled={isLoading}
                onClick={() => setIsExpanded(prev => !prev)}
                className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-semibold text-orange-300 hover:bg-orange-500/15 transition cursor-pointer disabled:opacity-50"
            >
                {isLoading || isSaving
                    ? <FiRefreshCw className="animate-spin shrink-0" size={14} />
                    : <FiZap className="shrink-0 text-orange-400" size={14} />}
                <span className="flex-1 text-left">{label}</span>
                <FiChevronDown className={`shrink-0 transition-transform ${isExpanded ? 'rotate-180' : ''}`} size={12} />
            </button>

            {isExpanded && (
                <div className="px-3 pb-2 pt-1 space-y-2">
                    <p className="text-[10px] uppercase tracking-wider text-slate-400 font-bold">Prioridade</p>
                    <div className="grid grid-cols-3 gap-1.5">
                        {PRIORITIES.map(p => {
                            const isActive = lead?.priority === p.value;
                            return (
                                <button
                                    key={p.value}
                                    type="button"
                                    disabled={isSaving || isActive}
                                    onClick={() => onSelectPriority(p.value)}
                                    className={`py-1.5 rounded-lg border text-[11px] font-bold transition cursor-pointer disabled:cursor-default ${
                                        isActive ? p.activeClass : 'border-white/10 text-slate-300 hover:bg-white/10'
                                    } ${isSaving ? 'opacity-50' : ''}`}
                                >
                                    {p.label}
                                </button>
                            );
                        })}
                    </div>
                    {lead && canRemove && (
                        <button
                            type="button"
                            disabled={isSaving}
                            onClick={onRequestRemove}
                            className="w-full flex items-center justify-center gap-1.5 py-1.5 rounded-lg text-[11px] font-semibold text-rose-300 hover:bg-rose-500/15 transition cursor-pointer disabled:opacity-50"
                        >
                            <FiTrash2 size={12} />
                            <span>Remover dos Leads Quentes</span>
                        </button>
                    )}
                </div>
            )}
        </div>
    );
}
