import { useCallback, useEffect, useState } from 'react';
import { toast } from 'react-hot-toast';

import { fetchWithAuth } from '../../../AuthContext';
import { API_URL } from '../../../config';
import { setHotLeadPriority } from './hotLeadsStore';

/**
 * Estado de Lead Quente do contato da conversa aberta (menu ⋮ do Atendimento).
 * Só consulta a API quando `enabled` (menu aberto), para não pesar a troca de conversas.
 */
export function useConversationHotLead({ phone, contactName, clientId, enabled }) {
    const [lead, setLead] = useState(null);
    const [isLoading, setIsLoading] = useState(false);
    const [isSaving, setIsSaving] = useState(false);

    useEffect(() => {
        setLead(null);
    }, [phone, clientId]);

    useEffect(() => {
        if (!enabled || !phone || !clientId) return;
        let cancelled = false;
        setIsLoading(true);
        fetchWithAuth(`${API_URL}/hot-leads/by-phone?phone=${encodeURIComponent(phone)}`, {
            headers: { 'X-Client-ID': clientId },
        })
            .then(res => (res.ok ? res.json() : { lead: null }))
            .then(data => { if (!cancelled) setLead(data?.lead || null); })
            .catch(() => { if (!cancelled) setLead(null); })
            .finally(() => { if (!cancelled) setIsLoading(false); });
        return () => { cancelled = true; };
    }, [enabled, phone, clientId]);

    const markAsHotLead = useCallback(async (priority) => {
        if (!phone || !clientId) return;
        setIsSaving(true);
        try {
            const res = await fetchWithAuth(`${API_URL}/hot-leads/manual`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-Client-ID': clientId },
                body: JSON.stringify({ contact_phone: phone, contact_name: contactName || '', priority }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                toast.error(data.detail || 'Erro ao marcar como Lead Quente.');
                return;
            }
            setLead(data.lead);
            setHotLeadPriority(phone, data.lead?.priority || priority);
            toast.success(data.created
                ? `Marcado como Lead Quente (${priority}).`
                : `Prioridade do Lead Quente alterada para ${priority}.`);
        } catch {
            toast.error('Erro de conexão ao marcar como Lead Quente.');
        } finally {
            setIsSaving(false);
        }
    }, [phone, contactName, clientId]);

    const removeHotLead = useCallback(async () => {
        if (!lead || !clientId) return;
        setIsSaving(true);
        try {
            const res = await fetchWithAuth(`${API_URL}/hot-leads/${lead.id}`, {
                method: 'DELETE',
                headers: { 'X-Client-ID': clientId },
            });
            if (!res.ok) {
                const data = await res.json().catch(() => ({}));
                toast.error(data.detail || 'Erro ao remover dos Leads Quentes.');
                return;
            }
            setLead(null);
            setHotLeadPriority(phone, null);
            toast.success('Removido dos Leads Quentes.');
        } catch {
            toast.error('Erro de conexão ao remover dos Leads Quentes.');
        } finally {
            setIsSaving(false);
        }
    }, [lead, clientId, phone]);

    return { lead, isLoading, isSaving, markAsHotLead, removeHotLead };
}
