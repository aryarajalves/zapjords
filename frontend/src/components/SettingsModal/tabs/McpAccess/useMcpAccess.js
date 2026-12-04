import { useCallback, useEffect, useState } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../../config';

// Hook com toda a comunicação da seção "Acesso via MCP" com a API
const useMcpAccess = ({ user, activeClient }) => {
    const [catalog, setCatalog] = useState([]);
    const [keys, setKeys] = useState([]);
    const [usage, setUsage] = useState([]);
    const [loading, setLoading] = useState(true);
    const [creating, setCreating] = useState(false);
    const [revokingId, setRevokingId] = useState(null);
    const [createdKey, setCreatedKey] = useState(null);
    const [savingDispatchId, setSavingDispatchId] = useState(null);

    const clientId = activeClient?.id || user?.client_id || '';

    const getHeaders = useCallback(() => ({
        'Content-Type': 'application/json',
        Authorization: `Bearer ${localStorage.getItem('token')}`,
        'X-Client-ID': String(clientId),
    }), [clientId]);

    const request = useCallback(async (path, options = {}) => {
        const res = await fetch(`${API_URL}${path}`, { ...options, headers: getHeaders() });
        let data = null;
        try {
            data = await res.json();
        } catch {
            data = null;
        }
        if (!res.ok) throw new Error(data?.detail || 'Falha na comunicação com o servidor.');
        return data;
    }, [getHeaders]);

    const loadAll = useCallback(async () => {
        setLoading(true);
        try {
            const [catalogData, keysData, usageData] = await Promise.all([
                request('/api-keys/mcp/scopes'),
                request('/api-keys?kind=mcp'),
                request('/api-keys/usage?limit=50'),
            ]);
            setCatalog(Array.isArray(catalogData) ? catalogData : []);
            setKeys(Array.isArray(keysData) ? keysData : []);
            setUsage(Array.isArray(usageData) ? usageData : []);
        } catch (err) {
            toast.error(err.message || 'Erro ao carregar o acesso via MCP.');
        } finally {
            setLoading(false);
        }
    }, [request]);

    useEffect(() => {
        if (clientId) {
            loadAll();
        } else {
            setLoading(false);
        }
    }, [clientId, loadAll]);

    const createKey = async ({ name, scopes, expiresInDays }) => {
        setCreating(true);
        setCreatedKey(null);
        try {
            const payload = { name: name.trim(), scopes };
            if (expiresInDays) payload.expires_in_days = Number(expiresInDays);
            const data = await request('/api-keys', { method: 'POST', body: JSON.stringify(payload) });
            setCreatedKey(data);
            toast.success('Chave MCP criada! Copie agora: ela não será exibida novamente.');
            await loadAll();
            return true;
        } catch (err) {
            toast.error(err.message || 'Erro ao criar a chave MCP.');
            return false;
        } finally {
            setCreating(false);
        }
    };

    const revokeKey = async (key) => {
        setRevokingId(key.id);
        try {
            await request(`/api-keys/${key.id}/revoke`, { method: 'POST' });
            toast.success('Chave MCP revogada.');
            await loadAll();
            return true;
        } catch (err) {
            toast.error(err.message || 'Erro ao revogar a chave MCP.');
            return false;
        } finally {
            setRevokingId(null);
        }
    };

    // Opção B: confirmação automática de disparos via MCP (por chave)
    const saveDispatchSettings = async (key, settings) => {
        setSavingDispatchId(key.id);
        try {
            const updated = await request(`/api-keys/${key.id}/dispatch-settings`, {
                method: 'PATCH',
                body: JSON.stringify(settings),
            });
            setKeys((prev) => prev.map((k) => (k.id === key.id ? { ...k, ...updated } : k)));
            toast.success(settings.auto_confirm ? 'Confirmação automática ligada.' : 'Confirmação automática desligada.');
            return true;
        } catch (err) {
            toast.error(err.message || 'Erro ao salvar a configuração de disparos.');
            return false;
        } finally {
            setSavingDispatchId(null);
        }
    };

    return {
        catalog, keys, usage, loading, creating, revokingId, createdKey, savingDispatchId,
        setCreatedKey, createKey, revokeKey, saveDispatchSettings, reload: loadAll,
    };
};

export default useMcpAccess;
