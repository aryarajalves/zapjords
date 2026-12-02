import { useState, useEffect, useRef, useCallback } from 'react';
import toast from 'react-hot-toast';
import { API_URL, WS_URL } from '../../../config';
import { useClient } from '../../../contexts/ClientContext';
import { isTokenExpired, handleSessionExpired } from '../../../utils/tokenUtils';

export function useEmailHistory() {
  const { activeClient } = useClient();
  const [history, setHistory] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalUnfiltered, setTotalUnfiltered] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(false);
  const [pageSize, setPageSize] = useState(20);
  const [currentPage, setCurrentPage] = useState(1);

  // State para confirmação de deleção
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  // --- Filtros ---
  const [filterSearch, setFilterSearch] = useState('');   // por nome de campanha / assunto
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [filterStatus, setFilterStatus] = useState('');   // '' = todos
  const [filterDateFrom, setFilterDateFrom] = useState('');
  const [filterDateTo, setFilterDateTo] = useState('');

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(filterSearch);
      setCurrentPage(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [filterSearch]);

  const getHeaders = useCallback(() => {
    const token = localStorage.getItem('token');
    return {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      'X-Client-ID': activeClient?.id ? String(activeClient.id) : ''
    };
  }, [activeClient?.id]);

  const fetchHistory = useCallback(async () => {
    if (!activeClient) return;
    try {
      setLoading(true);
      const params = new URLSearchParams({
        page: String(currentPage),
        limit: String(pageSize)
      });
      if (debouncedSearch.trim()) params.append('search', debouncedSearch.trim());
      if (filterStatus) params.append('status', filterStatus);
      if (filterDateFrom) params.append('date_from', filterDateFrom);
      if (filterDateTo) params.append('date_to', filterDateTo);

      const res = await fetch(`${API_URL}/email/history?${params.toString()}`, { headers: getHeaders() });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          setHistory(data);
          setTotal(data.length);
          setTotalUnfiltered(data.length);
          setTotalPages(1);
        } else {
          const items = data.items || [];
          setHistory(items);
          setTotal(data.total ?? items.length);
          setTotalUnfiltered(data.total_unfiltered ?? data.total ?? items.length);
          setTotalPages(data.total_pages || 1);
        }
      }
    } catch (err) {
      console.error("Erro ao carregar histórico de e-mails:", err);
    } finally {
      setLoading(false);
    }
  }, [activeClient, currentPage, pageSize, debouncedSearch, filterStatus, filterDateFrom, filterDateTo, getHeaders]);

  const fetchHistoryRef = useRef(fetchHistory);
  fetchHistoryRef.current = fetchHistory;

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  // WebSocket Realtime Sync
  useEffect(() => {
    if (!activeClient) return;

    let ws = null;
    try {
      const token = localStorage.getItem('token');
      if (isTokenExpired(token)) {
        handleSessionExpired();
        return;
      }
      const wsUrl = `${WS_URL}/ws?token=${token}`;

      ws = new WebSocket(wsUrl);

      ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          if (message.type === 'email_dispatch_updated' && message.data) {
            const data = message.data;
            if (activeClient?.id && data.client_id && String(data.client_id) !== String(activeClient.id)) {
              return;
            }

            setHistory(prevHistory => {
              const exists = prevHistory.some(item => item.id === data.dispatch_id);
              if (exists) {
                return prevHistory.map(item => {
                  if (item.id === data.dispatch_id) {
                    return {
                      ...item,
                      status: data.status,
                      total_sent: data.total_sent !== undefined ? data.total_sent : item.total_sent,
                      total_failed: data.total_failed !== undefined ? data.total_failed : item.total_failed,
                      failure_reason: data.failure_reason || item.failure_reason
                    };
                  }
                  return item;
                });
              } else {
                fetchHistoryRef.current();
                return prevHistory;
              }
            });
          }
        } catch (e) {
          console.error("Erro ao processar evento WS no histórico de e-mails:", e);
        }
      };
    } catch (err) {
      console.error("Erro ao conectar no WebSocket do histórico de e-mails:", err);
    }

    return () => {
      if (ws) ws.close();
    };
  }, [activeClient]);

  const handleDeleteDispatch = async () => {
    if (!deleteTarget) return;
    try {
      setDeleting(true);
      const res = await fetch(`${API_URL}/email/history/${deleteTarget.id}`, {
        method: 'DELETE',
        headers: getHeaders()
      });

      if (res.ok) {
        toast.success("Registro de disparo deletado com sucesso!");
        setHistory(prev => prev.filter(item => item.id !== deleteTarget.id));
        setTotal(prev => Math.max(0, prev - 1));
        setTotalUnfiltered(prev => Math.max(0, prev - 1));
        fetchHistoryRef.current();
      } else {
        const errData = await res.json().catch(() => ({}));
        toast.error(errData.detail || "Erro ao deletar registro.");
      }
    } catch (err) {
      console.error("Erro ao excluir disparo:", err);
      toast.error("Falha ao comunicar com o servidor.");
    } finally {
      setDeleting(false);
      setDeleteTarget(null);
    }
  };

  const hasFilters = Boolean(filterSearch || filterStatus || filterDateFrom || filterDateTo);

  const clearFilters = () => {
    setFilterSearch('');
    setDebouncedSearch('');
    setFilterStatus('');
    setFilterDateFrom('');
    setFilterDateTo('');
    setCurrentPage(1);
  };

  // Resetar para página 1 quando filtros não-debounced mudarem
  useEffect(() => {
    setCurrentPage(1);
  }, [filterStatus, filterDateFrom, filterDateTo]);

  const startIndex = total > 0 ? (currentPage - 1) * pageSize : 0;
  const endIndex = Math.min(startIndex + history.length, total);

  return {
    history,
    total,
    totalUnfiltered,
    loading,
    fetchHistory,
    pageSize,
    setPageSize,
    currentPage,
    setCurrentPage,
    deleteTarget,
    setDeleteTarget,
    deleting,
    handleDeleteDispatch,
    filterSearch,
    setFilterSearch,
    filterStatus,
    setFilterStatus,
    filterDateFrom,
    setFilterDateFrom,
    filterDateTo,
    setFilterDateTo,
    filteredHistory: history,
    hasFilters,
    clearFilters,
    totalPages,
    startIndex,
    endIndex,
    currentHistory: history
  };
}
