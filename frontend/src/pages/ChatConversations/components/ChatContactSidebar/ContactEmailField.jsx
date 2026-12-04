import React, { useState, useEffect } from 'react';
import { FiEdit2, FiCheck, FiX, FiLoader, FiMail, FiCopy } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';

export default function ContactEmailField({
    selectedConvo,
    setSelectedConvo,
    setConversations
}) {
    const [isEditingEmail, setIsEditingEmail] = useState(false);
    const [editEmail, setEditEmail] = useState('');
    const [isSavingEmail, setIsSavingEmail] = useState(false);
    const [copied, setCopied] = useState(false);

    useEffect(() => {
        setEditEmail(selectedConvo?.email || '');
        setIsEditingEmail(false);
        setCopied(false);
    }, [selectedConvo?.id, selectedConvo?.email]);

    const handleStartEditEmail = () => {
        setEditEmail(selectedConvo?.email || '');
        setIsEditingEmail(true);
    };

    const handleCancelEditEmail = () => {
        setIsEditingEmail(false);
        setEditEmail(selectedConvo?.email || '');
    };

    const handleCopyEmail = async (e) => {
        e.stopPropagation();
        if (!selectedConvo?.email) return;
        try {
            await navigator.clipboard?.writeText(selectedConvo.email);
            setCopied(true);
            toast.success('E-mail copiado!');
            setTimeout(() => setCopied(false), 1800);
        } catch {
            toast.error('Não foi possível copiar o e-mail');
        }
    };

    const handleSaveContactEmail = async () => {
        if (!selectedConvo?.id) return;
        setIsSavingEmail(true);
        try {
            const res = await fetchWithAuth(
                `${API_URL}/chat/conversations/${selectedConvo.id}/email`,
                {
                    method: 'PATCH',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ email: editEmail.trim() })
                },
                selectedConvo.client_id
            );

            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData.detail || 'Falha ao atualizar o e-mail');
            }

            const data = await res.json();
            const updatedEmail = data.email ?? null;

            setSelectedConvo?.(prev => (prev ? { ...prev, email: updatedEmail } : prev));

            setConversations?.(prev => (prev || []).map(c =>
                (c.id === selectedConvo.id || c.phone === selectedConvo.phone)
                    ? { ...c, email: updatedEmail }
                    : c
            ));

            window.dispatchEvent(new CustomEvent('contact-email-updated', {
                detail: {
                    id: selectedConvo.id,
                    phone: selectedConvo.phone,
                    email: updatedEmail
                }
            }));

            toast.success(updatedEmail ? 'E-mail atualizado com sucesso!' : 'E-mail removido com sucesso!');
            setIsEditingEmail(false);
        } catch (error) {
            toast.error(error.message || 'Erro ao atualizar o e-mail');
        } finally {
            setIsSavingEmail(false);
        }
    };

    return (
        <div className="pt-0.5">
            {isEditingEmail ? (
                <div
                    className="flex items-center gap-1.5 justify-center px-2 py-0.5"
                    onClick={(e) => e.stopPropagation()}
                    onMouseDown={(e) => e.stopPropagation()}
                >
                    <div className="relative flex items-center w-full max-w-[215px]">
                        <FiMail className="absolute left-2.5 text-sky-500 shrink-0" size={12} />
                        <input
                            type="email"
                            value={editEmail}
                            onChange={(e) => setEditEmail(e.target.value)}
                            onClick={(e) => e.stopPropagation()}
                            onMouseDown={(e) => e.stopPropagation()}
                            onKeyDown={(e) => {
                                e.stopPropagation();
                                if (e.key === 'Enter') {
                                    e.preventDefault();
                                    handleSaveContactEmail();
                                } else if (e.key === 'Escape') {
                                    e.preventDefault();
                                    handleCancelEditEmail();
                                }
                            }}
                            disabled={isSavingEmail}
                            autoFocus
                            placeholder="contato@email.com"
                            data-testid="edit-contact-email-input"
                            className="w-full pl-7 pr-2 py-1 text-center text-xs font-medium bg-gray-100 dark:bg-white/10 border border-sky-500/60 rounded-lg text-gray-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-sky-500"
                        />
                    </div>
                    <button
                        type="button"
                        onClick={(e) => {
                            e.stopPropagation();
                            handleSaveContactEmail();
                        }}
                        disabled={isSavingEmail}
                        className="p-1.5 rounded-lg bg-sky-500/10 hover:bg-sky-500/20 text-sky-500 transition cursor-pointer disabled:opacity-40 shrink-0"
                        title="Salvar e-mail (Enter)"
                        data-testid="save-contact-email-btn"
                    >
                        {isSavingEmail ? <FiLoader className="animate-spin" size={13} /> : <FiCheck size={13} />}
                    </button>
                    <button
                        type="button"
                        onClick={(e) => {
                            e.stopPropagation();
                            handleCancelEditEmail();
                        }}
                        disabled={isSavingEmail}
                        className="p-1.5 rounded-lg bg-red-500/10 hover:bg-red-500/20 text-red-500 transition cursor-pointer shrink-0"
                        title="Cancelar (Esc)"
                        data-testid="cancel-contact-email-btn"
                    >
                        <FiX size={13} />
                    </button>
                </div>
            ) : selectedConvo?.email ? (
                <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-sky-500/10 border border-sky-500/30 text-gray-800 dark:text-gray-200 group/email shadow-xs hover:border-sky-500/50 transition max-w-full">
                    <FiMail className="text-sky-500 shrink-0" size={12} />
                    <span
                        className="text-xs font-medium text-sky-600 dark:text-sky-400 truncate max-w-[175px] tracking-tight"
                        title={selectedConvo.email}
                        data-testid="contact-email-display"
                    >
                        {selectedConvo.email}
                    </span>
                    <button
                        type="button"
                        onClick={handleCopyEmail}
                        className="p-0.5 text-gray-400 hover:text-sky-500 opacity-60 group-hover/email:opacity-100 transition-opacity cursor-pointer rounded shrink-0"
                        title="Copiar e-mail"
                        data-testid="copy-contact-email-btn"
                    >
                        {copied ? <FiCheck size={11} className="text-emerald-500" /> : <FiCopy size={11} />}
                    </button>
                    <button
                        type="button"
                        onClick={handleStartEditEmail}
                        className="p-0.5 text-gray-400 hover:text-sky-500 opacity-60 group-hover/email:opacity-100 transition-opacity cursor-pointer rounded shrink-0"
                        title="Editar e-mail"
                        data-testid="edit-contact-email-btn"
                    >
                        <FiEdit2 size={11} />
                    </button>
                </div>
            ) : (
                <button
                    type="button"
                    onClick={handleStartEditEmail}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-dashed border-gray-300 dark:border-white/20 text-gray-500 dark:text-gray-400 hover:border-sky-500/50 hover:text-sky-500 dark:hover:text-sky-400 bg-gray-50/50 dark:bg-white/[0.02] hover:bg-sky-500/5 text-xs transition cursor-pointer group"
                    title="Adicionar e-mail do contato"
                    data-testid="add-contact-email-btn"
                >
                    <FiMail size={12} className="text-gray-400 group-hover:text-sky-500 transition-colors" />
                    <span>Adicionar e-mail</span>
                </button>
            )}
        </div>
    );
}
