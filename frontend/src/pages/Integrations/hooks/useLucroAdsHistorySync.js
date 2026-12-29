import { useState, useEffect, useRef, useCallback } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';
import { useClient } from '../../../contexts/ClientContext';

export function useLucroAdsHistorySync(integrationId, isOpen) {
  const { activeClient } = useClient();
  const [isSyncingLucroAds, setIsSyncingLucroAds] = useState(false);
  const [lucroAdsSyncProgress, setLucroAdsSyncProgress] = useState(null);
  const pollTimerRef = useRef(null);

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  const fetchStatus = useCallback(async (targetId, notifyOnDone = false) => {
    if (!activeClient?.id || !targetId) return null;
    try {
      const res = await fetchWithAuth(
        `${API_URL}/webhook-integrations/${targetId}/history/sync-lucroads/status`,
        {},
        activeClient.id
      );
      if (!res.ok) return null;
      const data = await res.json().catch(() => null);
      if (!data || data.status === 'idle') return null;

      setLucroAdsSyncProgress(data);
      const running = data.status === 'running' || data.status === 'queued';
      setIsSyncingLucroAds(running);

      if (!running) {
        stopPolling();
        if (notifyOnDone) {
          if (data.status === 'failed') {
            toast.error(`Erro na fila do LucroAds: ${data.last_error || 'falha inesperada'}`);
          } else if (data.sent > 0) {
            const extra = data.skipped > 0 ? ` (${data.skipped} ignorado(s))` : '';
            toast.success(
              `LucroAds concluído: ${data.sent} venda(s) enviada(s) em ${data.batches} lote(s)${extra}!`,
              { duration: 5000 }
            );
          } else {
            toast(
              `Fila concluída: nenhuma venda Hotmart v2 válida encontrada (${data.skipped || 0} ignorado(s)).`,
              { icon: 'ℹ️', duration: 5000 }
            );
          }
        }
      }
      return data;
    } catch {
      return null;
    }
  }, [activeClient?.id, stopPolling]);

  const startPolling = useCallback((targetId) => {
    stopPolling();
    pollTimerRef.current = setInterval(() => {
      fetchStatus(targetId, true);
    }, 1500);
  }, [fetchStatus, stopPolling]);

  useEffect(() => {
    if (isOpen && integrationId && activeClient?.id) {
      fetchStatus(integrationId, false).then((data) => {
        if (data && (data.status === 'running' || data.status === 'queued')) {
          startPolling(integrationId);
        }
      });
    } else {
      stopPolling();
    }
    return () => stopPolling();
  }, [isOpen, integrationId, activeClient?.id, fetchStatus, startPolling, stopPolling]);

  const handleSyncLucroAds = async (targetIntegrationId, selectedHistoryIds = [], filters = {}) => {
    if (!activeClient?.id || !targetIntegrationId) return;

    const useAllFiltered = Boolean(filters.selectAllFiltered);
    const hasSelection = !useAllFiltered && Array.isArray(selectedHistoryIds) && selectedHistoryIds.length > 0;

    setIsSyncingLucroAds(true);
    const loadingToast = toast.loading('Iniciando fila de envio para o LucroAds...');

    try {
      const body = hasSelection
        ? { history_ids: selectedHistoryIds }
        : {
            status: filters.status || undefined,
            search: filters.search || undefined,
            mapping: filters.mapping || undefined,
            manychat_status: filters.manychatStatus || undefined,
            date_from: filters.dateFrom || undefined,
            date_to: filters.dateTo || undefined,
            stress_test: filters.stressTest ? 'only' : undefined,
          };

      const res = await fetchWithAuth(
        `${API_URL}/webhook-integrations/${targetIntegrationId}/history/sync-lucroads`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        },
        activeClient.id
      );

      const data = await res.json().catch(() => ({}));

      if (!res.ok) {
        setIsSyncingLucroAds(false);
        toast.error(data.detail || 'Erro ao iniciar sincronização com o LucroAds.', { id: loadingToast });
        return;
      }

      if (data.status === 'empty' || data.total === 0) {
        setIsSyncingLucroAds(false);
        toast(data.message || 'Nenhum registro encontrado para enviar ao LucroAds.', {
          id: loadingToast,
          icon: 'ℹ️',
          duration: 4500,
        });
        return;
      }

      setLucroAdsSyncProgress({
        ...data,
        integration_id: String(targetIntegrationId),
        status: data.status === 'queued' ? 'running' : data.status,
      });
      toast.success(
        `Fila do LucroAds iniciada para ${data.total} registro(s)! Acompanhe na barra acima.`,
        { id: loadingToast, duration: 4000 }
      );
      startPolling(targetIntegrationId);
    } catch (err) {
      setIsSyncingLucroAds(false);
      toast.error(err?.message || 'Erro de conexão ao iniciar fila para o LucroAds.', { id: loadingToast });
    }
  };

  return {
    isSyncingLucroAds,
    lucroAdsSyncProgress,
    setLucroAdsSyncProgress,
    handleSyncLucroAds,
  };
}
