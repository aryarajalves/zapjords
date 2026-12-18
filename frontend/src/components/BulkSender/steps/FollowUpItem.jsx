import React from 'react';
import { FiClock, FiCalendar, FiBriefcase, FiChevronRight } from 'react-icons/fi';
import TemplateFeatureBadges from './TemplateFeatureBadges';

const formatFixedDate = (value) => {
    if (!value) return 'Data fixa não definida';
    const dt = new Date(value);
    if (Number.isNaN(dt.getTime())) return String(value);
    return dt.toLocaleString('pt-BR', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
};

export default function FollowUpItem({
    followup,
    index,
    templates = [],
    onOpen
}) {
    const selectedTpl = templates.find(t => t.name === followup.template_name);
    const isRelative = (followup.schedule_type || 'relative') === 'relative';
    const timingText = isRelative
        ? `${followup.relative_delay_hours || 24}h após o anterior`
        : formatFixedDate(followup.scheduled_time);
    const bh = followup.business_hours;

    return (
        <button
            type="button"
            data-testid={`followup-step-card-${index}`}
            onClick={onOpen}
            className="w-full text-left bg-slate-950/60 hover:bg-slate-950/90 rounded-2xl px-4 py-3 border border-white/10 hover:border-violet-500/40 flex flex-wrap sm:flex-nowrap items-center justify-between gap-3 transition-all group cursor-pointer"
        >
            <div className="flex items-center gap-3 min-w-0 flex-1">
                <span className="w-8 h-8 rounded-xl bg-violet-500/20 text-violet-300 border border-violet-500/30 font-black text-xs flex items-center justify-center shrink-0">
                    #{index + 1}
                </span>

                <div className="min-w-0 flex-1 flex flex-wrap items-center gap-x-3 gap-y-1">
                    <span className={`text-sm font-bold truncate ${followup.template_name ? 'text-white' : 'text-amber-300/90 italic'}`}>
                        {followup.template_name || 'Selecionar template...'}
                    </span>

                    <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-400 shrink-0">
                        {isRelative ? <FiClock size={12} className="text-violet-400" /> : <FiCalendar size={12} className="text-violet-400" />}
                        {timingText}
                    </span>

                    {bh?.enabled && (
                        <span
                            title={`Horário comercial: ${bh.start} às ${bh.end}`}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg bg-violet-500/10 border border-violet-500/20 text-[10px] font-bold text-violet-300 shrink-0"
                        >
                            <FiBriefcase size={10} />
                            {bh.start}–{bh.end}
                        </span>
                    )}
                </div>
            </div>

            <div className="flex items-center gap-2 shrink-0 ml-auto">
                {selectedTpl && <TemplateFeatureBadges template={selectedTpl} />}
                <FiChevronRight size={16} className="text-slate-500 group-hover:text-violet-300 transition-colors" />
            </div>
        </button>
    );
}
