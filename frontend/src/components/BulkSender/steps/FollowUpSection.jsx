import React, { useState } from 'react';
import { FiPlus, FiTag, FiX, FiShield, FiLayers } from 'react-icons/fi';
import FollowUpItem from './FollowUpItem';
import FollowUpStepModal from './FollowUpStepModal';
import { DEFAULT_FOLLOWUP_BUSINESS_HOURS } from '../utils/followupBusinessHours';

export default function FollowUpSection({
    isFollowupEnabled = false,
    setIsFollowupEnabled,
    followups = [],
    setFollowups,
    stopTags = [],
    setStopTags,
    businessHours,
    setBusinessHours,
    templates = [],
    funnels = [],
    chatwootLabels = [],
    usedMainTemplates = [],
    stepNumber = '03'
}) {
    const [tagInput, setTagInput] = useState('');
    const [isTagDropdownOpen, setIsTagDropdownOpen] = useState(false);
    const [activeStepIndex, setActiveStepIndex] = useState(null);

    const buildNewStep = (delayHours = 24) => ({
        id: Date.now() + Math.floor(Math.random() * 1000),
        template_name: '',
        language: 'pt_BR',
        schedule_type: 'relative',
        relative_delay_hours: delayHours,
        scheduled_time: null,
        button_actions: {},
        template_params: {},
        business_hours: { ...DEFAULT_FOLLOWUP_BUSINESS_HOURS, days: [...DEFAULT_FOLLOWUP_BUSINESS_HOURS.days] }
    });

    const handleToggle = () => {
        const nextState = !isFollowupEnabled;
        setIsFollowupEnabled(nextState);
        if (nextState && followups.length === 0) {
            setFollowups([buildNewStep(24)]);
        }
        if (!nextState) {
            setActiveStepIndex(null);
        }
    };

    const handleAddStep = () => {
        const prevHours = followups[followups.length - 1]?.relative_delay_hours || 24;
        const nextIndex = followups.length;
        setFollowups(prev => [...prev, buildNewStep(prevHours + 24)]);
        setActiveStepIndex(nextIndex);
    };

    const handleUpdateStep = (index, updated) => {
        setFollowups(prev => {
            const next = [...prev];
            next[index] = updated;
            return next;
        });
    };

    const handleDuplicateStep = (index) => {
        const source = followups[index];
        if (!source) return;
        const copy = {
            ...source,
            id: Date.now() + Math.floor(Math.random() * 1000),
            template_name: '',
            button_actions: {},
            template_params: {},
            business_hours: source.business_hours
                ? { ...source.business_hours, days: [...(source.business_hours.days || [])] }
                : { ...DEFAULT_FOLLOWUP_BUSINESS_HOURS, days: [...DEFAULT_FOLLOWUP_BUSINESS_HOURS.days] }
        };
        setFollowups(prev => {
            const next = [...prev];
            next.splice(index + 1, 0, copy);
            return next;
        });
        setActiveStepIndex(index + 1);
    };

    const getBlockedTemplatesForStep = (stepIndex) => {
        const map = {};
        (usedMainTemplates || []).forEach((name) => {
            if (name) map[name] = 'Em uso no disparo';
        });
        (followups || []).forEach((fu, i) => {
            if (i !== stepIndex && fu?.template_name && !map[fu.template_name]) {
                map[fu.template_name] = `Em uso na Etapa #${i + 1}`;
            }
        });
        return map;
    };

    const handleRemoveStep = (index) => {
        const remainingCount = followups.length - 1;
        setFollowups(prev => prev.filter((_, i) => i !== index));
        if (remainingCount <= 0) {
            setActiveStepIndex(null);
        } else if (activeStepIndex !== null) {
            setActiveStepIndex(Math.min(index, remainingCount - 1));
        }
    };

    const handleAddStopTag = (tagToAdd) => {
        const clean = String(tagToAdd || '').trim();
        if (!clean) return;
        if (!stopTags.includes(clean)) {
            setStopTags(prev => [...prev, clean]);
        }
        setTagInput('');
    };

    const handleRemoveStopTag = (tagToRemove) => {
        setStopTags(prev => prev.filter(t => t !== tagToRemove));
    };

    // Opções de etiquetas disponíveis (chatwootLabels não selecionadas), filtradas pelo texto digitado
    const filteredLabelOptions = (chatwootLabels || [])
        .map(l => (typeof l === 'object' ? (l.title || l.name || l.value || l.label) : l))
        .filter(name => name && typeof name === 'string' && !stopTags.includes(name))
        .filter(name => !tagInput.trim() || name.toLowerCase().includes(tagInput.trim().toLowerCase()));

    return (
        <section className="bg-slate-900/60 backdrop-blur-md rounded-[2.5rem] p-10 shadow-2xl border border-white/5 h-fit relative z-10 group/followup">
            {/* Camada isolada para brilhos de fundo sem cortar menus/dropdowns que transbordam */}
            <div className="absolute inset-0 rounded-[2.5rem] overflow-hidden pointer-events-none -z-0">
                <div className="absolute -top-12 -right-12 w-36 h-36 bg-violet-600/10 blur-3xl rounded-full" />
                <div className="absolute -bottom-12 -left-12 w-36 h-36 bg-indigo-600/10 blur-3xl rounded-full" />
            </div>

            {/* Header com Badge 03 */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-8 relative z-10">
                <h2 className="text-2xl font-black text-white flex items-center gap-4">
                    <span className="p-3 bg-violet-500/10 text-violet-400 rounded-2xl border border-violet-500/20 shadow-xl shadow-violet-500/10 font-mono text-xl">
                        {stepNumber}
                    </span>
                    Sequência de Follow-up
                </h2>

                <label className="flex items-center gap-3 cursor-pointer self-start sm:self-auto bg-slate-950/40 px-4 py-2 rounded-2xl border border-white/5">
                    <span className="text-xs font-bold text-slate-300">
                        {isFollowupEnabled ? 'Ativado' : 'Desativado'}
                    </span>
                    <input
                        type="checkbox"
                        checked={isFollowupEnabled}
                        onChange={handleToggle}
                        className="sr-only"
                    />
                    <div className={`w-12 h-6 rounded-full p-1 transition-all ${isFollowupEnabled ? 'bg-violet-600' : 'bg-slate-800'}`}>
                        <div className={`w-4 h-4 rounded-full bg-white transition-all transform ${isFollowupEnabled ? 'translate-x-6' : 'translate-x-0'}`} />
                    </div>
                </label>
            </div>

            <p className="text-slate-400 text-xs font-medium leading-relaxed mb-6 relative z-10">
                Configure envios automáticos para contatos que <strong className="text-white">receberam a mensagem</strong> anterior.
                Se o contato responder qualquer mensagem, clicar em um botão ou receber uma etiqueta de parada, o follow-up é cancelado automaticamente.
            </p>

            {isFollowupEnabled && (
                <div className="space-y-8 relative z-10 animate-in fade-in duration-300">
                    {/* Alerta de Regras de Envio e Cancelamento */}
                    <div className="p-4 rounded-2xl bg-violet-500/5 border border-violet-500/20 space-y-2">
                        <div className="flex items-center gap-2 text-violet-400 text-xs font-bold">
                            <FiShield size={14} />
                            <span>Regras Automáticas de Qualificação e Parada</span>
                        </div>
                        <ul className="text-[11px] text-slate-400 space-y-1 ml-5 list-disc">
                            <li><strong className="text-slate-200">Apenas recebidos:</strong> O follow-up só é enviado se a mensagem anterior foi entregue ou lida. Falhas são ignoradas.</li>
                            <li><strong className="text-slate-200">Resposta do Contato:</strong> Se o contato mandar qualquer mensagem (texto, áudio, mídia) depois de receber o disparo, os follow-ups são cancelados para ele.</li>
                            <li><strong className="text-slate-200">Clique em Botão:</strong> Se o contato clicar em qualquer botão do template, os follow-ups desse disparo são cancelados para ele.</li>
                            <li><strong className="text-slate-200">Etiqueta de Parada:</strong> Se o contato tiver ou receber uma das etiquetas abaixo, o follow-up é interrompido.</li>
                        </ul>
                    </div>

                    {/* Gestão de Etiquetas de Parada */}
                    <div className="space-y-3">
                        <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest flex items-center gap-1.5">
                            <FiTag size={12} className="text-violet-400" />
                            Etiquetas de Parada (Interrompem o envio)
                        </label>

                        {/* Input de tag com Dropdown */}
                        <div className="relative">
                            <div className="flex gap-2">
                                <input
                                    type="text"
                                    placeholder="Clique para ver etiquetas ou digite para filtrar..."
                                    value={tagInput}
                                    onChange={(e) => {
                                        setTagInput(e.target.value);
                                        setIsTagDropdownOpen(true);
                                    }}
                                    onFocus={() => setIsTagDropdownOpen(true)}
                                    onClick={() => setIsTagDropdownOpen(true)}
                                    onKeyDown={(e) => {
                                        if (e.key === 'Enter') {
                                            e.preventDefault();
                                            handleAddStopTag(tagInput);
                                            setIsTagDropdownOpen(false);
                                        }
                                    }}
                                    className="flex-1 bg-slate-950 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 outline-none focus:border-violet-500 transition-all"
                                />
                                <button
                                    type="button"
                                    onClick={() => {
                                        handleAddStopTag(tagInput);
                                        setIsTagDropdownOpen(false);
                                    }}
                                    className="px-4 py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white font-bold text-xs flex items-center gap-1.5 transition-all shadow-lg shadow-violet-900/30 shrink-0"
                                >
                                    <FiPlus size={14} />
                                    Adicionar
                                </button>
                            </div>

                            {/* Dropdown com a lista de etiquetas disponíveis */}
                            {isTagDropdownOpen && (
                                <>
                                    <div
                                        className="fixed inset-0 z-40"
                                        onClick={() => setIsTagDropdownOpen(false)}
                                    />
                                    <div className="absolute left-0 right-0 top-full mt-2 bg-slate-900 border border-white/10 rounded-2xl shadow-2xl z-50 max-h-56 overflow-y-auto overflow-x-hidden p-2 space-y-1">
                                        {/* Opção para adicionar tag personalizada se digitou algo que não existe */}
                                        {tagInput.trim() && !filteredLabelOptions.some(opt => opt.toLowerCase() === tagInput.trim().toLowerCase()) && (
                                            <button
                                                type="button"
                                                onMouseDown={(e) => {
                                                    e.preventDefault();
                                                    handleAddStopTag(tagInput);
                                                    setIsTagDropdownOpen(false);
                                                }}
                                                className="w-full text-left px-3 py-2 rounded-xl text-xs font-bold text-violet-400 hover:bg-violet-500/10 flex items-center gap-2 border border-violet-500/20 mb-1 transition-all"
                                            >
                                                <FiPlus size={13} />
                                                Adicionar &quot;{tagInput.trim()}&quot;
                                            </button>
                                        )}

                                        {filteredLabelOptions.map((labelName) => (
                                            <button
                                                key={labelName}
                                                type="button"
                                                onMouseDown={(e) => {
                                                    e.preventDefault();
                                                    handleAddStopTag(labelName);
                                                    setIsTagDropdownOpen(false);
                                                }}
                                                className="w-full text-left px-3 py-2 rounded-xl text-xs font-medium text-slate-200 hover:text-white hover:bg-white/5 flex items-center justify-between group transition-colors"
                                            >
                                                <span className="flex items-center gap-2 min-w-0 flex-1">
                                                    <FiTag size={12} className="text-violet-400 shrink-0" />
                                                    <span className="truncate">{labelName}</span>
                                                </span>
                                                <span className="text-[10px] text-slate-500 group-hover:text-violet-400 font-bold uppercase shrink-0 ml-2">
                                                    + Adicionar
                                                </span>
                                            </button>
                                        ))}

                                        {filteredLabelOptions.length === 0 && !tagInput.trim() && (
                                            <div className="px-4 py-3 text-center text-xs text-slate-500 italic">
                                                Nenhuma etiqueta cadastrada no momento
                                            </div>
                                        )}
                                    </div>
                                </>
                            )}
                        </div>

                        {/* Lista de etiquetas de parada ativas */}
                        {stopTags.length > 0 ? (
                            <div className="flex flex-wrap gap-2 pt-2">
                                {stopTags.map(tag => (
                                    <span
                                        key={tag}
                                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-rose-500/10 text-rose-300 border border-rose-500/20"
                                    >
                                        <FiTag size={11} className="text-rose-400" />
                                        {tag}
                                        <button
                                            type="button"
                                            onClick={() => handleRemoveStopTag(tag)}
                                            className="hover:text-white p-0.5 rounded-full hover:bg-rose-500/30 transition-all"
                                            title={`Remover etiqueta ${tag}`}
                                        >
                                            <FiX size={12} />
                                        </button>
                                    </span>
                                ))}
                            </div>
                        ) : (
                            <p className="text-[11px] text-slate-500 italic">
                                Nenhuma etiqueta de parada cadastrada. Adicione etiquetas para cancelar o follow-up quando o lead fechar negócio ou mudar de status.
                            </p>
                        )}
                    </div>

                    {/* Lista Compacta de Etapas de Follow-up */}
                    <div className="space-y-3 pt-4 border-t border-white/5">
                        <div className="flex items-center justify-between">
                            <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest flex items-center gap-1.5">
                                <FiLayers size={12} className="text-violet-400" />
                                Etapas da Sequência ({followups.length})
                            </label>
                            <span className="text-[10px] text-slate-500 font-medium">
                                Clique em uma etapa para editar e ver a prévia
                            </span>
                        </div>

                        <div className="space-y-2.5">
                            {followups.map((fu, idx) => (
                                <FollowUpItem
                                    key={fu.id || idx}
                                    followup={fu}
                                    index={idx}
                                    templates={templates}
                                    onOpen={() => setActiveStepIndex(idx)}
                                />
                            ))}
                        </div>

                        {followups.length === 0 && (
                            <div className="text-center py-6 border border-dashed border-white/10 rounded-2xl p-5">
                                <p className="text-xs text-slate-400">
                                    Nenhuma etapa de follow-up criada ainda.
                                </p>
                            </div>
                        )}

                        <button
                            type="button"
                            data-testid="add-followup-step-btn"
                            onClick={handleAddStep}
                            className="w-full py-3 px-4 rounded-2xl bg-violet-600/15 hover:bg-violet-600/25 text-violet-300 border border-dashed border-violet-500/40 text-xs font-black flex items-center justify-center gap-2 transition-all cursor-pointer"
                        >
                            <FiPlus size={14} />
                            Adicionar follow-up
                        </button>
                    </div>
                </div>
            )}

            <FollowUpStepModal
                isOpen={activeStepIndex !== null && Boolean(followups[activeStepIndex])}
                followup={activeStepIndex !== null ? followups[activeStepIndex] : null}
                index={activeStepIndex ?? 0}
                totalSteps={followups.length}
                templates={templates}
                funnels={funnels}
                blockedTemplates={activeStepIndex !== null ? getBlockedTemplatesForStep(activeStepIndex) : {}}
                onClose={() => setActiveStepIndex(null)}
                onUpdate={(updated) => activeStepIndex !== null && handleUpdateStep(activeStepIndex, updated)}
                onPrev={() => setActiveStepIndex(prev => (prev !== null && prev > 0 ? prev - 1 : prev))}
                onNext={() => setActiveStepIndex(prev => (prev !== null && prev < followups.length - 1 ? prev + 1 : prev))}
                onDuplicate={() => activeStepIndex !== null && handleDuplicateStep(activeStepIndex)}
                onRemove={() => activeStepIndex !== null && handleRemoveStep(activeStepIndex)}
            />
        </section>
    );
}
