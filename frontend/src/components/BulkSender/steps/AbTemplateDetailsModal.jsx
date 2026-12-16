import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { FiX, FiInfo } from 'react-icons/fi';

const MEDIA_LABELS = {
    IMAGE: '🖼️ Imagem',
    VIDEO: '🎬 Vídeo',
    DOCUMENT: '📄 Documento',
    TEXT: '🔤 Texto',
};

const BUTTON_LABELS = {
    URL: 'Link',
    QUICK_REPLY: 'Resposta rápida',
    PHONE_NUMBER: 'Telefone',
    COPY_CODE: 'Copiar código',
    FLOW: 'Flow',
};

/**
 * Reúne os "detalhes" de um template (variáveis, mídia do cabeçalho e botões)
 * que antes apareciam como vários selos dentro da linha da variante.
 */
export function getTemplateDetails(tpl, getVariableLabels) {
    if (!tpl) return { variables: [], media: null, buttons: [], category: null, count: 0 };
    const header = tpl.components?.find((c) => String(c?.type || '').toUpperCase() === 'HEADER');
    const media = header && ['IMAGE', 'VIDEO', 'DOCUMENT'].includes(header.format) ? header.format : null;
    const buttonsComp = tpl.components?.find((c) => String(c?.type || '').toUpperCase() === 'BUTTONS');
    const buttons = Array.isArray(buttonsComp?.buttons) ? buttonsComp.buttons : [];
    const variables = getVariableLabels(tpl);
    return {
        variables,
        media,
        buttons,
        category: tpl.category || 'MARKETING',
        count: variables.length + (media ? 1 : 0) + buttons.length,
    };
}

function Section({ title, children }) {
    return (
        <div className="space-y-1.5">
            <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">{title}</p>
            {children}
        </div>
    );
}

export default function AbTemplateDetailsModal({ isOpen, onClose, variantKey, template, details }) {
    useEffect(() => {
        if (!isOpen) return undefined;
        const handleEsc = (e) => {
            if (e.key === 'Escape') {
                e.stopPropagation();
                onClose();
            }
        };
        window.addEventListener('keydown', handleEsc, true);
        return () => window.removeEventListener('keydown', handleEsc, true);
    }, [isOpen, onClose]);

    if (!isOpen || !template) return null;

    return createPortal(
        <div
            className="fixed inset-0 z-[100010] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
            onMouseDown={(e) => {
                if (e.target === e.currentTarget) onClose();
            }}
        >
            <div
                role="dialog"
                aria-label={variantKey ? `Detalhes do template da Variante ${variantKey}` : 'Detalhes do template'}
                data-testid={variantKey ? `ab-details-modal-${variantKey}` : 'template-details-modal'}
                className="w-full max-w-md bg-slate-900/95 border border-white/10 rounded-2xl shadow-2xl backdrop-blur-xl overflow-hidden"
            >
                <div className="flex items-center justify-between gap-3 px-5 py-4 border-b border-white/10">
                    <div className="min-w-0">
                        <p className="text-[10px] font-black uppercase tracking-[0.18em] text-indigo-300 flex items-center gap-1.5">
                            <FiInfo className="w-3.5 h-3.5" /> {variantKey ? `Variante ${variantKey}` : 'Template selecionado'}
                        </p>
                        <p className="text-sm font-bold text-white truncate" title={template.name}>
                            {template.is_pinned && <span className="mr-1">📌</span>}
                            {template.name}
                        </p>
                    </div>
                    <button
                        type="button"
                        onClick={onClose}
                        aria-label="Fechar detalhes"
                        className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition-all"
                    >
                        <FiX className="w-4 h-4" />
                    </button>
                </div>

                <div className="px-5 py-4 space-y-4 max-h-[60vh] overflow-y-auto premium-scrollbar">
                    <Section title="Categoria">
                        <span className="inline-block text-[10px] font-black uppercase tracking-wider px-2 py-1 rounded-lg bg-slate-800 text-slate-300 border border-white/10">
                            {details.category}
                        </span>
                    </Section>

                    <Section title={`Variáveis (${details.variables.length})`}>
                        {details.variables.length > 0 ? (
                            <div className="flex flex-wrap gap-1.5" data-testid={variantKey ? `ab-details-vars-${variantKey}` : 'template-details-vars'}>
                                {details.variables.map((v) => (
                                    <span
                                        key={v}
                                        className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[11px] font-mono font-black"
                                    >
                                        {v}
                                    </span>
                                ))}
                            </div>
                        ) : (
                            <p className="text-xs text-slate-500 italic">Sem variáveis</p>
                        )}
                    </Section>

                    <Section title="Mídia do cabeçalho">
                        <p className="text-xs font-semibold text-slate-200">
                            {details.media ? MEDIA_LABELS[details.media] : 'Sem mídia'}
                        </p>
                    </Section>

                    <Section title={`Botões (${details.buttons.length})`}>
                        {details.buttons.length > 0 ? (
                            <ul className="space-y-1">
                                {details.buttons.map((btn, idx) => (
                                    <li
                                        key={`${btn.type}-${idx}`}
                                        className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-white/5 border border-white/10 text-xs"
                                    >
                                        <span className="text-slate-200 font-semibold truncate">{btn.text || `Botão ${idx + 1}`}</span>
                                        <span className="text-[9px] font-black uppercase tracking-wider text-slate-400 flex-shrink-0">
                                            {BUTTON_LABELS[btn.type] || btn.type}
                                        </span>
                                    </li>
                                ))}
                            </ul>
                        ) : (
                            <p className="text-xs text-slate-500 italic">Sem botões</p>
                        )}
                    </Section>
                </div>
            </div>
        </div>,
        document.body
    );
}
