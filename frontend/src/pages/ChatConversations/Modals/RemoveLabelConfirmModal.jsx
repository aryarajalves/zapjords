import React from 'react';
import { createPortal } from 'react-dom';
import { FiAlertTriangle } from 'react-icons/fi';

// Confirmação de remoção de etiqueta: centralizada, backdrop preto, não fecha ao clicar fora.
export default function RemoveLabelConfirmModal({ label, contactName, isRemoving, onCancel, onConfirm }) {
    if (!label) return null;

    const content = (
        <div
            className="fixed inset-0 z-[1000000] flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm animate-in fade-in duration-150"
            onClick={(e) => e.stopPropagation()}
            data-testid="remove-label-confirm-modal"
        >
            <div className="bg-slate-900 border border-slate-700/80 rounded-2xl w-full max-w-sm shadow-2xl ring-1 ring-white/10 p-6 animate-in zoom-in-95 duration-150">
                <div className="flex items-center gap-2.5 mb-3">
                    <div className="p-2 rounded-xl bg-red-500/10 text-red-400 border border-red-500/20">
                        <FiAlertTriangle size={18} />
                    </div>
                    <h3 className="font-bold text-white text-base">Remover etiqueta</h3>
                </div>
                <p className="text-sm text-slate-300 break-words">
                    Remover a etiqueta <strong className="text-white">{label}</strong> de{' '}
                    <strong className="text-white">{contactName || 'este contato'}</strong>?
                </p>
                <p className="text-xs text-slate-500 mt-2">
                    A etiqueta sai do contato em todo o sistema. A posição no CRM não muda.
                </p>
                <div className="flex items-center justify-end gap-2 mt-6">
                    <button
                        type="button"
                        onClick={onCancel}
                        disabled={isRemoving}
                        className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold transition cursor-pointer disabled:opacity-50"
                    >
                        Cancelar
                    </button>
                    <button
                        type="button"
                        onClick={onConfirm}
                        disabled={isRemoving}
                        data-testid="btn-confirm-remove-label"
                        className="px-4 py-2 rounded-xl bg-red-600 hover:bg-red-500 text-white text-xs font-semibold transition cursor-pointer disabled:opacity-60 inline-flex items-center gap-2"
                    >
                        {isRemoving && <span className="w-3 h-3 border-2 border-white/40 border-t-white rounded-full animate-spin" />}
                        {isRemoving ? 'Removendo...' : 'Remover'}
                    </button>
                </div>
            </div>
        </div>
    );

    return typeof document !== 'undefined' ? createPortal(content, document.body) : content;
}
