import React, { useState, useEffect, useCallback } from 'react';
import { useAuth, fetchWithAuth } from '../../AuthContext';
import { useClient } from '../../contexts/ClientContext';
import { API_URL } from '../../config';
import { toast } from 'react-hot-toast';
import { 
    FiZap, FiUser, FiPhone, FiAlertCircle, 
    FiTrash2, FiClock, FiCheckCircle, FiSearch, 
    FiMessageSquare, FiExternalLink, FiX 
} from 'react-icons/fi';
import ConfirmModal from '../../components/ConfirmModal';
import HotLeadsPagination from './HotLeadsPagination';
import HotLeadCard from './HotLeadCard';
import { useHotLeadsWebSocket } from './useHotLeadsWebSocket';

export default function HotLeads() {
    const { user } = useAuth();
    const { activeClient } = useClient();

    const [leads, setLeads] = useState([]);
    const [sellers, setSellers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [search, setSearch] = useState('');
    const [debouncedSearch, setDebouncedSearch] = useState('');
    const [priorityFilter, setPriorityFilter] = useState('all');
    const [page, setPage] = useState(1);
    const [total, setTotal] = useState(0);
    const [totalPages, setTotalPages] = useState(1);
    const limit = 18;

    // Estado do Modal de Confirmação de Exclusão (usando ConfirmModal global)
    const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
    const [leadToDelete, setLeadToDelete] = useState(null);
    const [isDeleting, setIsDeleting] = useState(false);

    useEffect(() => {
        const timer = setTimeout(() => {
            setDebouncedSearch(search);
        }, 300);
        return () => clearTimeout(timer);
    }, [search]);

    useEffect(() => {
        setPage(1);
    }, [debouncedSearch, priorityFilter, activeClient?.id]);

    // Carrega vendedores apenas quando cliente/perfil muda
    useEffect(() => {
        const fetchSellers = async () => {
            if (!activeClient || !user || user.role === 'vendedor') return;
            try {
                const sellersRes = await fetchWithAuth(`${API_URL}/hot-leads/sellers`, {
                    headers: { 'X-Client-ID': activeClient.id }
                });
                if (sellersRes.ok) {
                    const data = await sellersRes.json();
                    setSellers(data || []);
                }
            } catch (err) {
                console.error(err);
            }
        };
        fetchSellers();
    }, [activeClient, user?.role]);

    // Carrega leads quentes paginados da API
    const fetchData = useCallback(async () => {
        if (!activeClient) return;
        setLoading(true);
        try {
            const params = new URLSearchParams({
                page: String(page),
                limit: String(limit),
            });
            if (debouncedSearch.trim()) params.append('search', debouncedSearch.trim());
            if (priorityFilter && priorityFilter !== 'all') params.append('priority', priorityFilter);

            const leadsRes = await fetchWithAuth(`${API_URL}/hot-leads?${params.toString()}`, {
                headers: { 'X-Client-ID': activeClient.id }
            });
            if (leadsRes.ok) {
                const data = await leadsRes.json();
                setLeads(data.items || []);
                setTotal(typeof data.total === 'number' ? data.total : (data.items || []).length);
                setTotalPages(typeof data.total_pages === 'number' ? Math.max(1, data.total_pages) : 1);
            } else {
                toast.error("Erro ao carregar leads quentes.");
            }
        } catch (err) {
            console.error(err);
            toast.error("Erro de conexão ao carregar dados.");
        } finally {
            setLoading(false);
        }
    }, [activeClient, page, limit, debouncedSearch, priorityFilter]);

    useEffect(() => {
        fetchData();
    }, [fetchData]);

    // Tempo real: recarrega a lista quando um lead do cliente é criado, alterado ou removido
    useHotLeadsWebSocket({
        clientId: activeClient?.id,
        onChange: (eventName, data) => {
            if (eventName === 'new_hot_lead') {
                toast(`🔥 Novo lead quente: ${data.contact_name || data.contact_phone || ''}`);
            }
            fetchData();
        },
    });

    // Trata atribuição de vendedor
    const handleAssignSeller = async (leadId, sellerId) => {
        try {
            const res = await fetchWithAuth(`${API_URL}/hot-leads/${leadId}`, {
                method: 'PUT',
                headers: { 
                    'Content-Type': 'application/json',
                    'X-Client-ID': activeClient.id 
                },
                body: jsonStringify({ assigned_user_id: sellerId || null })
            });
            if (res.ok) {
                toast.success("Vendedor atribuído com sucesso!");
                fetchData();
            } else {
                const err = await res.json();
                toast.error(err.detail || "Erro ao atribuir vendedor.");
            }
        } catch {
            toast.error("Erro de conexão ao atribuir vendedor.");
        }
    };

    // Helper para contornar problemas de stringify
    const jsonStringify = (obj) => {
        return JSON.stringify(obj);
    };

    // Trata mudança de prioridade
    const handleChangePriority = async (leadId, priority) => {
        try {
            const res = await fetchWithAuth(`${API_URL}/hot-leads/${leadId}`, {
                method: 'PUT',
                headers: { 
                    'Content-Type': 'application/json',
                    'X-Client-ID': activeClient.id 
                },
                body: jsonStringify({ priority })
            });
            if (res.ok) {
                toast.success("Prioridade atualizada!");
                fetchData();
            } else {
                const err = await res.json();
                toast.error(err.detail || "Erro ao atualizar prioridade.");
            }
        } catch {
            toast.error("Erro de conexão ao atualizar prioridade.");
        }
    };

    // Deleta o Lead Quente
    const handleDelete = async () => {
        if (!leadToDelete) return;
        setIsDeleting(true);
        try {
            const res = await fetchWithAuth(`${API_URL}/hot-leads/${leadToDelete.id}`, {
                method: 'DELETE',
                headers: { 'X-Client-ID': activeClient.id }
            });
            if (res.ok) {
                toast.success("Lead quente removido da fila!");
                setIsDeleteModalOpen(false);
                setLeadToDelete(null);
                fetchData();
            } else {
                const err = await res.json();
                toast.error(err.detail || "Erro ao remover lead.");
            }
        } catch {
            toast.error("Erro de conexão ao remover lead.");
        } finally {
            setIsDeleting(false);
        }
    };

    // Dados já filtrados e paginados no backend
    const filteredLeads = leads;

    return (
        <div className="p-8 max-w-7xl mx-auto animate-in fade-in duration-500">
            {/* Header */}
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8">
                <div>
                    <h1 className="text-3xl font-bold text-gray-900 dark:text-white flex items-center gap-3">
                        <div className="p-2 bg-orange-600 rounded-xl shadow-lg shadow-orange-500/20">
                            <FiZap className="text-white" />
                        </div>
                        Leads Quentes
                    </h1>
                    <p className="text-gray-500 dark:text-gray-400 mt-2">
                        Distribuição em tempo real e atendimento focado para acelerar contatos de alta conversão.
                    </p>
                </div>
            </div>

            {/* Filtros */}
            <div className="bg-white dark:bg-gray-800 p-6 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-700 flex flex-wrap gap-4 items-center justify-between mb-8">
                <div className="flex-1 min-w-[280px] relative">
                    <FiSearch className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
                    <input
                        type="text"
                        placeholder="Buscar por nome, número ou categoria..."
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        className="w-full pl-10 pr-4 py-2 text-sm border border-gray-200 dark:border-gray-700 rounded-xl bg-gray-50/50 dark:bg-gray-900/50 text-gray-900 dark:text-gray-100 placeholder-gray-400 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all"
                    />
                </div>

                <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-gray-400 uppercase tracking-wider">Prioridade:</span>
                    <div className="flex bg-gray-100 dark:bg-gray-900 p-1 rounded-xl">
                        {['all', 'Alta', 'Média', 'Baixa'].map((p) => (
                            <button
                                key={p}
                                onClick={() => setPriorityFilter(p)}
                                className={`px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all ${
                                    priorityFilter === p
                                        ? 'bg-white dark:bg-gray-800 text-gray-900 dark:text-white shadow-sm'
                                        : 'text-gray-500 hover:text-gray-700 dark:hover:text-gray-300'
                                }`}
                            >
                                {p === 'all' ? 'Todas' : p}
                            </button>
                        ))}
                    </div>
                </div>
            </div>

            {/* Lista de Cards */}
            {loading ? (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                    {Array(3).fill(0).map((_, i) => (
                        <div key={i} className="h-60 bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 animate-pulse" />
                    ))}
                </div>
            ) : filteredLeads.length === 0 ? (
                <div className="text-center py-20 bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700">
                    <FiCheckCircle size={48} className="mx-auto text-gray-300 dark:text-gray-600 mb-4" />
                    <h3 className="text-lg font-bold text-gray-800 dark:text-white">Fila limpa!</h3>
                    <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">Nenhum lead quente aguardando atendimento.</p>
                </div>
            ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                    {filteredLeads.map((lead) => (
                        <HotLeadCard
                            key={lead.id}
                            lead={lead}
                            user={user}
                            sellers={sellers}
                            onAssignSeller={handleAssignSeller}
                            onRequestDelete={(selected) => {
                                setLeadToDelete(selected);
                                setIsDeleteModalOpen(true);
                            }}
                        />
                    ))}
                </div>
            )}

            <HotLeadsPagination
                page={page}
                totalPages={totalPages}
                total={total}
                limit={limit}
                visibleCount={filteredLeads.length}
                onPageChange={setPage}
            />

            {/* Modal de Confirmação de Exclusão usando ConfirmModal global */}
            <ConfirmModal
                isOpen={isDeleteModalOpen}
                onClose={() => {
                    setIsDeleteModalOpen(false);
                    setLeadToDelete(null);
                }}
                onConfirm={handleDelete}
                title="Excluir Lead Quente?"
                message="Esta ação removerá permanentemente o contato da fila de leads quentes. Esta ação não poderá ser desfeita."
                confirmText={isDeleting ? 'Excluindo...' : 'Sim, Excluir'}
                cancelText="Cancelar"
                isDangerous={true}
            />
        </div>
    );
}
