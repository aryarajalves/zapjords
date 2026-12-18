import React, { useState, useEffect, useCallback } from 'react';
import { toast } from 'react-hot-toast';
import { FiUsers, FiClock, FiZap, FiAlertTriangle } from 'react-icons/fi';
import { fetchWithAuth } from '../../AuthContext';
import { API_URL } from '../../config';
import { useClient } from '../../contexts/ClientContext';
import PerformanceHeader from './components/PerformanceHeader';
import MetricCard from './components/MetricCard';
import SellersTable from './components/SellersTable';
import ContactsTable from './components/ContactsTable';
import { useTeamPerformanceWebSocket } from './hooks/useTeamPerformanceWebSocket';
import { formatResponseTime } from './utils/formatDuration';

export default function TeamPerformance({ onNavigateToChat }) {
  const { activeClient } = useClient();
  const [sellers, setSellers] = useState([]);
  const [selectedSellerId, setSelectedSellerId] = useState(null);
  const [actorType, setActorType] = useState('all');
  const [aiLabel, setAiLabel] = useState('');
  const [availableLabels, setAvailableLabels] = useState([]);
  const [savingAiLabel, setSavingAiLabel] = useState(false);

  const [period, setPeriod] = useState('today');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  const [summaryData, setSummaryData] = useState(null);
  const [contactsData, setContactsData] = useState({ items: [], total: 0, total_pages: 1 });
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);

  const [loadingSummary, setLoadingSummary] = useState(false);
  const [loadingContacts, setLoadingContacts] = useState(false);

  // Carregar lista de vendedores da equipe
  useEffect(() => {
    let isMounted = true;
    if (!activeClient?.id) return;

    fetchWithAuth(`${API_URL}/team-performance/sellers`, {}, activeClient.id)
      .then((res) => (res.ok ? res.json() : Promise.reject(res)))
      .then((data) => {
        if (isMounted && data?.sellers) {
          setSellers(data.sellers);
        }
      })
      .catch((err) => {
        console.error('Erro ao carregar vendedores da equipe:', err);
      });

    return () => { isMounted = false; };
  }, [activeClient?.id]);

  // Carregar configuração de etiqueta da IA
  useEffect(() => {
    let isMounted = true;
    if (!activeClient?.id) return;

    fetchWithAuth(`${API_URL}/team-performance/ai-config`, {}, activeClient.id)
      .then((res) => (res.ok ? res.json() : Promise.reject(res)))
      .then((data) => {
        if (isMounted && data) {
          setAiLabel(data.ai_label || '');
          setAvailableLabels(data.available_labels || []);
        }
      })
      .catch((err) => {
        console.error('Erro ao carregar etiqueta de IA:', err);
      });

    return () => { isMounted = false; };
  }, [activeClient?.id]);

  // Carregar métricas de resumo
  const fetchSummary = useCallback(async () => {
    if (!activeClient?.id) return;
    setLoadingSummary(true);
    try {
      const q = new URLSearchParams({ period, actor_type: actorType });
      if (selectedSellerId && actorType !== 'ai') q.append('seller_id', selectedSellerId);
      if (period === 'custom' && startDate) q.append('start_date', startDate);
      if (period === 'custom' && endDate) q.append('end_date', endDate);

      const res = await fetchWithAuth(
        `${API_URL}/team-performance/summary?${q.toString()}`,
        {},
        activeClient.id
      );
      if (res.ok) {
        const data = await res.json();
        setSummaryData(data);
      }
    } catch (err) {
      console.error('Erro ao carregar resumo de desempenho:', err);
    } finally {
      setLoadingSummary(false);
    }
  }, [activeClient?.id, period, actorType, selectedSellerId, startDate, endDate]);

  // Carregar lista de contatos conversados
  const fetchContacts = useCallback(async () => {
    if (!activeClient?.id) return;
    setLoadingContacts(true);
    try {
      const q = new URLSearchParams({
        period,
        actor_type: actorType,
        page: String(page),
        page_size: '15',
      });
      if (selectedSellerId && actorType !== 'ai') q.append('seller_id', selectedSellerId);
      if (search.trim()) q.append('search', search.trim());
      if (period === 'custom' && startDate) q.append('start_date', startDate);
      if (period === 'custom' && endDate) q.append('end_date', endDate);

      const res = await fetchWithAuth(
        `${API_URL}/team-performance/contacts?${q.toString()}`,
        {},
        activeClient.id
      );
      if (res.ok) {
        const data = await res.json();
        setContactsData(data || { items: [], total: 0, total_pages: 1 });
      }
    } catch (err) {
      console.error('Erro ao carregar contatos atendidos:', err);
    } finally {
      setLoadingContacts(false);
    }
  }, [activeClient?.id, period, actorType, selectedSellerId, search, page, startDate, endDate]);

  useEffect(() => {
    fetchSummary();
  }, [fetchSummary]);

  useEffect(() => {
    fetchContacts();
  }, [fetchContacts]);

  const handleSaveAiLabel = async (newLabel) => {
    if (!activeClient?.id) return;
    setSavingAiLabel(true);
    try {
      const res = await fetchWithAuth(
        `${API_URL}/team-performance/ai-config`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ ai_label: newLabel || null }),
        },
        activeClient.id
      );
      if (res.ok) {
        const data = await res.json();
        setAiLabel(data.ai_label || '');
        setPage(1);
        toast.success(
          data.ai_label
            ? `Etiqueta "${data.ai_label}" configurada para identificar o Agente de IA.`
            : 'Classificação por etiqueta de IA desativada.'
        );
        fetchSummary();
        fetchContacts();
      } else {
        const err = await res.json().catch(() => ({}));
        toast.error(err.detail || 'Erro ao salvar etiqueta da IA.');
      }
    } catch (err) {
      toast.error('Erro de conexão ao salvar etiqueta da IA.');
    } finally {
      setSavingAiLabel(false);
    }
  };

  // Sincronização em tempo real via WebSocket
  const handleRealtimeUpdate = useCallback(() => {
    fetchSummary();
    fetchContacts();
  }, [fetchSummary, fetchContacts]);

  const { isWsConnected } = useTeamPerformanceWebSocket({
    activeClient,
    onNewMessageOrUpdate: handleRealtimeUpdate,
  });

  const handleSelectSeller = (id) => {
    setSelectedSellerId(id);
    if (id && actorType === 'ai') setActorType('human');
    setPage(1);
  };

  const handleSelectActorType = (type) => {
    setActorType(type);
    if (type === 'ai') setSelectedSellerId(null);
    setPage(1);
  };

  const handleSelectPeriod = (newPeriod) => {
    setPeriod(newPeriod);
    setPage(1);
  };

  const handleSearchChange = (val) => {
    setSearch(val);
    setPage(1);
  };

  const metrics = summaryData?.metrics || {};
  const selectedMetrics = metrics.selected_period || {};
  const humanTime = summaryData?.response_comparison?.human || {};
  const aiTime = summaryData?.response_comparison?.ai || {};
  const sellersBreakdown = summaryData?.sellers_breakdown || [];
  const hasAnyActivity =
    sellersBreakdown.length > 0 || (contactsData.items || []).length > 0 || search.trim().length > 0;

  return (
    <div className="space-y-5 animate-in fade-in slide-in-from-bottom-3 duration-300">
      {/* Cabeçalho e Filtros */}
      <PerformanceHeader
        sellers={sellers}
        selectedSellerId={selectedSellerId}
        onSelectSeller={handleSelectSeller}
        actorType={actorType}
        onSelectActorType={handleSelectActorType}
        aiLabel={aiLabel}
        availableLabels={availableLabels}
        savingAiLabel={savingAiLabel}
        onSaveAiLabel={handleSaveAiLabel}
        period={period}
        onSelectPeriod={handleSelectPeriod}
        onRefresh={() => {
          fetchSummary();
          fetchContacts();
        }}
        loading={loadingSummary || loadingContacts}
        isWsConnected={isWsConnected}
        startDate={startDate}
        endDate={endDate}
        onStartDateChange={setStartDate}
        onEndDateChange={setEndDate}
      />

      {/* 4 Cards Principais do Período Ativo (Opção A) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Contatos Atendidos"
          value={`${selectedMetrics.unique_contacts ?? 0} contatos`}
          subtitle={`${selectedMetrics.total_messages ?? 0} mensagens enviadas`}
          icon={FiUsers}
          color="blue"
        />
        <MetricCard
          title="Tempo Médio"
          value={formatResponseTime(selectedMetrics.avg_response_seconds)}
          subtitle={`IA: ${formatResponseTime(aiTime.avg_response_seconds)} • Humanos: ${formatResponseTime(humanTime.avg_response_seconds)}`}
          icon={FiClock}
          color="emerald"
        />
        <MetricCard
          title="1ª Resposta"
          value={formatResponseTime(selectedMetrics.first_response_seconds)}
          subtitle={`${selectedMetrics.response_samples ?? 0} resposta(s) medida(s)`}
          icon={FiZap}
          color="purple"
        />
        <MetricCard
          title="Pior Tempo"
          value={formatResponseTime(selectedMetrics.max_response_seconds)}
          subtitle="Maior espera registrada no período"
          icon={FiAlertTriangle}
          color="amber"
        />
      </div>

      {/* Estado vazio unificado OU ranking + contatos */}
      {!hasAnyActivity && !loadingSummary && !loadingContacts ? (
        <div
          data-testid="team-perf-empty-state"
          className="rounded-2xl border border-gray-200/80 dark:border-white/10 bg-white/60 dark:bg-[#131b2e]/60 backdrop-blur-md p-10 text-center"
        >
          <FiUsers size={38} className="mx-auto text-gray-400 mb-3" />
          <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">
            Nenhuma atividade de atendimento registrada no período selecionado.
          </p>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
            Quando os vendedores ou o Agente de IA enviarem mensagens pelo Chat, o ranking e os tempos de resposta aparecerão aqui automaticamente.
          </p>
        </div>
      ) : (
        <>
          <SellersTable
            sellersBreakdown={sellersBreakdown}
            selectedSellerId={selectedSellerId}
            actorType={actorType}
            onSelectSeller={handleSelectSeller}
            onSelectActorType={handleSelectActorType}
          />

          <ContactsTable
            contacts={contactsData.items || []}
            total={contactsData.total || 0}
            page={page}
            pageSize={15}
            totalPages={contactsData.total_pages || 1}
            onPageChange={setPage}
            search={search}
            onSearchChange={handleSearchChange}
            onNavigateToChat={onNavigateToChat}
            loading={loadingContacts}
          />
        </>
      )}
    </div>
  );
}
