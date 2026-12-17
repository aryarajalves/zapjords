import { useState, useCallback } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';
import { useClient } from '../../../contexts/ClientContext';

/**
 * Consulta, para cada contato da lista de disparo, se temos o nome do WhatsApp
 * (salvo na conversa do chat quando o contato escreve). Status por telefone:
 * found (com nome), no_name (escreveu, mas sem nome no perfil) e no_chat (nunca escreveu).
 */
export function useWhatsappNamesLookup({ contacts = [], activeClient: propClient } = {}) {
    let clientFromContext = null;
    try {
        clientFromContext = useClient()?.activeClient;
    } catch {
        // Contexto pode não estar disponível em testes isolados
    }
    const activeClient = propClient || clientFromContext;

    const [showWaNames, setShowWaNames] = useState(false);
    const [isLoadingWaNames, setIsLoadingWaNames] = useState(false);
    const [waNamesMap, setWaNamesMap] = useState({});

    const fetchWaNames = useCallback(async (list = contacts) => {
        if (!activeClient?.id) {
            toast.error('Selecione um cliente ativo primeiro');
            return;
        }
        const phones = list.map(c => c.phone).filter(Boolean);
        if (phones.length === 0) return;

        setIsLoadingWaNames(true);
        try {
            const newMap = {};
            for (let i = 0; i < phones.length; i += 500) {
                const res = await fetchWithAuth(`${API_URL}/leads/contacts-whatsapp-names`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ phones: phones.slice(i, i + 500) })
                }, activeClient.id);
                if (!res.ok) throw new Error(`HTTP ${res.status}`);
                Object.assign(newMap, await res.json());
            }
            setWaNamesMap(prev => ({ ...prev, ...newMap }));
            const missing = Object.values(newMap).filter(v => v.status !== 'found').length;
            toast.success(`Consulta concluída: ${missing} contato(s) sem nome no WhatsApp`);
        } catch (error) {
            console.error('Erro ao consultar nomes do WhatsApp:', error);
            toast.error('Erro ao consultar nomes do WhatsApp');
        } finally {
            setIsLoadingWaNames(false);
        }
    }, [contacts, activeClient]);

    const toggleShowWaNames = useCallback(async () => {
        const next = !showWaNames;
        setShowWaNames(next);
        const pending = contacts.filter(c => c.phone && !waNamesMap[c.phone]);
        if (next && pending.length > 0) {
            await fetchWaNames(pending);
        }
    }, [showWaNames, waNamesMap, contacts, fetchWaNames]);

    return { showWaNames, isLoadingWaNames, waNamesMap, fetchWaNames, toggleShowWaNames };
}
