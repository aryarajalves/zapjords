import { useCallback, useEffect, useState } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../../config';

// Aprovação humana (opção A) dos disparos em massa preparados por IAs via MCP
const useMcpDispatchApprovals = ({ user, activeClient, enabled = true }) => {
    const [drafts, setDrafts] = useState([]);
    const [pendingCount, setPendingCount] = useState(0);
    const [loading, setLoading] = useState(false);
    const [busyId, setBusyId] = useState(null);

    const clientId = activeClient?.id || user?.client_id || '';

    const request = useCallback(async (path, options = {}) => {
        const res = await fetch(`${API_URL}${path}`, {
            ...options,
            headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${localStorage.getItem('token')}`,
                'X-Client-ID': String(clientId),
            },
        });
        let data = null;
        try {
            data = await res.json();
        } catch {
            data = null;
        }
        if (!res.ok) throw new Error(data?.detail || 'Falha na comunicação com o servidor.');
        return data;
    }, [clientId]);

    const loadCount = useCallback(async () => {
        try {
            const data = await request('/api-keys/mcp/dispatches/pending-count');
            setPendingCount(Number(data?.pending) || 0);
        } catch {
            setPendingCount(0);
        }
    }, [request]);

    const loadDrafts = useCallback(async () => {
        setLoading(true);
        try {
            const data = await request('/api-keys/mcp/dispatches?status=pending_approval');
            const list = Array.isArray(data) ? data : [];
            setDrafts(list);
            setPendingCount(list.length);
        } catch (err) {
            toast.error(err.message || 'Erro ao carregar os disparos pendentes.');
        } finally {
            setLoading(false);
        }
    }, [request]);

    useEffect(() => {
        if (enabled && clientId) loadCount();
    }, [enabled, clientId, loadCount]);

    const decide = async (draft, action, body) => {
        setBusyId(draft.rascunho_id);
        try {
            const data = await request(`/api-keys/mcp/dispatches/${draft.rascunho_id}/${action}`, {
                method: 'POST',
                body: JSON.stringify(body || {}),
            });
            setDrafts((prev) => prev.filter((d) => d.rascunho_id !== draft.rascunho_id));
            setPendingCount((n) => Math.max(0, n - 1));
            toast.success(action === 'approve'
                ? `Disparo aprovado e colocado na fila${data?.disparo_id ? ` (#${data.disparo_id})` : ''}.`
                : 'Disparo rejeitado. Nada foi enviado.');
            return true;
        } catch (err) {
            toast.error(err.message || 'Não foi possível concluir a ação.');
            return false;
        } finally {
            setBusyId(null);
        }
    };

    return {
        drafts, pendingCount, loading, busyId,
        loadDrafts, loadCount,
        approve: (draft) => decide(draft, 'approve'),
        reject: (draft, reason) => decide(draft, 'reject', { reason: reason || null }),
    };
};

export default useMcpDispatchApprovals;
