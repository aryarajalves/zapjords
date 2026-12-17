import { useEffect, useRef } from 'react';

import { WS_URL } from '../../config';
import { isTokenExpired, handleSessionExpired } from '../../utils/tokenUtils';

export const HOT_LEAD_EVENTS = ['new_hot_lead', 'hot_lead_updated', 'hot_lead_deleted'];

/**
 * Atualiza a tela de Leads Quentes em tempo real.
 * Chama `onChange(eventName, data)` (com debounce) quando um lead do cliente ativo é criado, alterado ou removido.
 */
export function useHotLeadsWebSocket({ clientId, onChange }) {
    const onChangeRef = useRef(onChange);
    const debounceRef = useRef(null);

    useEffect(() => {
        onChangeRef.current = onChange;
    }, [onChange]);

    useEffect(() => {
        if (!clientId) return;

        let ws = null;
        let reconnectTimeout = null;
        let isDisposed = false;

        const scheduleReconnect = (delay) => {
            if (isTokenExpired(localStorage.getItem('token'))) {
                handleSessionExpired();
                return;
            }
            if (!isDisposed) reconnectTimeout = setTimeout(connect, delay);
        };

        const connect = () => {
            if (isDisposed) return;
            try {
                const wsBase = WS_URL.endsWith('/ws') ? WS_URL : `${WS_URL}/ws`;
                const token = localStorage.getItem('token') || '';
                if (isTokenExpired(token)) {
                    handleSessionExpired();
                    return;
                }
                ws = new WebSocket(token ? `${wsBase}?token=${token}` : wsBase);

                ws.onopen = () => {
                    ws.send(JSON.stringify({ event: 'subscribe_client', client_id: clientId }));
                };

                ws.onmessage = (event) => {
                    try {
                        const message = JSON.parse(event.data);
                        const evtName = message.event || message.type;
                        if (!HOT_LEAD_EVENTS.includes(evtName)) return;
                        const data = message.data || {};
                        if (data.client_id && String(data.client_id) !== String(clientId)) return;

                        if (debounceRef.current) clearTimeout(debounceRef.current);
                        debounceRef.current = setTimeout(() => {
                            onChangeRef.current?.(evtName, data);
                        }, 300);
                    } catch (err) {
                        console.error('Erro ao processar evento de Leads Quentes no WebSocket:', err);
                    }
                };

                ws.onclose = () => scheduleReconnect(3000);
            } catch (err) {
                console.error('Falha ao conectar WebSocket de Leads Quentes:', err);
                scheduleReconnect(5000);
            }
        };

        connect();

        return () => {
            isDisposed = true;
            if (debounceRef.current) clearTimeout(debounceRef.current);
            if (reconnectTimeout) clearTimeout(reconnectTimeout);
            if (ws) ws.close();
        };
    }, [clientId]);
}
