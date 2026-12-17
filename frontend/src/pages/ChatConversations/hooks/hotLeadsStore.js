import { useEffect, useSyncExternalStore } from 'react';

import { fetchWithAuth } from '../../../AuthContext';
import { API_URL } from '../../../config';

/**
 * Store leve (telefone → prioridade) dos Leads Quentes do cliente ativo,
 * usado pelo selo 🔥 na lista e no cabeçalho do Atendimento.
 */
export const HOT_LEADS_CHANGED_EVENT = 'hot-leads-changed';

let state = { clientId: null, map: {} };
const listeners = new Set();

const emit = () => listeners.forEach(l => l());
const subscribe = (listener) => {
    listeners.add(listener);
    return () => listeners.delete(listener);
};

export const normalizePhone = (phone) => String(phone || '').replace(/\D/g, '');

export function setHotLeadPriority(phone, priority) {
    const digits = normalizePhone(phone);
    if (!digits) return;
    const map = { ...state.map };
    if (priority) map[digits] = priority;
    else delete map[digits];
    state = { ...state, map };
    emit();
}

export async function loadHotLeadMap(clientId) {
    if (!clientId) return;
    try {
        const res = await fetchWithAuth(`${API_URL}/hot-leads/phone-map`, { headers: { 'X-Client-ID': clientId } });
        if (!res.ok) return;
        const data = await res.json();
        const map = {};
        (data.items || []).forEach(i => { map[normalizePhone(i.phone)] = i.priority; });
        state = { clientId, map };
        emit();
    } catch (err) {
        console.error('Erro ao carregar o mapa de Leads Quentes:', err);
    }
}

/** Aplica um evento de tempo real (new_hot_lead / hot_lead_updated / hot_lead_deleted). */
export function applyHotLeadEvent(eventName, data) {
    if (!data?.contact_phone) return;
    if (eventName === 'hot_lead_deleted') setHotLeadPriority(data.contact_phone, null);
    else setHotLeadPriority(data.contact_phone, data.priority);
}

export function resetHotLeadsStore() {
    state = { clientId: null, map: {} };
    emit();
}

/** Carrega o mapa do cliente e mantém em sincronia com os eventos de tempo real. */
export function useHotLeadMapLoader(clientId) {
    useEffect(() => {
        if (!clientId) return undefined;
        if (state.clientId !== clientId) state = { clientId, map: {} };
        loadHotLeadMap(clientId);
        const onChange = (e) => applyHotLeadEvent(e.detail?.event, e.detail?.data);
        window.addEventListener(HOT_LEADS_CHANGED_EVENT, onChange);
        return () => window.removeEventListener(HOT_LEADS_CHANGED_EVENT, onChange);
    }, [clientId]);
}

/** Prioridade de Lead Quente do telefone (ou null). */
export function useHotLeadPriority(phone) {
    const digits = normalizePhone(phone);
    return useSyncExternalStore(subscribe, () => (digits ? state.map[digits] || null : null));
}
