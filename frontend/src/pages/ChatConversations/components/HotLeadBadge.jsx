import React from 'react';

import { useHotLeadPriority } from '../hooks/hotLeadsStore';

const COLORS = {
    Alta: 'bg-red-500/15 text-red-400 border-red-500/30',
    Média: 'bg-orange-500/15 text-orange-400 border-orange-500/30',
    Baixa: 'bg-slate-500/15 text-slate-300 border-slate-400/30',
};

/** Selo 🔥 de Lead Quente do contato (some se o contato não for lead quente). */
export default function HotLeadBadge({ phone, compact = false }) {
    const priority = useHotLeadPriority(phone);
    if (!priority) return null;

    return (
        <span
            data-testid="hot-lead-badge"
            title={`Lead Quente · prioridade ${priority}`}
            className={`inline-flex items-center gap-1 shrink-0 rounded-md border font-bold leading-none ${
                compact ? 'text-[9px] px-1.5 py-0.5' : 'text-[10px] px-2 py-1'
            } ${COLORS[priority] || COLORS.Média}`}
        >
            <span aria-hidden="true">🔥</span>
            <span>{compact ? priority : `Lead Quente · ${priority}`}</span>
        </span>
    );
}
