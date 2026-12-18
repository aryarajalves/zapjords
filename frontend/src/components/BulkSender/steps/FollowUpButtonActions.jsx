import React from 'react';
import { FiZap, FiSlash, FiMinus, FiCpu } from 'react-icons/fi';
import SearchableFunnelSelect from './SearchableFunnelSelect';

const TYPE_OPTIONS = [
    { value: 'none', label: 'Nenhum', icon: FiMinus, color: 'slate' },
    { value: 'interaction', label: 'Interação', icon: FiZap, color: 'emerald' },
    { value: 'block', label: 'Bloqueio', icon: FiSlash, color: 'rose' }
];

const COLOR = {
    slate: { border: 'border-slate-500/20', text: 'text-slate-400', bg: 'bg-slate-500/10' },
    emerald: { border: 'border-emerald-500/20', text: 'text-emerald-400', bg: 'bg-emerald-500/10' },
    rose: { border: 'border-rose-500/20', text: 'text-rose-400', bg: 'bg-rose-500/10' }
};

export default function FollowUpButtonActions({
    templateButtons = [],
    buttonActions = {},
    funnels = [],
    onButtonActionChange
}) {
    if (!templateButtons || templateButtons.length === 0) return null;

    return (
        <div className="space-y-4 pt-3 border-t border-white/5">
            <div className="flex items-center justify-between">
                <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest flex items-center gap-1.5">
                    <FiZap size={12} className="text-violet-400" />
                    Ações dos Botões do Template
                </label>
                <span className="text-[9px] text-slate-500 font-medium">
                    Clicar cancela os próximos follow-ups
                </span>
            </div>

            <div className="space-y-3">
                {templateButtons.map((btnText, btnIdx) => {
                    const btnConfig = buttonActions[btnText] || { type: 'none', funnel_id: null, activate_agent: false };
                    const activeOpt = TYPE_OPTIONS.find(o => o.value === btnConfig.type) || TYPE_OPTIONS[0];
                    const c = COLOR[activeOpt.color];
                    const showFunnel = btnConfig.type !== 'none';

                    return (
                        <div key={btnText} className={`p-4 rounded-2xl border transition-all ${btnConfig.type !== 'none' ? `bg-slate-950/90 ${c.border}` : 'bg-slate-950/40 border-white/5'}`}>
                            <div className="flex items-center justify-between gap-2 mb-3">
                                <div className="flex items-center gap-2 min-w-0 flex-1">
                                    <span className="w-6 h-6 rounded-lg bg-violet-500/20 text-violet-300 font-black text-xs flex items-center justify-center shrink-0">
                                        #{btnIdx + 1}
                                    </span>
                                    <span className="px-3 py-1 bg-white/5 border border-white/10 rounded-xl text-white font-bold text-xs truncate max-w-[220px]" title={btnText}>
                                        {btnText}
                                    </span>
                                </div>
                                <span className="text-[10px] text-slate-500 font-bold uppercase tracking-wider shrink-0">
                                    Ação do Clique
                                </span>
                            </div>

                            <div className="grid grid-cols-3 gap-2 mb-2">
                                {TYPE_OPTIONS.map((opt) => {
                                    const Icon = opt.icon;
                                    const isSel = btnConfig.type === opt.value;
                                    const clr = COLOR[opt.color];
                                    return (
                                        <button
                                            key={opt.value}
                                            type="button"
                                            onClick={() => onButtonActionChange(btnText, 'type', opt.value)}
                                            className={`py-2 px-1.5 rounded-xl text-[11px] font-bold flex items-center justify-center gap-1.5 border transition-all ${
                                                isSel
                                                    ? `${clr.bg} ${clr.text} ${clr.border} shadow-md`
                                                    : 'bg-slate-900/70 text-slate-400 border-white/5 hover:text-white hover:bg-slate-900'
                                            }`}
                                        >
                                            <Icon size={12} className="shrink-0" />
                                            <span className="whitespace-nowrap">{opt.label}</span>
                                        </button>
                                    );
                                })}
                            </div>

                            {showFunnel && (
                                <div className="pt-3 border-t border-white/5 space-y-3">
                                    <div>
                                        <label className="block text-[10px] font-bold text-slate-400 uppercase mb-1.5 px-0.5 tracking-wider">
                                            Funil a disparar — <span className="text-slate-500 normal-case">opcional</span>
                                        </label>
                                        <SearchableFunnelSelect
                                            value={btnConfig.funnel_id || ''}
                                            onChange={(val) => onButtonActionChange(btnText, 'funnel_id', val)}
                                            funnels={funnels}
                                            emptyLabel={btnConfig.type === 'block' ? 'Nenhum funil (apenas bloquear contato)' : 'Nenhum funil (apenas registrar clique)'}
                                            placeholder="Pesquisar funil por nome ou tag..."
                                            theme={btnConfig.type === 'block' ? 'rose' : 'emerald'}
                                        />
                                    </div>

                                    <label className="flex items-center gap-2 cursor-pointer text-[10px] text-slate-400 font-bold hover:text-slate-200 transition-colors">
                                        <input
                                            type="checkbox"
                                            checked={!!btnConfig.activate_agent}
                                            onChange={(e) => onButtonActionChange(btnText, 'activate_agent', e.target.checked)}
                                            className="rounded border-white/10 bg-slate-950 text-violet-500 focus:ring-0"
                                        />
                                        <FiCpu size={12} className="text-violet-400" />
                                        Ativar Agente de IA ao clicar
                                    </label>

                                    {btnConfig.type === 'block' && (
                                        <p className="text-[10px] text-rose-400/90 font-medium flex items-center gap-1.5 pt-0.5">
                                            <span>⚠️</span>
                                            <span>O contato será adicionado à lista de bloqueados automaticamente.</span>
                                        </p>
                                    )}
                                </div>
                            )}
                        </div>
                    );
                })}
            </div>
        </div>
    );
}
