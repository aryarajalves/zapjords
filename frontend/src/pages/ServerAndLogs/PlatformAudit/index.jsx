import React, { useCallback, useEffect, useRef, useState } from 'react';
import { FiActivity, FiAlertCircle, FiClock, FiDatabase, FiPlay, FiShield } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../config';
import { runBackgroundUiAudit } from './utils/uiAuditRunner';
import AuditProgressModal from './components/AuditProgressModal';
import UiAuditResultsSection from './components/UiAuditResultsSection';
import AuditDetailsSections from './components/AuditDetailsSections';
import AuditHistorySection from './components/AuditHistorySection';

function getAuthHeaders() {
  const token = localStorage.getItem('token');
  return {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`,
  };
}

function statusMeta(status) {
  if (status === 'critical') {
    return {
      label: 'Crítico',
      badgeCls: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
    };
  }
  if (status === 'warning') {
    return {
      label: 'Atenção',
      badgeCls: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    };
  }
  return {
    label: 'Saudável',
    badgeCls: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  };
}

export default function PlatformAudit() {
  const [history, setHistory] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [selectedAudit, setSelectedAudit] = useState(null);
  const [loading, setLoading] = useState(false);
  const [deletingId, setDeletingId] = useState(null);

  const [running, setRunning] = useState(false);
  const [progressStage, setProgressStage] = useState(1);
  const [stageLabel, setStageLabel] = useState('');
  const [progressPercent, setProgressPercent] = useState(0);
  const [currentScreenLabel, setCurrentScreenLabel] = useState('');
  const [completedScreens, setCompletedScreens] = useState([]);
  const [elapsedMs, setElapsedMs] = useState(0);

  const issuesSectionRef = useRef(null);

  const fetchHistory = useCallback(async (targetPage = 1, keepSelectedId = null) => {
    try {
      setLoading(true);
      const res = await fetch(`${API_URL}/system-audit/history?page=${targetPage}&limit=10`, {
        headers: getAuthHeaders(),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Erro ao carregar histórico de auditorias.');
      }
      const data = await res.json();
      setHistory(data);
      const items = data.items || [];
      if (keepSelectedId) {
        const match = items.find((x) => x.id === keepSelectedId);
        setSelectedAudit(match || items[0] || null);
      } else {
        setSelectedAudit((prev) => {
          if (prev) {
            const match = items.find((x) => x.id === prev.id);
            if (match) return match;
          }
          return items[0] || null;
        });
      }
    } catch (err) {
      toast.error(err.message || 'Falha ao carregar histórico de auditoria.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchHistory(1);
  }, [fetchHistory]);

  useEffect(() => {
    if (!running) return undefined;
    const startTs = Date.now();
    setElapsedMs(0);
    const id = setInterval(() => {
      setElapsedMs(Date.now() - startTs);
    }, 100);
    return () => clearInterval(id);
  }, [running]);

  const handleRunFullAudit = async () => {
    if (running) return;
    setRunning(true);
    setProgressStage(1);
    setStageLabel('Validando banco de dados, Profiler SQL e integrações...');
    setProgressPercent(15);
    setCurrentScreenLabel('');
    setCompletedScreens([]);

    try {
      // Etapa 1: Backend Audit
      const runRes = await fetch(`${API_URL}/system-audit/run`, {
        method: 'POST',
        headers: getAuthHeaders(),
      });
      const backendAudit = await runRes.json().catch(() => ({}));
      if (!runRes.ok || !backendAudit.id) {
        throw new Error(backendAudit.detail || 'Erro ao executar auditoria de backend.');
      }

      // Etapa 2: Varredura dinâmica de telas e botões em segundo plano
      setProgressStage(2);
      setStageLabel('Varrendo telas e botões seguros em segundo plano...');
      setProgressPercent(30);

      let finalAudit = backendAudit;
      try {
        const uiReport = await runBackgroundUiAudit({
          onProgress: ({ currentIndex, total, currentLabel }) => {
            setCurrentScreenLabel(`${currentIndex}/${total} — ${currentLabel}`);
            const pct = total > 0 ? 30 + Math.round((currentIndex / total) * 55) : 70;
            setProgressPercent(pct);
          },
          onScreenComplete: (screenReport) => {
            setCompletedScreens((prev) => [...prev, screenReport]);
          },
        });

        // Etapa 3: Anexar relatório UI no backend
        setProgressStage(3);
        setStageLabel('Consolidando e salvando relatório final...');
        setCurrentScreenLabel('');
        setProgressPercent(92);

        const attachRes = await fetch(
          `${API_URL}/system-audit/history/${backendAudit.id}/ui-audit`,
          {
            method: 'PATCH',
            headers: getAuthHeaders(),
            body: JSON.stringify(uiReport),
          }
        );
        const attached = await attachRes.json().catch(() => ({}));
        if (attachRes.ok && attached.id) {
          finalAudit = attached;
        }
      } catch (uiErr) {
        toast.error(`Varredura de telas parcial: ${uiErr.message || 'falha no iframe'}`);
      }

      setProgressPercent(100);
      setSelectedAudit(finalAudit);
      await fetchHistory(1, finalAudit.id);

      if (finalAudit.error_count > 0) {
        toast.error(`Auditoria #${finalAudit.id} concluída com ${finalAudit.error_count} erro(s).`);
        setTimeout(() => {
          issuesSectionRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
        }, 150);
      } else {
        toast.success(`Auditoria #${finalAudit.id} concluída!`);
      }
    } catch (err) {
      toast.error(err.message || 'Erro ao executar auditoria completa.');
    } finally {
      setRunning(false);
    }
  };

  const handleDeleteAudit = async (auditId) => {
    try {
      setDeletingId(auditId);
      const res = await fetch(`${API_URL}/system-audit/history/${auditId}`, {
        method: 'DELETE',
        headers: getAuthHeaders(),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Erro ao excluir auditoria.');
      }
      toast.success(`Auditoria #${auditId} excluída.`);
      await fetchHistory(history.page);
    } catch (err) {
      toast.error(err.message || 'Falha ao excluir registro.');
    } finally {
      setDeletingId(null);
    }
  };

  const st = statusMeta(selectedAudit?.status);
  const durationSec = selectedAudit ? (Number(selectedAudit.duration_ms || 0) / 1000).toFixed(2) : '0.00';

  return (
    <div className="space-y-6">
      {/* Cabeçalho */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-2xl bg-sky-500/15 border border-sky-500/30 flex items-center justify-center text-sky-400 shrink-0">
            <FiShield size={22} />
          </div>
          <div>
            <h2 className="text-xl font-bold text-gray-900 dark:text-white leading-tight">
              Auditoria de Plataforma
            </h2>
            <p className="text-xs text-gray-500 dark:text-slate-400">
              Validação completa de saúde do banco, Profiler SQL, integrações e varredura dinâmica de telas e botões.
            </p>
          </div>
        </div>

        <button
          type="button"
          data-audit-ignore="true"
          data-testid="run-platform-audit-btn"
          disabled={running}
          onClick={handleRunFullAudit}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-bold bg-sky-500 hover:bg-sky-400 text-white shadow-lg shadow-sky-500/25 disabled:opacity-50 transition-all cursor-pointer"
        >
          <FiPlay size={15} />
          {running ? 'Auditando...' : 'Executar Auditoria Completa'}
        </button>
      </div>

      {/* KPIs */}
      {selectedAudit && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-2xl bg-slate-900/75 border border-slate-800 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-400">
                <FiActivity size={14} className="text-sky-400" /> Status Geral
              </span>
              <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${st.badgeCls}`}>
                {st.label}
              </span>
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-2xl font-extrabold text-white">#{selectedAudit.id}</span>
              <span className="text-xs text-slate-400">Execução selecionada</span>
            </div>
          </div>

          <div className="rounded-2xl bg-slate-900/75 border border-slate-800 p-4 space-y-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-400">
              <FiAlertCircle size={14} className="text-amber-400" /> Problemas
            </span>
            <div className="flex items-baseline gap-2">
              <span className="text-2xl font-extrabold text-white">{selectedAudit.error_count}</span>
              <span className="text-xs text-slate-400">
                erro(s) · {selectedAudit.warning_count} aviso(s)
              </span>
            </div>
          </div>

          <div className="rounded-2xl bg-slate-900/75 border border-slate-800 p-4 space-y-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-400">
              <FiDatabase size={14} className="text-purple-400" /> SQL Médio
            </span>
            <div>
              <span className="text-2xl font-extrabold text-white">
                {Number(selectedAudit.avg_db_query_ms || 0).toFixed(2)} ms
              </span>
              <p className="text-[11px] text-slate-400 mt-0.5">
                máx {Number(selectedAudit.max_db_query_ms || 0).toFixed(2)} ms ({selectedAudit.total_sql_queries || 0} queries)
              </p>
            </div>
          </div>

          <div className="rounded-2xl bg-slate-900/75 border border-slate-800 p-4 space-y-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-400">
              <FiClock size={14} className="text-emerald-400" /> Duração Total
            </span>
            <div className="flex items-baseline gap-2">
              <span className="text-2xl font-extrabold text-white">{durationSec}s</span>
              <span className="text-xs text-slate-400 font-mono">({selectedAudit.duration_ms || 0} ms)</span>
            </div>
          </div>
        </div>
      )}

      {loading && !selectedAudit && (
        <div className="rounded-2xl bg-slate-900/75 border border-slate-800 p-8 text-center text-xs text-slate-400">
          Carregando histórico de auditorias...
        </div>
      )}

      {selectedAudit && (
        <>
          <UiAuditResultsSection audit={selectedAudit} />
          <AuditDetailsSections audit={selectedAudit} issuesSectionRef={issuesSectionRef} />
        </>
      )}

      <AuditHistorySection
        items={history.items || []}
        total={history.total || 0}
        page={history.page || 1}
        totalPages={history.total_pages || 1}
        selectedId={selectedAudit?.id}
        deletingId={deletingId}
        onSelect={(item) => setSelectedAudit(item)}
        onPageChange={(nextPage) => fetchHistory(nextPage)}
        onDelete={handleDeleteAudit}
      />

      <AuditProgressModal
        isOpen={running}
        stage={progressStage}
        stageLabel={stageLabel}
        elapsedMs={elapsedMs}
        progressPercent={progressPercent}
        currentScreenLabel={currentScreenLabel}
        completedScreens={completedScreens}
      />
    </div>
  );
}
