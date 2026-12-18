import React, { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { toast } from 'react-hot-toast';
import {
    FiX,
    FiChevronLeft,
    FiChevronRight,
    FiCopy,
    FiTrash2,
    FiClock,
    FiCalendar,
    FiMessageSquare,
    FiCheck
} from 'react-icons/fi';
import { extractTemplateButtons } from '../hooks/bulkSender/templateUtils';
import { DEFAULT_FOLLOWUP_BUSINESS_HOURS, validateBusinessHours } from '../utils/followupBusinessHours';
import { getFollowupTemplateRequirements, validateFollowupStepConfig } from '../utils/followupTemplateValidation';
import FollowUpTemplateSelect from './FollowUpTemplateSelect';
import FollowUpBusinessHours from './FollowUpBusinessHours';
import FollowUpMediaAndVars from './FollowUpMediaAndVars';
import FollowUpButtonActions from './FollowUpButtonActions';
import TemplatePreview from '../common/TemplatePreview';

export default function FollowUpStepModal({
    isOpen,
    followup,
    index,
    totalSteps,
    templates = [],
    funnels = [],
    blockedTemplates = {},
    onClose,
    onUpdate,
    onPrev,
    onNext,
    onDuplicate,
    onRemove
}) {
    const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);

    useEffect(() => {
        if (!isOpen) return;
        const handleKeyDown = (e) => {
            if (e.key === 'Escape') {
                if (confirmDeleteOpen) {
                    setConfirmDeleteOpen(false);
                } else {
                    onClose();
                }
            }
        };
        window.addEventListener('keydown', handleKeyDown);
        return () => window.removeEventListener('keydown', handleKeyDown);
    }, [isOpen, confirmDeleteOpen, onClose]);

    useEffect(() => {
        setConfirmDeleteOpen(false);
    }, [index, isOpen]);

    if (!isOpen || !followup) return null;

    const selectedTpl = templates.find(t => t.name === followup.template_name);
    const templateButtons = selectedTpl ? extractTemplateButtons(selectedTpl) : [];
    const { mediaFormat, textVariables } = getFollowupTemplateRequirements(selectedTpl);
    const stepBusinessHours = followup.business_hours || DEFAULT_FOLLOWUP_BUSINESS_HOURS;

    const handleParamChange = (key, value) => {
        onUpdate({
            ...followup,
            template_params: {
                ...(followup.template_params || {}),
                [key]: value
            }
        });
    };

    const handleDoneClick = () => {
        if (!followup.template_name) {
            return toast.error(`Selecione um template para a etapa #${index + 1} antes de concluir.`);
        }
        const tplErr = validateFollowupStepConfig(followup, selectedTpl);
        if (tplErr) {
            return toast.error(tplErr);
        }
        if (followup.schedule_type === 'fixed' && !followup.scheduled_time) {
            return toast.error(`Defina a data e horário fixo da etapa #${index + 1} antes de concluir.`);
        }
        const bhErr = validateBusinessHours(stepBusinessHours);
        if (bhErr) {
            return toast.error(bhErr);
        }
        onClose();
    };

    const handleScheduleTypeChange = (type) => {
        onUpdate({
            ...followup,
            schedule_type: type,
            relative_delay_hours: type === 'relative' ? (followup.relative_delay_hours || 24) : null,
            scheduled_time: type === 'fixed' ? (followup.scheduled_time || '') : null
        });
    };

    const handleRelativeHoursChange = (hours) => {
        onUpdate({
            ...followup,
            relative_delay_hours: Math.max(1, parseInt(hours, 10) || 1)
        });
    };

    const handleButtonActionChange = (btnText, field, value) => {
        const currentActions = followup.button_actions || {};
        const currentBtn = currentActions[btnText] || { type: 'none', funnel_id: null, activate_agent: false };
        const updatedBtn = { ...currentBtn, [field]: value };
        if (field === 'type' && value === 'none') {
            updatedBtn.funnel_id = null;
            updatedBtn.activate_agent = false;
        }
        onUpdate({
            ...followup,
            button_actions: {
                ...currentActions,
                [btnText]: updatedBtn
            }
        });
    };

    return createPortal(
        <div
            data-testid="followup-step-modal"
            role="dialog"
            aria-modal="true"
            className="fixed inset-0 z-[9998] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4 sm:p-6 overflow-y-auto"
        >
            <div className="w-[95vw] max-w-5xl bg-slate-900 border border-white/10 rounded-3xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh] my-auto">
                {/* Header do Modal */}
                <div className="flex flex-wrap items-center justify-between gap-3 px-6 py-4 border-b border-white/10 bg-slate-950/70">
                    <div className="flex items-center gap-3">
                        <span className="w-9 h-9 rounded-xl bg-violet-500/20 text-violet-300 border border-violet-500/30 font-black text-sm flex items-center justify-center">
                            #{index + 1}
                        </span>
                        <div>
                            <h3 className="text-base font-black text-white">
                                Follow-up Etapa {index + 1} de {totalSteps}
                            </h3>
                            <p className="text-[11px] text-slate-400">
                                Configure o template, o momento do envio e o horário comercial desta etapa
                            </p>
                        </div>
                    </div>

                    <div className="flex items-center gap-2">
                        {/* Setas de Navegação */}
                        <div className="flex items-center bg-slate-900 border border-white/10 rounded-xl p-0.5">
                            <button
                                type="button"
                                onClick={onPrev}
                                disabled={index <= 0}
                                aria-label="Etapa anterior"
                                title="Etapa anterior"
                                className="p-2 rounded-lg text-slate-300 hover:text-white hover:bg-white/5 disabled:opacity-30 disabled:pointer-events-none transition-colors"
                            >
                                <FiChevronLeft size={16} />
                            </button>
                            <span className="px-2 text-[11px] font-bold text-slate-400 tabular-nums">
                                {index + 1}/{totalSteps}
                            </span>
                            <button
                                type="button"
                                onClick={onNext}
                                disabled={index >= totalSteps - 1}
                                aria-label="Próxima etapa"
                                title="Próxima etapa"
                                className="p-2 rounded-lg text-slate-300 hover:text-white hover:bg-white/5 disabled:opacity-30 disabled:pointer-events-none transition-colors"
                            >
                                <FiChevronRight size={16} />
                            </button>
                        </div>

                        <button
                            type="button"
                            onClick={onDuplicate}
                            title="Duplicar esta etapa"
                            className="px-3 py-2 rounded-xl bg-white/5 hover:bg-violet-500/15 text-slate-200 hover:text-violet-300 border border-white/10 text-xs font-bold flex items-center gap-1.5 transition-all"
                        >
                            <FiCopy size={13} />
                            <span className="hidden sm:inline">Duplicar</span>
                        </button>

                        <button
                            type="button"
                            onClick={() => setConfirmDeleteOpen(true)}
                            title="Remover esta etapa"
                            className="px-3 py-2 rounded-xl bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/20 text-xs font-bold flex items-center gap-1.5 transition-all"
                        >
                            <FiTrash2 size={13} />
                            <span className="hidden sm:inline">Remover</span>
                        </button>

                        <button
                            type="button"
                            onClick={onClose}
                            aria-label="Fechar modal"
                            className="p-2 rounded-xl bg-white/5 hover:bg-white/10 text-slate-300 hover:text-white border border-white/10 transition-colors"
                        >
                            <FiX size={16} />
                        </button>
                    </div>
                </div>

                {/* Corpo em 2 Colunas */}
                <div className="p-6 overflow-y-auto grid grid-cols-1 lg:grid-cols-12 gap-6">
                    {/* Coluna Esquerda: Configurações */}
                    <div className="lg:col-span-7 space-y-6">
                        {/* Template */}
                        <div className="space-y-2">
                            <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest flex items-center gap-1.5">
                                <FiMessageSquare size={12} className="text-violet-400" />
                                Template do WhatsApp
                            </label>
                            <FollowUpTemplateSelect
                                selectedTemplateName={followup.template_name || ''}
                                templates={templates}
                                blockedTemplates={blockedTemplates}
                                onSelectTemplate={(tplName, tplLang) => {
                                    const tpl = templates.find(t => t.name === tplName);
                                    onUpdate({
                                        ...followup,
                                        template_name: tplName,
                                        language: tpl?.language || tplLang || 'pt_BR',
                                        button_actions: {},
                                        template_params: {}
                                    });
                                }}
                            />
                        </div>

                        <FollowUpMediaAndVars
                            mediaFormat={mediaFormat}
                            textVariables={textVariables}
                            templateParams={followup.template_params || {}}
                            onParamChange={handleParamChange}
                        />

                        {/* Momento do Disparo */}
                        <div className="space-y-3 pt-3 border-t border-white/5">
                            <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest flex items-center gap-1.5">
                                <FiClock size={12} className="text-violet-400" />
                                Momento do Disparo
                            </label>

                            <div className="grid grid-cols-2 gap-2">
                                <button
                                    type="button"
                                    onClick={() => handleScheduleTypeChange('relative')}
                                    className={`py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center gap-2 border transition-all ${followup.schedule_type === 'relative' ? 'bg-violet-600 text-white border-violet-500 shadow-lg shadow-violet-900/30' : 'bg-slate-950/60 text-slate-400 border-white/5 hover:text-white'}`}
                                >
                                    <FiClock size={12} />
                                    Tempo Relativo
                                </button>
                                <button
                                    type="button"
                                    onClick={() => handleScheduleTypeChange('fixed')}
                                    className={`py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center gap-2 border transition-all ${followup.schedule_type === 'fixed' ? 'bg-violet-600 text-white border-violet-500 shadow-lg shadow-violet-900/30' : 'bg-slate-950/60 text-slate-400 border-white/5 hover:text-white'}`}
                                >
                                    <FiCalendar size={12} />
                                    Data e Hora Fixa
                                </button>
                            </div>

                            {followup.schedule_type === 'relative' ? (
                                <div className="space-y-2">
                                    <div className="flex items-center gap-3">
                                        <input
                                            type="number"
                                            min="1"
                                            max="720"
                                            value={followup.relative_delay_hours || 24}
                                            onChange={(e) => handleRelativeHoursChange(e.target.value)}
                                            className="w-24 bg-slate-950 border border-white/10 rounded-xl px-3 py-2 text-white font-black text-sm outline-none focus:border-violet-500 text-center"
                                        />
                                        <span className="text-xs text-slate-300 font-bold">horas após o anterior</span>
                                    </div>
                                    <div className="flex flex-wrap gap-2 pt-1">
                                        {[12, 24, 48, 72].map(h => (
                                            <button
                                                key={h}
                                                type="button"
                                                onClick={() => handleRelativeHoursChange(h)}
                                                className={`px-2.5 py-1 rounded-lg text-[10px] font-bold border transition-all ${followup.relative_delay_hours === h ? 'bg-violet-500/20 text-violet-300 border-violet-500/40' : 'bg-slate-950/60 text-slate-400 border-white/5 hover:text-white'}`}
                                            >
                                                {h >= 24 ? `${h / 24} dia${h / 24 > 1 ? 's' : ''} (${h}h)` : `${h} horas`}
                                            </button>
                                        ))}
                                    </div>
                                </div>
                            ) : (
                                <input
                                    type="datetime-local"
                                    value={followup.scheduled_time || ''}
                                    onChange={(e) => onUpdate({ ...followup, scheduled_time: e.target.value })}
                                    className="w-full bg-slate-950 border border-white/10 rounded-xl px-4 py-2.5 text-white text-xs font-bold outline-none focus:border-violet-500"
                                />
                            )}
                        </div>

                        {/* Horário Comercial por Etapa */}
                        <FollowUpBusinessHours
                            value={stepBusinessHours}
                            onChange={(nextBh) => onUpdate({ ...followup, business_hours: nextBh })}
                        />

                        {/* Ações dos Botões do Template */}
                        <FollowUpButtonActions
                            templateButtons={templateButtons}
                            buttonActions={followup.button_actions || {}}
                            funnels={funnels}
                            onButtonActionChange={handleButtonActionChange}
                        />
                    </div>

                    {/* Coluna Direita: Prévia Grande do WhatsApp */}
                    <div className="lg:col-span-5 flex flex-col">
                        <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-3">
                            Prévia no WhatsApp
                        </label>
                        {Array.isArray(selectedTpl?.components) ? (
                            <div className="sticky top-0" data-testid={`followup-preview-${index}`}>
                                <TemplatePreview template={selectedTpl} params={followup.template_params || {}} />
                            </div>
                        ) : (
                            <div className="flex-1 min-h-[280px] rounded-3xl border border-dashed border-white/10 bg-slate-950/40 flex flex-col items-center justify-center p-6 text-center">
                                <FiMessageSquare size={28} className="text-slate-600 mb-3" />
                                <p className="text-xs font-bold text-slate-400">
                                    Nenhum template selecionado
                                </p>
                                <p className="text-[11px] text-slate-500 mt-1">
                                    Escolha um template na coluna ao lado para ver a prévia completa com mídia, texto e botões.
                                </p>
                            </div>
                        )}
                    </div>
                </div>

                {/* Rodapé do Modal */}
                <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-white/10 bg-slate-950/60">
                    <button
                        type="button"
                        data-testid="followup-modal-done-btn"
                        onClick={handleDoneClick}
                        className="px-5 py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-xs font-black uppercase tracking-wider flex items-center gap-2 transition-all shadow-lg shadow-violet-900/30"
                    >
                        <FiCheck size={14} />
                        Concluir
                    </button>
                </div>
            </div>

            {/* Popup de Confirmação de Remoção da Etapa */}
            {confirmDeleteOpen && (
                <div
                    data-testid="followup-delete-confirm-modal"
                    role="dialog"
                    aria-modal="true"
                    className="fixed inset-0 z-[10000] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4"
                >
                    <div className="w-full max-w-md bg-slate-900 border border-white/10 rounded-3xl shadow-2xl p-6 space-y-5">
                        <div className="space-y-2">
                            <h4 className="text-base font-black text-white">
                                Remover Etapa #{index + 1}?
                            </h4>
                            <p className="text-xs text-slate-400 leading-relaxed">
                                Esta etapa de follow-up{followup.template_name ? ` (${followup.template_name})` : ''} será removida da sequência.
                            </p>
                        </div>
                        <div className="flex items-center justify-end gap-3">
                            <button
                                type="button"
                                onClick={() => setConfirmDeleteOpen(false)}
                                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-slate-300 text-xs font-bold border border-white/10"
                            >
                                Cancelar
                            </button>
                            <button
                                type="button"
                                onClick={() => {
                                    setConfirmDeleteOpen(false);
                                    onRemove();
                                }}
                                className="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-black"
                            >
                                Remover Etapa
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>,
        document.body
    );
}
