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
    const [savingKeyId, setSavingKeyId] = useState(null);
    const [publicBaseUrl, setPublicBaseUrl] = useState('');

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

            try {
                const settingsData = await request('/settings/');
                const webhookBase = settingsData?.WEBHOOK_BASE_URL;
                if (typeof webhookBase === 'string' && webhookBase.trim()) {
                    setPublicBaseUrl(webhookBase.trim());
                }
            } catch {
                // Mantém fallback (WEBHOOK_BASE_URL do frontend / API_URL) se /settings não responder
            }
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

    // Edição da chave (nome, escopos, validade e opção B). O token não muda.
    const updateKey = async (key, changes) => {
        setSavingKeyId(key.id);
        try {
            const updated = await request(`/api-keys/${key.id}`, {
                method: 'PATCH',
                body: JSON.stringify(changes),
            });
            setKeys((prev) => prev.map((k) => (k.id === key.id ? { ...k, ...updated } : k)));
            toast.success('Chave MCP atualizada. As mudanças valem na próxima chamada.');
            // A edição entra no registro de uso (auditoria)
            request('/api-keys/usage?limit=50')
                .then((data) => setUsage(Array.isArray(data) ? data : []))
                .catch(() => {});
            return true;
        } catch (err) {
            toast.error(err.message || 'Erro ao salvar a chave MCP.');
            return false;
        } finally {
            setSavingKeyId(null);
        }
    };

    return {
        catalog, keys, usage, loading, creating, revokingId, createdKey, savingKeyId,
        publicBaseUrl,
        setCreatedKey, createKey, revokeKey, updateKey, reload: loadAll,
    };
};

export default useMcpAccess;
