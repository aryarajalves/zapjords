import React, { useState, useEffect } from 'react';
import { FiServer } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../config';
import McpPresetsSettingsPanel from './McpPresetsSettingsPanel';
import McpServerForm from './McpServerForm';
import McpServerList from './McpServerList';
import McpAccessPanel from './McpAccess';

const INITIAL_FORM = {
    name: '',
    url: '',
    auth_type: 'api_key',
    auth_header: 'X-API-Key',
    auth_token: '',
    timeout_seconds: 15,
    is_active: true,
};

const McpServersTab = ({ user, activeClient }) => {
    const [activeSubTab, setActiveSubTab] = useState('servers');
    const [servers, setServers] = useState([]);
    const [loadingList, setLoadingList] = useState(true);
    const [saving, setSaving] = useState(false);
    const [syncingId, setSyncingId] = useState(null);
    const [deletingId, setDeletingId] = useState(null);
    const [serverToDelete, setServerToDelete] = useState(null);
    const [editingId, setEditingId] = useState(null);
    const [expandedToolsId, setExpandedToolsId] = useState(null);
    const [form, setForm] = useState(INITIAL_FORM);

    const getHeaders = () => {
        const token = localStorage.getItem('token');
        const clientId = activeClient?.id || user?.client_id || '';
        return {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`,
            'X-Client-ID': String(clientId),
        };
    };

    const fetchServers = async () => {
        setLoadingList(true);
        try {
            const res = await fetch(`${API_URL}/mcp-servers?page=1&limit=50`, { headers: getHeaders() });
            if (!res.ok) throw new Error('Falha ao listar servidores MCP');
            const data = await res.json();
            setServers(data.items || []);
        } catch (err) {
            toast.error(err.message || 'Erro ao carregar servidores MCP');
        } finally {
            setLoadingList(false);
        }
    };

    useEffect(() => {
        fetchServers();
    }, [activeClient?.id]);

    const resetForm = () => {
        setEditingId(null);
        setForm(INITIAL_FORM);
    };

    const handleSubmit = async (e) => {
        if (e && e.preventDefault) e.preventDefault();
        if (!form.name.trim() || !form.url.trim()) {
            toast.error('Informe o nome e a URL Streamable HTTP do servidor MCP.');
            return;
        }
        setSaving(true);
        try {
            const endpoint = editingId ? `${API_URL}/mcp-servers/${editingId}` : `${API_URL}/mcp-servers`;
            const method = editingId ? 'PUT' : 'POST';
            const payload = {
                name: form.name.trim(),
                url: form.url.trim(),
                auth_type: form.auth_type,
                auth_header: form.auth_header.trim() || 'X-API-Key',
                timeout_seconds: Number(form.timeout_seconds) || 15,
                is_active: Boolean(form.is_active),
            };
            if (form.auth_token.trim()) {
                payload.auth_token = form.auth_token.trim();
            }

            const res = await fetch(endpoint, {
                method,
                headers: getHeaders(),
                body: JSON.stringify(payload),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || 'Erro ao salvar servidor MCP');

            toast.success(editingId ? 'Servidor MCP atualizado!' : 'Servidor MCP cadastrado!');
            resetForm();
            await fetchServers();
        } catch (err) {
            toast.error(err.message || 'Erro ao salvar servidor MCP');
        } finally {
            setSaving(false);
        }
    };

    const handleEdit = (srv) => {
        setEditingId(srv.id);
        setForm({
            name: srv.name || '',
            url: srv.url || '',
            auth_type: srv.auth_type || 'api_key',
            auth_header: srv.auth_header || 'X-API-Key',
            auth_token: '',
            timeout_seconds: srv.timeout_seconds || 15,
            is_active: srv.is_active !== false,
        });
    };

    const handleSync = async (srv) => {
        setSyncingId(srv.id);
        try {
            const res = await fetch(`${API_URL}/mcp-servers/${srv.id}/sync`, {
                method: 'POST',
                headers: getHeaders(),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || 'Falha ao sincronizar ferramentas');
            const count = (data.tools || []).length;
            toast.success(`${count} ferramenta(s) sincronizada(s) de ${srv.name}!`);
            setExpandedToolsId(srv.id);
            await fetchServers();
        } catch (err) {
            toast.error(err.message || 'Erro ao sincronizar servidor MCP');
            await fetchServers();
        } finally {
            setSyncingId(null);
        }
    };

    const handleConfirmDelete = async () => {
        if (!serverToDelete) return;
        setDeletingId(serverToDelete.id);
        try {
            const res = await fetch(`${API_URL}/mcp-servers/${serverToDelete.id}`, {
                method: 'DELETE',
                headers: getHeaders(),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || 'Erro ao excluir servidor MCP');
            toast.success('Servidor MCP removido com sucesso!');
            setServerToDelete(null);
            if (editingId === serverToDelete.id) resetForm();
            await fetchServers();
        } catch (err) {
            toast.error(err.message || 'Erro ao excluir servidor MCP');
        } finally {
            setDeletingId(null);
        }
    };

    return (
        <div className="space-y-6">
            <div role="tablist" aria-label="Sub-abas MCP" className="flex flex-wrap items-center gap-2 border-b border-gray-200 dark:border-white/10 pb-3">
                <button
                    type="button"
                    role="tab"
                    aria-selected={activeSubTab === 'servers'}
                    onClick={() => setActiveSubTab('servers')}
                    className={`px-3.5 py-2 text-xs font-bold rounded-xl border transition cursor-pointer ${
                        activeSubTab === 'servers'
                            ? 'bg-indigo-600/20 text-indigo-400 border-indigo-500/40'
                            : 'bg-white/5 text-gray-500 dark:text-gray-400 border-transparent hover:text-gray-200'
                    }`}
                >
                    Servidores MCP
                </button>
                <button
                    type="button"
                    role="tab"
                    aria-selected={activeSubTab === 'presets'}
                    onClick={() => setActiveSubTab('presets')}
                    className={`px-3.5 py-2 text-xs font-bold rounded-xl border transition cursor-pointer ${
                        activeSubTab === 'presets'
                            ? 'bg-indigo-600/20 text-indigo-400 border-indigo-500/40'
                            : 'bg-white/5 text-gray-500 dark:text-gray-400 border-transparent hover:text-gray-200'
                    }`}
                >
                    Presets / Combos de Ações
                </button>
                <button
                    type="button"
                    role="tab"
                    aria-selected={activeSubTab === 'access'}
                    onClick={() => setActiveSubTab('access')}
                    className={`px-3.5 py-2 text-xs font-bold rounded-xl border transition cursor-pointer ${
                        activeSubTab === 'access'
                            ? 'bg-indigo-600/20 text-indigo-400 border-indigo-500/40'
                            : 'bg-white/5 text-gray-500 dark:text-gray-400 border-transparent hover:text-gray-200'
                    }`}
                >
                    Acesso via MCP (ZapVoice como servidor)
                </button>
            </div>

            {activeSubTab === 'access' ? (
                <McpAccessPanel user={user} activeClient={activeClient} />
            ) : activeSubTab === 'presets' ? (
                <McpPresetsSettingsPanel user={user} activeClient={activeClient} />
            ) : (
                <>
                    <div className="bg-blue-500/10 border border-blue-500/20 rounded-2xl p-4">
                <h3 className="text-sm font-bold text-blue-600 dark:text-blue-400 flex items-center gap-2">
                    <FiServer /> Cliente MCP Externo (Streamable HTTP)
                </h3>
                <p className="text-xs text-gray-600 dark:text-gray-300 mt-1">
                    Conecte seus outros projetos (Área de Membros, App Bússola, etc.) via MCP Streamable HTTP.
                    As ferramentas sincronizadas executam direto via HTTP em Webhooks, sem uso de LLM e sem gasto de tokens.
                </p>
            </div>

                    <McpServerForm
                        editingId={editingId}
                        form={form}
                        setForm={setForm}
                        saving={saving}
                        onSubmit={handleSubmit}
                        onCancelEdit={resetForm}
                    />

                    <McpServerList
                        servers={servers}
                        loadingList={loadingList}
                        syncingId={syncingId}
                        expandedToolsId={expandedToolsId}
                        setExpandedToolsId={setExpandedToolsId}
                        onSync={handleSync}
                        onEdit={handleEdit}
                        onRequestDelete={setServerToDelete}
                        serverToDelete={serverToDelete}
                        deletingId={deletingId}
                        onCancelDelete={() => setServerToDelete(null)}
                        onConfirmDelete={handleConfirmDelete}
                    />
                </>
            )}
        </div>
    );
};

export default McpServersTab;
