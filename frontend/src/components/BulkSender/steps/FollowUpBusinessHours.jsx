import React from 'react';
import { FiBriefcase } from 'react-icons/fi';
import {
    WEEK_DAYS,
    DEFAULT_FOLLOWUP_BUSINESS_HOURS,
    validateBusinessHours,
    toggleBusinessDay
} from '../utils/followupBusinessHours';

// Horário comercial da sequência: a etapa que cair fora da faixa espera a próxima abertura.
export default function FollowUpBusinessHours({ value, onChange }) {
    const bh = { ...DEFAULT_FOLLOWUP_BUSINESS_HOURS, ...(value || {}) };
    const error = validateBusinessHours(bh);
    const update = (patch) => onChange && onChange({ ...bh, ...patch });

    return (
        <div className="space-y-3 pt-4 border-t border-white/5" data-testid="followup-business-hours">
            <div className="flex items-center justify-between gap-3">
                <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest flex items-center gap-1.5">
                    <FiBriefcase size={12} className="text-violet-400" />
                    Horário Comercial
                </label>
                <button
                    type="button"
                    role="switch"
                    aria-checked={bh.enabled}
                    aria-label="Ativar horário comercial do follow-up"
                    onClick={() => update({ enabled: !bh.enabled })}
                    className={`relative w-11 h-6 rounded-full transition-all ${bh.enabled ? 'bg-violet-600' : 'bg-slate-800 border border-white/10'}`}
                >
                    <span className={`absolute top-0.5 w-5 h-5 rounded-full bg-white transition-all ${bh.enabled ? 'left-[22px]' : 'left-0.5'}`} />
                </button>
            </div>

            <p className="text-[11px] text-slate-500 leading-relaxed">
                Dispara apenas dentro desta janela (horário de Brasília). Se cair fora, aguarda até a próxima abertura.
            </p>

            {bh.enabled && (
                <div className="space-y-3 bg-slate-950/60 border border-white/10 rounded-2xl p-4">
                    <div className="grid grid-cols-2 gap-3">
                        <label className="space-y-1">
                            <span className="block text-[10px] font-bold text-slate-400 uppercase tracking-wider">Início</span>
                            <input
                                type="time"
                                value={bh.start}
                                onChange={(e) => update({ start: e.target.value })}
                                className="w-full bg-slate-900 border border-white/10 rounded-xl px-3 py-2 text-white text-xs font-bold outline-none focus:border-violet-500"
                            />
                        </label>
                        <label className="space-y-1">
                            <span className="block text-[10px] font-bold text-slate-400 uppercase tracking-wider">Fim</span>
                            <input
                                type="time"
                                value={bh.end}
                                onChange={(e) => update({ end: e.target.value })}
                                className="w-full bg-slate-900 border border-white/10 rounded-xl px-3 py-2 text-white text-xs font-bold outline-none focus:border-violet-500"
                            />
                        </label>
                    </div>

                    <div className="flex flex-wrap gap-1.5">
                        {WEEK_DAYS.map((day) => {
                            const active = bh.days.includes(day.id);
                            return (
                                <button
                                    key={day.id}
                                    type="button"
                                    aria-pressed={active}
                                    onClick={() => update({ days: toggleBusinessDay(bh.days, day.id) })}
                                    className={`px-2.5 py-1.5 rounded-lg text-[11px] font-bold border transition-all ${active ? 'bg-violet-500/20 text-violet-300 border-violet-500/40' : 'bg-slate-900 text-slate-500 border-white/5 hover:text-white'}`}
                                >
                                    {day.label}
                                </button>
                            );
                        })}
                    </div>

                    {error && <p className="text-[11px] text-rose-400 font-medium">{error}</p>}
                </div>
            )}
        </div>
    );
}
