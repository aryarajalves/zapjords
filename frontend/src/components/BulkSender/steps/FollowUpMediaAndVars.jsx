import React, { useState } from 'react';
import { FiSliders, FiMaximize2, FiMinimize2 } from 'react-icons/fi';
import { VAR_OPTIONS } from '../../RecipientSelector/utils';
import MediaHeaderUploader from '../common/MediaHeaderUploader';

export default function FollowUpMediaAndVars({
    mediaFormat,
    textVariables = [],
    templateParams = {},
    onParamChange
}) {
    const [activeDropdown, setActiveDropdown] = useState(null);
    const [expandedVars, setExpandedVars] = useState({});

    if (!mediaFormat && textVariables.length === 0) return null;

    return (
        <div className="space-y-4 pt-3 border-t border-white/5" data-testid="followup-media-vars-section">
            {mediaFormat && (
                <MediaHeaderUploader
                    format={mediaFormat}
                    templateParams={templateParams}
                    handleParamChange={onParamChange}
                />
            )}

            {textVariables.length > 0 && (
                <div className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                        <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest flex items-center gap-1.5">
                            <FiSliders size={12} className="text-violet-400" />
                            Variáveis do Template *
                        </label>
                        <span className="text-[10px] text-slate-500 font-medium">
                            Use texto fixo ou campos mágicos (✨)
                        </span>
                    </div>

                    <div className="space-y-3">
                        {textVariables.map((v) => {
                            const currentVal = templateParams[v.key] || '';
                            const isExpanded = Boolean(expandedVars[v.key]);
                            const isDropdownOpen = activeDropdown === v.key;

                            return (
                                <div key={v.key} className="space-y-1.5 relative">
                                    <div className="flex items-center justify-between gap-2">
                                        <span className="text-[11px] font-bold text-slate-300">{v.label}</span>
                                        <span className="text-[9px] font-bold">
                                            {currentVal && !currentVal.includes('{{') ? (
                                                <span className="text-amber-400/80">✏️ Valor fixo</span>
                                            ) : currentVal ? (
                                                <span className="text-violet-400">⚡ Dinâmico</span>
                                            ) : null}
                                        </span>
                                    </div>

                                    <div className="relative">
                                        {isExpanded ? (
                                            <textarea
                                                rows={5}
                                                data-testid={`followup-var-input-${v.key}`}
                                                placeholder={`Valor obrigatório para ${v.label}... (Texto fixo ou {{nome}} dinâmico)`}
                                                value={currentVal}
                                                onChange={(e) => onParamChange(v.key, e.target.value)}
                                                className="w-full bg-slate-950 border border-white/10 rounded-xl pl-3.5 pr-20 py-2.5 text-xs text-white placeholder-slate-500 outline-none focus:border-violet-500 transition-all resize-y"
                                            />
                                        ) : (
                                            <input
                                                type="text"
                                                data-testid={`followup-var-input-${v.key}`}
                                                placeholder={`Valor obrigatório para ${v.label}... (Texto fixo ou {{nome}} dinâmico)`}
                                                value={currentVal}
                                                onChange={(e) => onParamChange(v.key, e.target.value)}
                                                className="w-full bg-slate-950 border border-white/10 rounded-xl pl-3.5 pr-20 py-2.5 text-xs text-white placeholder-slate-500 outline-none focus:border-violet-500 transition-all"
                                            />
                                        )}

                                        <div className={`absolute right-2 flex items-center gap-1 ${isExpanded ? 'top-2' : 'top-1/2 -translate-y-1/2'}`}>
                                            <button
                                                type="button"
                                                onClick={() => setExpandedVars((prev) => ({ ...prev, [v.key]: !prev[v.key] }))}
                                                className="p-1.5 rounded-lg bg-slate-800 text-slate-400 hover:text-blue-400 border border-white/5 transition-all cursor-pointer"
                                                title={isExpanded ? 'Minimizar' : 'Expandir para texto longo'}
                                            >
                                                {isExpanded ? <FiMinimize2 size={12} /> : <FiMaximize2 size={12} />}
                                            </button>
                                            <button
                                                type="button"
                                                data-testid={`followup-var-magic-btn-${v.key}`}
                                                onClick={() => setActiveDropdown(isDropdownOpen ? null : v.key)}
                                                className={`p-1.5 rounded-lg transition-all cursor-pointer ${
                                                    isDropdownOpen
                                                        ? 'bg-violet-600 text-white shadow-lg'
                                                        : 'bg-slate-800 text-slate-400 hover:text-white border border-white/5'
                                                }`}
                                                title="Campos Mágicos"
                                            >
                                                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
                                                    <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
                                                </svg>
                                            </button>
                                        </div>
                                    </div>

                                    {isDropdownOpen && (
                                        <>
                                            <div className="fixed inset-0 z-40" onClick={() => setActiveDropdown(null)} />
                                            <div
                                                data-testid={`followup-var-magic-menu-${v.key}`}
                                                className="absolute left-0 right-0 top-full mt-2 z-[60] bg-slate-900 border border-white/10 rounded-2xl shadow-2xl overflow-hidden"
                                            >
                                                <div className="p-2.5 bg-slate-800/50 border-b border-white/5 text-[9px] font-black text-slate-400 uppercase tracking-widest text-center">
                                                    Campos Disponíveis do Lead
                                                </div>
                                                <div className="divide-y divide-white/5 max-h-56 overflow-y-auto overflow-x-hidden">
                                                    {VAR_OPTIONS.map((opt) => (
                                                        <button
                                                            key={opt.value}
                                                            type="button"
                                                            onClick={() => {
                                                                onParamChange(v.key, opt.value);
                                                                setActiveDropdown(null);
                                                            }}
                                                            className="w-full flex items-center gap-3 p-2.5 text-left hover:bg-violet-500/15 transition-colors cursor-pointer"
                                                        >
                                                            <span className="text-sm shrink-0">{opt.icon}</span>
                                                            <div className="min-w-0 flex-1">
                                                                <div className="text-[10px] font-black text-slate-200 uppercase tracking-wide truncate">
                                                                    {opt.label}
                                                                </div>
                                                                <div className="text-[9px] font-bold text-slate-500 font-mono truncate">
                                                                    {opt.value}
                                                                </div>
                                                            </div>
                                                        </button>
                                                    ))}
                                                </div>
                                            </div>
                                        </>
                                    )}
                                </div>
                            );
                        })}
                    </div>
                </div>
            )}
        </div>
    );
}
