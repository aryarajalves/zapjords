import { useState, useCallback, useEffect, useRef } from 'react';
import { API_URL, WS_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';
import { toast } from 'react-hot-toast';
import { fetchWebhookHistoryPage, exportWebhookHistoryJson } from './webhookHistoryApi';

export function useWebhookHistory(activeClient, fetchIntegrations) {
  const [webhookHistory, setWebhookHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [isResending, setIsResending] = useState(false);
  const [isSyncing, setIsSyncing] = useState({});
  const [isSyncingAll, setIsSyncingAll] = useState(false);
  const [isRetryingManychat, setIsRetryingManychat] = useState(false);
  const [manychatRetryProgress, setManychatRetryProgress] = useState(null);
  const [selectedHistoryIds, setSelectedHistoryIds] = useState([]);
  const [historyPageSize, setHistoryPageSize] = useState(20);
  const [historyCurrentPage, setHistoryCurrentPage] = useState(1);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [historyTotalPages, setHistoryTotalPages] = useState(1);
  const [historyEventTypes, setHistoryEventTypes] = useState([]);
  const [webhookHistoryStatusFilter, setWebhookHistoryStatusFilter] = useState('');
  const [webhookHistoryMappingFilter, setWebhookHistoryMappingFilter] = useState('');
  const [webhookHistoryDeliveryFilter, setWebhookHistoryDeliveryFilter] = useState('');
  const [webhookHistoryManychatFilter, setWebhookHistoryManychatFilter] = useState('');
  const [webhookHistoryDateFilter, setWebhookHistoryDateFilter] = useState('');
  const [webhookHistoryDateEndFilter, setWebhookHistoryDateEndFilter] = useState('');
  const [selectAllFiltered, setSelectAllFiltered] = useState(false);
  const [stressTestFilter, setStressTestFilter] = useState(false);
  const [webhookHistorySearch, setWebhookHistorySearch] = useState('');
  const [isSavingJson, setIsSavingJson] = useState(false);
  const [syncProgress, setSyncProgress] = useState({ current: 0, total: 0 });

  const currentIntegrationIdRef = useRef(null);
  const filterStateRef = useRef({
    page: 1,
    limit: 20,
    mapping: '',
    delivery: '',
    manychatStatus: '',
    date: '',
    dateTo: '',
    stressTest: false
  });
  filterStateRef.current = {
    page: historyCurrentPage,
    limit: historyPageSize,
    mapping: webhookHistoryMappingFilter,
    delivery: webhookHistoryDeliveryFilter,
    manychatStatus: webhookHistoryManychatFilter,
    date: webhookHistoryDateFilter,
    dateTo: webhookHistoryDateEndFilter,
    stressTest: stressTestFilter
  };

  // Prevenir F5 durante sincronização
  useEffect(() => {
    const handleBeforeUnload = (e) => {
      if (isSyncingAll) {
        e.preventDefault();
        e.returnValue = 'A sincronização está em andamento. Se você sair agora, o processo será interrompido.';
        return e.returnValue;
      }
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  }, [isSyncingAll]);

  const fetchHistory = useCallback(async (integrationId, status = '', search = '', isSilent = false, date = '', extra = {}) => {
    if (!activeClient || !integrationId) return;
    currentIntegrationIdRef.current = integrationId;
    if (!isSilent) setLoadingHistory(true);
    try {
      const f = filterStateRef.current;
      const effDateFrom = date !== undefined && date !== '' ? date : (extra.dateFrom ?? extra.date ?? f.date ?? '');
      const effDateTo = extra.dateTo !== undefined ? extra.dateTo : (f.dateTo ?? '');
      const result = await fetchWebhookHistoryPage({
        clientId: activeClient.id,
        integrationId,
        page: extra.page ?? f.page ?? 1,
        limit: extra.limit ?? f.limit ?? 20,
        status,
        search,
        dateFrom: effDateFrom,
        dateTo: effDateTo,
        mapping: extra.mapping ?? f.mapping ?? '',
        delivery: extra.delivery ?? f.delivery ?? '',
        manychatStatus: extra.manychatStatus ?? f.manychatStatus ?? '',
        stressTest: extra.stressTest ?? f.stressTest ?? false
      });
      if (result) {
        setWebhookHistory(result.items);
        setHistoryTotal(result.total);
        setHistoryTotalPages(result.totalPages);
        setHistoryEventTypes(result.eventTypes);
      }
    } catch (err) {
      console.error(err);
      if (!isSilent) toast.error('Erro ao carregar histórico');
    } finally {
      if (!isSilent) setLoadingHistory(false);
    }
  }, [activeClient]);

  const didMountFilterEffect = useRef(false);
  useEffect(() => {
    if (!didMountFilterEffect.current) {
      didMountFilterEffect.current = true;
      return;
    }
    if (currentIntegrationIdRef.current) {
      setSelectAllFiltered(false);
      fetchHistory(
        currentIntegrationIdRef.current,
        webhookHistoryStatusFilter,
        webhookHistorySearch,
        false,
        webhookHistoryDateFilter
      );
    }
  }, [
    historyCurrentPage,
    historyPageSize,
    webhookHistoryStatusFilter,
    webhookHistoryMappingFilter,
    webhookHistoryDeliveryFilter,
    webhookHistoryManychatFilter,
    webhookHistoryDateFilter,
    webhookHistoryDateEndFilter,
    stressTestFilter,
    fetchHistory
  ]);


  const handleResendWebhook = async (historyId) => {
    setIsResending(true);
    const loadingToast = toast.loading('Preparando reenvio...');
    try {
      const res = await fetchWithAuth(`${API_URL}/webhook-integrations/history/${historyId}/resend`, { method: 'POST' }, activeClient.id);
      if (res.ok) {
        toast.success('Webhook reenviado com sucesso!', { 
          id: loadingToast,
          icon: '🚀',
          duration: 4000 
        });
        return true;
      } else {
        const data = await res.json().catch(() => ({}));
        toast.error(data.detail || 'Falha ao reenviar webhook', { id: loadingToast });
      }
    } catch (err) {
      console.error(err);
      toast.error('Erro de conexão ao tentar reenviar', { id: loadingToast });
    } finally {
      setIsResending(false);
    }
    return false;
  };

  const handleSyncHistory = async (historyId) => {
    setIsSyncing(prev => ({ ...prev, [historyId]: true }));
    const loadingToast = toast.loading('Sincronizando dados...');
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 30000);
    try {
      const res = await fetchWithAuth(
        `${API_URL}/webhook-integrations/history/${historyId}/sync`,
        { method: 'POST', signal: controller.signal },
        activeClient.id
      );
      if (res.ok) {
        toast.success('Dados sincronizados!', { 
          id: loadingToast,
          icon: '🔄',
          duration: 4000 
        });
        const updated = await res.json();
        setWebhookHistory(prev => prev.map(item => item.id === historyId ? updated : item));
      } else {
        const data = await res.json().catch(() => ({}));
        toast.error(data.detail || 'Falha ao sincronizar dados', { id: loadingToast });
      }
    } catch (err) {
      console.error(err);
      const msg = err?.name === 'AbortError'
        ? 'Tempo limite excedido ao sincronizar dados. Tente novamente.'
        : 'Erro de conexão ao sincronizar';
      toast.error(msg, { id: loadingToast });
    } finally {
      clearTimeout(timeoutId);
      setIsSyncing(prev => ({ ...prev, [historyId]: false }));
    }
  };

  const handleSyncAllHistory = async (integrationId) => {
    setIsSyncingAll(true);
    const loadingToast = toast.loading('Iniciando sincronização global...');
    try {
      const res = await fetchWithAuth(`${API_URL}/webhook-integrations/${integrationId}/history/sync-all`, { method: 'POST' }, activeClient.id);
      if (res.ok) {
        toast.success('Sincronização global iniciada!', { 
          id: loadingToast,
          icon: '🌐',
          duration: 4000 
        });
        fetchHistory(integrationId, webhookHistoryStatusFilter, webhookHistorySearch, true);
      } else {
        const data = await res.json().catch(() => ({}));
        toast.error(data.detail || 'Falha ao iniciar sincronização global', { id: loadingToast });
      }
    } catch (err) {
      console.error(err);
      toast.error('Erro de conexão ao sincronizar todos', { id: loadingToast });
    } finally {
      setIsSyncingAll(false);
    }
  };

  const handleRetryManychat = async (integrationId, historyIds = [], options = {}) => {
    if (!activeClient || !integrationId) return;
    setIsRetryingManychat(true);
    const useAllFiltered = Boolean(options?.allFiltered || selectAllFiltered);
    const hasSelection = !useAllFiltered && Array.isArray(historyIds) && historyIds.length > 0;
    const activeFiltersPayload = {
      apply_filters: true,
      status: webhookHistoryStatusFilter || undefined,
      search: webhookHistorySearch || undefined,
      mapping: webhookHistoryMappingFilter || undefined,
      manychat_status: webhookHistoryManychatFilter || undefined,
      date_from: webhookHistoryDateFilter || undefined,
      date_to: webhookHistoryDateEndFilter || undefined,
      stress_test: stressTestFilter ? 'only' : undefined,
    };
    const hasAnyFilter = Boolean(
      webhookHistoryStatusFilter ||
      webhookHistorySearch ||
      webhookHistoryMappingFilter ||
      webhookHistoryManychatFilter ||
      webhookHistoryDateFilter ||
      webhookHistoryDateEndFilter ||
      stressTestFilter
    );
    const loadingToast = toast.loading(
      useAllFiltered
        ? `Re-tentando ManyChat para todos os ${historyTotal} contato(s) filtrados...`
        : hasSelection
          ? `Re-tentando ManyChat para ${historyIds.length} contato(s) selecionado(s)...`
          : hasAnyFilter
            ? 'Buscando contatos filtrados para re-tentativa no ManyChat...'
            : 'Buscando contatos com falha no ManyChat...'
    );
    try {
      const payload = hasSelection
        ? { history_ids: historyIds }
        : (useAllFiltered || hasAnyFilter)
          ? activeFiltersPayload
          : {};
      const res = await fetchWithAuth(
        `${API_URL}/webhook-integrations/${integrationId}/history/retry-manychat`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        },
        activeClient.id
      );
      if (res.ok) {
        const data = await res.json().catch(() => ({}));
        setSelectAllFiltered(false);
        if (data.status === 'empty' || !data.queued_count) {
          toast(data.message || 'Nenhum contato com falha no ManyChat encontrado.', {
            id: loadingToast,
            icon: 'ℹ️',
            duration: 4000,
          });
        } else {
          setManychatRetryProgress({
            integration_id: String(integrationId),
            status: 'running',
            total: data.queued_count,
            processed: 0,
            remaining: data.queued_count,
            success: 0,
            failed: 0,
          });
          toast.success(
            `Re-tentativa do ManyChat iniciada para ${data.queued_count} contato(s)!`,
            { id: loadingToast, icon: '⚡', duration: 4500 }
          );
          fetchHistory(integrationId, webhookHistoryStatusFilter, webhookHistorySearch, true);
        }
      } else {
        const data = await res.json().catch(() => ({}));
        toast.error(data.detail || 'Falha ao re-tentar integração ManyChat', { id: loadingToast });
      }
    } catch (err) {
      console.error(err);
      toast.error('Erro de conexão ao re-tentar ManyChat', { id: loadingToast });
    } finally {
      setIsRetryingManychat(false);
    }
  };

  const handleExportHistory = (integration) => {
    if (!exportWebhookHistoryJson(webhookHistory, integration)) {
      toast.error("Não há dados para exportar");
    }
  };

  const handleImportHistory = async (file, integrationId) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async (e) => {
      try {
        const json = JSON.parse(e.target.result);
        const res = await fetchWithAuth(`${API_URL}/webhook-integrations/${integrationId}/history/import`, {
          method: 'POST',
          body: JSON.stringify(json)
        }, activeClient.id);
        if (res.ok) {
          toast.success('Histórico importado com sucesso');
          fetchHistory(integrationId);
        }
      } catch (err) {
        toast.error('Erro ao importar arquivo JSON');
      }
    };
    reader.readAsText(file);
  };

  const handleBulkResendHistory = async (integrationId, ids) => {
    const loadingToast = toast.loading('Iniciando reenvio em massa...');
    try {
      const res = await fetchWithAuth(`${API_URL}/webhook-integrations/history/bulk-resend`, {
        method: 'POST',
        body: JSON.stringify(ids)
      }, activeClient.id);

      if (res.ok) {
        toast.success('Reenvio em massa iniciado!', { 
          id: loadingToast,
          icon: '📤',
          duration: 4000 
        });
        setSelectedHistoryIds([]); // Limpa seleção após iniciar
        return true;
      } else {
        const data = await res.json().catch(() => ({}));
        toast.error(data.detail || 'Erro ao iniciar reenvio em massa', { id: loadingToast });
      }
    } catch (err) {
      console.error(err);
      toast.error('Erro de conexão ao tentar reenviar', { id: loadingToast });
    }
    return false;
  };

  const handleDeleteHistory = async (integrationId, type, id = null, ids = []) => {
    try {
      let url = `${API_URL}/webhook-integrations/${integrationId}/history`;
      let method = 'DELETE';
      if (type === 'single') {
        url += `/${id}`;
      } else if (type === 'bulk') {
        url += `/bulk-delete`;
        method = 'POST';
      } else if (type === 'clear') {
        url += `/clear`;
      }

      const res = await fetchWithAuth(url, {
        method,
        body: type === 'bulk' ? JSON.stringify({ ids }) : undefined
      }, activeClient.id);

      if (res.ok) {
        toast.success('Registros removidos');
        if (type === 'bulk') setSelectedHistoryIds([]);
        fetchHistory(integrationId, webhookHistoryStatusFilter, webhookHistorySearch);
        if (fetchIntegrations) fetchIntegrations(true);
      }
    } catch (err) {
      console.error(err);
      toast.error('Erro ao remover registros');
    }
  };

  const handleSaveJson = async (historyId, jsonData, integrationId) => {
    try {
      const parsed = JSON.parse(jsonData);
      setIsSavingJson(true);
      const res = await fetchWithAuth(`${API_URL}/webhook-integrations/history/${historyId}`, {
        method: 'PUT',
        body: JSON.stringify(parsed)
      }, activeClient.id);

      if (res.ok) {
        toast.success('Payload atualizado!');
        fetchHistory(integrationId, webhookHistoryStatusFilter, webhookHistorySearch, true);
        return true;
      }
    } catch (e) {
      toast.error("JSON Inválido!");
    } finally {
      setIsSavingJson(false);
    }
    return false;
  };

  const handleUpdateCustomFieldsMapping = async (integrationId, newMapping) => {
    const loadingToast = toast.loading('Salvando mapeamento de campos...');
    try {
      const res = await fetchWithAuth(
        `${API_URL}/webhook-integrations/${integrationId}/custom-fields-mapping`,
        {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(newMapping)
        },
        activeClient.id
      );
      if (res.ok) {
        toast.success('Mapeamento salvo com sucesso!', { id: loadingToast });
        if (fetchIntegrations) fetchIntegrations(true);
        return true;
      } else {
        const data = await res.json().catch(() => ({}));
        toast.error(data.detail || 'Falha ao salvar mapeamento', { id: loadingToast });
        return false;
      }
    } catch (err) {
      console.error(err);
      toast.error('Erro de conexão ao salvar mapeamento', { id: loadingToast });
      return false;
    }
  };

  return {
    webhookHistory,
    setWebhookHistory,
    loadingHistory,
    isResending,
    isSyncing,
    isSyncingAll,
    selectedHistoryIds,
    setSelectedHistoryIds,
    historyPageSize,
    setHistoryPageSize,
    historyCurrentPage,
    setHistoryCurrentPage,
    historyPagination: {
      total: historyTotal,
      totalPages: historyTotalPages,
      eventTypes: historyEventTypes,
      deliveryFilter: webhookHistoryDeliveryFilter,
      setDeliveryFilter: setWebhookHistoryDeliveryFilter,
      manychatFilter: webhookHistoryManychatFilter,
      setManychatFilter: setWebhookHistoryManychatFilter,
      dateFilter: webhookHistoryDateFilter,
      setDateFilter: setWebhookHistoryDateFilter,
      dateEndFilter: webhookHistoryDateEndFilter,
      setDateEndFilter: setWebhookHistoryDateEndFilter,
      selectAllFiltered,
      setSelectAllFiltered,
      stressTestFilter,
      setStressTestFilter,
      isRetryingManychat,
      handleRetryManychat,
      manychatRetryProgress,
      setManychatRetryProgress
    },
    webhookHistoryStatusFilter,
    setWebhookHistoryStatusFilter,
    webhookHistoryMappingFilter,
    setWebhookHistoryMappingFilter,
    webhookHistorySearch,
    setWebhookHistorySearch,
    isSavingJson,
    syncProgress,
    manychatRetryProgress,
    setManychatRetryProgress,
    fetchHistory,
    handleResendWebhook,
    handleSyncHistory,
    handleSyncAllHistory,
    handleBulkResendHistory,
    handleExportHistory,
    handleImportHistory,
    handleDeleteHistory,
    handleSaveJson,
    handleUpdateCustomFieldsMapping
  };
}
