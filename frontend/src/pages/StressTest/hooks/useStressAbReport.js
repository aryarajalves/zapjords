import { useState, useEffect, useRef, useCallback } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';

const POLL_MS = 3000;
const MAX_POLLS_AFTER_DONE = 40;

const countPending = (report) =>
  (report?.mappings || []).reduce(
    (acc, m) => acc + m.variants.reduce((a, v) => a + (v.pending || 0), 0),
    0
  );

/**
 * Busca a distribuição A/B dos disparos simulados de uma rodada do Teste de Escala (modo Webhook).
 * Faz polling enquanto o teste roda e continua até os disparos saírem de "pendente".
 */
export function useStressAbReport(activeClient, integrationId, startedAt, isRunning) {
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const pollsAfterDone = useRef(0);
  const lastTotal = useRef(-1);

  const fetchReport = useCallback(async (manual = false) => {
    if (!activeClient || !integrationId || !startedAt) return null;
    if (manual) setLoading(true);
    try {
      const qs = `?since=${encodeURIComponent(startedAt)}`;
      const res = await fetchWithAuth(
        `${API_URL}/webhook-integrations/${integrationId}/stress-ab-report${qs}`,
        {},
        activeClient.id
      );
      if (!res.ok) throw new Error('Falha ao carregar relatório A/B');
      const data = await res.json();
      setReport(data);
      return data;
    } catch (err) {
      if (manual) toast.error('Não foi possível carregar a distribuição A/B.');
      return null;
    } finally {
      if (manual) setLoading(false);
    }
  }, [activeClient, integrationId, startedAt]);

  useEffect(() => {
    setReport(null);
    pollsAfterDone.current = 0;
    lastTotal.current = -1;
  }, [integrationId, startedAt]);

  useEffect(() => {
    if (!integrationId || !startedAt) return undefined;
    let stopped = false;
    let timer = null;

    const tick = async () => {
      const data = await fetchReport(false);
      if (stopped) return;
      if (!isRunning) {
        pollsAfterDone.current += 1;
        const total = data?.total_stress_triggers ?? -1;
        const settled = data && countPending(data) === 0 && total === lastTotal.current;
        lastTotal.current = total;
        if (settled || pollsAfterDone.current >= MAX_POLLS_AFTER_DONE) return;
      }
      timer = setTimeout(tick, POLL_MS);
    };
    tick();

    return () => {
      stopped = true;
      if (timer) clearTimeout(timer);
    };
  }, [fetchReport, integrationId, startedAt, isRunning]);

  return { report, loading, refresh: () => fetchReport(true) };
}
