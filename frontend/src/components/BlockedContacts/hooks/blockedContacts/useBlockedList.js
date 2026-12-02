import { useState, useEffect, useCallback } from 'react';
import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';
import { toast } from 'react-hot-toast';

/**
 * Hook para listagem, paginação server-side, filtros, seleção e exclusão de contatos bloqueados/em repouso.
 */
export function useBlockedList({ activeClient }) {
    const [contacts, setContacts] = useState([]);
    const [total, setTotal] = useState(0);
    const [totalPages, setTotalPages] = useState(1);
    const [availableReasons, setAvailableReasons] = useState([]);
    const [loading, setLoading] = useState(true);
    const [searchTerm, setSearchTerm] = useState('');
    const [debouncedSearch, setDebouncedSearch] = useState('');
    const [reasonFilter, setReasonFilter] = useState('');
    const [selectedIds, setSelectedIds] = useState(new Set());
    const [listTab, setListTab] = useState('permanent'); // 'permanent' | 'resting'
    const [currentPage, setCurrentPage] = useState(1);
    const [itemsPerPage, setItemsPerPage] = useState(50);

    const activeClientId = activeClient?.id;

    useEffect(() => {
        const timer = setTimeout(() => {
            setDebouncedSearch(searchTerm);
        }, 300);
        return () => clearTimeout(timer);
    }, [searchTerm]);

    const fetchBlockedContacts = useCallback(async () => {
        if (!activeClientId) return;
        setLoading(true);
        try {
            const baseEndpoint = listTab === 'resting' ? `${API_URL}/resting/` : `${API_URL}/blocked/`;
            const params = new URLSearchParams({
                page: String(currentPage),
                limit: String(Math.min(100, Math.max(1, Number(itemsPerPage) || 50))),
            });
            if (debouncedSearch.trim()) params.append('search', debouncedSearch.trim());
            if (reasonFilter.trim()) params.append('reason', reasonFilter.trim());

            const res = await fetchWithAuth(`${baseEndpoint}?${params.toString()}`, {}, activeClientId);
            if (res && res.ok) {
                const data = await res.json();
                const items = Array.isArray(data) ? data : (Array.isArray(data?.items) ? data.items : []);
                setContacts(items);
                setTotal(typeof data?.total === 'number' ? data.total : items.length);
                setTotalPages(typeof data?.total_pages === 'number' ? Math.max(1, data.total_pages) : 1);
                setAvailableReasons(Array.isArray(data?.reasons) ? data.reasons : []);
                setSelectedIds(new Set());
            }
        } catch (err) {
            console.error("Erro ao buscar bloqueados:", err);
            toast.error("Erro ao carregar lista");
        } finally {
            setLoading(false);
        }
    }, [activeClientId, listTab, currentPage, itemsPerPage, debouncedSearch, reasonFilter]);

    useEffect(() => {
        fetchBlockedContacts();
    }, [fetchBlockedContacts]);

    useEffect(() => {
        setCurrentPage(1);
    }, [searchTerm, reasonFilter, listTab, itemsPerPage]);

    const performUnblock = async (id) => {
        try {
            const endpoint = listTab === 'resting' ? `${API_URL}/resting/${id}` : `${API_URL}/blocked/${id}`;
            const res = await fetchWithAuth(endpoint, { method: 'DELETE' }, activeClient?.id);
            if (res && res.ok) {
                setContacts(prev => prev.filter(c => c.id !== id));
                setTotal(prev => Math.max(0, prev - 1));
                setSelectedIds(prev => {
                    const newSet = new Set(prev);
                    newSet.delete(id);
                    return newSet;
                });
                return true;
            }
        } catch (err) {
            console.error(err);
        }
        return false;
    };

    const handleBulkDelete = async ({ setImporting, setImportLabel, setImportProgress } = {}) => {
        if (selectedIds.size === 0) return;
        if (setImporting) setImporting(true);
        if (setImportLabel) setImportLabel('Excluindo Contatos');
        if (setImportProgress) setImportProgress({ current: 0, total: selectedIds.size });

        const idsToDelete = Array.from(selectedIds);
        try {
            const endpoint = listTab === 'resting' ? `${API_URL}/resting/unrest_bulk` : `${API_URL}/blocked/unblock_bulk`;
            const res = await fetchWithAuth(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ ids: idsToDelete })
            }, activeClient?.id);

            if (res && res.ok) {
                const result = await res.json();
                toast.success(`${result.deleted_count || 0} contatos removidos.`);
                fetchBlockedContacts();
            } else {
                toast.error("Erro ao realizar exclusão em massa.");
            }
        } catch (err) {
            toast.error("Falha de conexão.");
        } finally {
            if (setImporting) setImporting(false);
        }
    };

    const filteredContacts = contacts;
    const paginatedContacts = contacts;

    const exportBlockedContacts = async () => {
        if (total === 0 && contacts.length === 0) {
            toast.error("Nenhum contato bloqueado para exportar.");
            return;
        }

        const baseEndpoint = listTab === 'resting' ? `${API_URL}/resting/` : `${API_URL}/blocked/`;
        const allToExport = [];
        const maxPages = 100;
        try {
            for (let p = 1; p <= maxPages; p++) {
                const params = new URLSearchParams({ page: String(p), limit: '100' });
                if (debouncedSearch.trim()) params.append('search', debouncedSearch.trim());
                if (reasonFilter.trim()) params.append('reason', reasonFilter.trim());
                const res = await fetchWithAuth(`${baseEndpoint}?${params.toString()}`, {}, activeClientId);
                if (!res || !res.ok) break;
                const data = await res.json();
                const batch = Array.isArray(data) ? data : (data?.items || []);
                allToExport.push(...batch);
                const totalAvailable = typeof data?.total === 'number' ? data.total : allToExport.length;
                if (batch.length < 100 || allToExport.length >= totalAvailable) break;
            }
        } catch (err) {
            console.error("Erro ao exportar contatos:", err);
        }

        const listToExport = allToExport.length > 0 ? allToExport : contacts;
        if (listToExport.length === 0) {
            toast.error("Nenhum contato bloqueado para exportar.");
            return;
        }

        const headers = ["Canal", "Telefone", "E-mail", "Nome", "Motivo", "Data/Hora"];
        const rows = listToExport.map(c => [
            c.email && !c.phone ? "E-mail" : (c.phone && !c.email ? "WhatsApp" : "WhatsApp/E-mail"),
            c.phone || "",
            c.email || "",
            c.name || "",
            c.reason || "",
            c.created_at ? new Date(c.created_at).toLocaleString('pt-BR') : ""
        ]);

        const csvContent = [
            headers.join(";"),
            ...rows.map(r => r.map(val => `"${String(val).replace(/"/g, '""')}"`).join(";"))
        ].join("\n");

        const blob = new Blob(["\uFEFF" + csvContent], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.setAttribute("href", url);
        link.setAttribute("download", `contatos_bloqueados_${new Date().toISOString().slice(0, 10)}.csv`);
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        toast.success("Lista de contatos bloqueados exportada com sucesso!");
    };

    const toggleSelectAll = (checked) => {
        if (checked) {
            const visibleIds = paginatedContacts.map(c => c.id);
            const newSet = new Set(selectedIds);
            visibleIds.forEach(id => newSet.add(id));
            setSelectedIds(newSet);
        } else {
            const visibleIds = paginatedContacts.map(c => c.id);
            const newSet = new Set(selectedIds);
            visibleIds.forEach(id => newSet.delete(id));
            setSelectedIds(newSet);
        }
    };

    const selectAllFiltered = () => {
        const allIds = paginatedContacts.map(c => c.id);
        setSelectedIds(new Set(allIds));
    };

    const clearSelection = () => setSelectedIds(new Set());

    const isAllFilteredSelected = paginatedContacts.length > 0 && paginatedContacts.every(c => selectedIds.has(c.id));

    const toggleSelectRow = (id) => {
        const newSet = new Set(selectedIds);
        if (newSet.has(id)) newSet.delete(id);
        else newSet.add(id);
        setSelectedIds(newSet);
    };

    return {
        contacts,
        setContacts,
        total,
        availableReasons,
        loading,
        setLoading,
        searchTerm,
        setSearchTerm,
        reasonFilter,
        setReasonFilter,
        selectedIds,
        setSelectedIds,
        listTab,
        setListTab,
        currentPage,
        setCurrentPage,
        itemsPerPage,
        setItemsPerPage,
        fetchBlockedContacts,
        performUnblock,
        handleBulkDelete,
        filteredContacts,
        paginatedContacts,
        totalPages,
        exportBlockedContacts,
        toggleSelectAll,
        selectAllFiltered,
        clearSelection,
        isAllFilteredSelected,
        toggleSelectRow
    };
}
