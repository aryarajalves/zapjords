import { useEffect, useState } from 'react';
import { API_URL } from '../config';

// Cliente ativo salvo pelo AuthContext (o seletor de cliente grava em cached_active_client)
const cachedActiveClientId = () => {
    try {
        return JSON.parse(localStorage.getItem('cached_active_client') || 'null')?.id || null;
    } catch {
        return null;
    }
};

/**
 * Carrega as pastas de etiquetas do cliente para agrupar os seletores.
 * Se falhar, devolve lista vazia (o seletor continua funcionando sem pastas).
 */
const useLabelFolderGroups = (clientId, enabled = true) => {
    const [folders, setFolders] = useState([]);

    useEffect(() => {
        if (!enabled) return undefined;
        let cancelled = false;
        (async () => {
            try {
                // fetch direto (sem fetchWithAuth): é uma leitura opcional e não deve deslogar nem interferir em outras chamadas
                const token = localStorage.getItem('token');
                const effectiveClientId = clientId || cachedActiveClientId() || localStorage.getItem('activeClientId') || localStorage.getItem('client_id');
                const headers = { Authorization: token ? `Bearer ${token}` : '' };
                if (effectiveClientId && effectiveClientId !== 'undefined' && effectiveClientId !== 'null') {
                    headers['X-Client-ID'] = String(effectiveClientId);
                }
                if (typeof fetch !== 'function') return;
                const res = await fetch(`${API_URL}/chat/label-folders`, { headers });
                if (!res?.ok) return;
                const data = await res.json();
                if (!cancelled && Array.isArray(data)) {
                    setFolders(data.filter((f) => f && Array.isArray(f.label_names)));
                }
            } catch (error) {
                console.error('Erro ao carregar pastas de etiquetas:', error);
            }
        })();
        return () => { cancelled = true; };
    }, [clientId, enabled]);

    return folders;
};

export default useLabelFolderGroups;
