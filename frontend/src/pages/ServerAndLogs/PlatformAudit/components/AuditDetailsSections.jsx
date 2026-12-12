import React, { useMemo, useState } from 'react';
import { FiAlertTriangle, FiCheck, FiCopy, FiDatabase, FiLink2 } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { buildIssuesClipboardText } from '../utils/auditFormatters';

export default function AuditDetailsSections({ audit, issuesSectionRef }) {
  const [issueFilter, setIssueFilter] = useState('all'); // 'all' | 'error' | 'warning'
  const [copiedIssues, setCopiedIssues] = useState(false);

  const allIssues = useMemo(() => audit?.issues || [], [audit]);
  const errorIssues = useMemo(() => allIssues.filter((i) => i.severity === 'error'), [allIssues]);
  const warningIssues = useMemo(() => allIssues.filter((i) => i.severity !== 'error'), [allIssues]);

  const filteredIssues = useMemo(() => {
    if (issueFilter === 'error') return errorIssues;
    if (issueFilter === 'warning') return warningIssues;
    return allIssues;
  }, [allIssues, errorIssues, warningIssues, issueFilter]);

  const integrations = audit?.perf_metrics?.integrations || [];
  const sqlModules = audit?.perf_metrics?.sql_modules || [];

  const handleCopyIssues = async () => {
    try {
      const text = buildIssuesClipboardText(filteredIssues);
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
      }
      setCopiedIssues(true);
      toast.success('Problemas copiados!');
      setTimeout(() => setCopiedIssues(false), 2000);
    } catch {
      toast.error('Não foi possível copiar os problemas.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Problemas Detectados */}
      <div
        ref={issuesSectionRef}
        className="rounded-2xl bg-slate-900/75 border border-slate-800 p-5 space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <FiAlertTriangle size={18} className="text-amber-400 shrink-0" />
            <div>
              <h3 className="text-sm font-bold text-white">
                Problemas Detectados ({allIssues.length})
              </h3>
              <p className="text-xs text-slate-400">
                Lista consolidada de erros e avisos com instruções de como resolver.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setIssueFilter('all')}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold border cursor-pointer ${
                issueFilter === 'all'
                  ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
                  : 'bg-slate-800 text-slate-400 border-slate-700 hover:text-white'
              }`}
            >
              Todos ({allIssues.length})
            </button>
            <button
              type="button"
              onClick={() => setIssueFilter('error')}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold border cursor-pointer ${
                issueFilter === 'error'
                  ? 'bg-rose-500/20 text-rose-300 border-rose-500/40'
                  : 'bg-slate-800 text-slate-400 border-slate-700 hover:text-white'
              }`}
            >
              Erros ({errorIssues.length})
            </button>
            <button
              type="button"
              onClick={() => setIssueFilter('warning')}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold border cursor-pointer ${
                issueFilter === 'warning'
                  ? 'bg-amber-500/20 text-amber-300 border-amber-500/40'
                  : 'bg-slate-800 text-slate-400 border-slate-700 hover:text-white'
              }`}
            >
              Avisos ({warningIssues.length})
            </button>
            <button
              type="button"
              data-audit-ignore="true"
              data-testid="copy-issues-btn"
              onClick={handleCopyIssues}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 cursor-pointer"
            >
              {copiedIssues ? <FiCheck size={13} className="text-emerald-400" /> : <FiCopy size={13} />}
              {copiedIssues ? 'Copiado!' : 'Copiar Problemas'}
            </button>
          </div>
        </div>

        {filteredIssues.length === 0 ? (
          <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/25 px-4 py-3 text-xs text-emerald-300 font-medium">
            Nenhum problema encontrado neste filtro. Tudo operando dentro do esperado!
          </div>
        ) : (
          <div className="space-y-2.5">
            {filteredIssues.map((issue, idx) => {
              const isErr = issue.severity === 'error';
              return (
                <div
                  key={`${issue.section}-${idx}`}
                  className={`rounded-xl p-4 border space-y-1.5 ${
                    isErr
                      ? 'bg-rose-950/30 border-rose-500/35'
                      : 'bg-amber-950/25 border-amber-500/35'
                  }`}
                >
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span
                      className={`px-2 py-0.5 rounded-md font-bold ${
                        isErr
                          ? 'bg-rose-500/20 text-rose-300'
                          : 'bg-amber-500/20 text-amber-300'
                      }`}
                    >
                      {isErr ? 'Erro' : 'Aviso'}
                    </span>
                    <span className="px-2 py-0.5 rounded-md bg-slate-800 text-slate-300 font-medium">
                      {issue.category || 'Sistema'}
                    </span>
                    <span className="font-bold text-white">{issue.section}</span>
                    {issue.entity_title && (
                      <span className="text-sky-300 font-semibold">
                        · {issue.entity_title}
                        {issue.entity_id ? ` (#${issue.entity_id})` : ''}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-200">{issue.message}</p>
                  {issue.recommendation && (
                    <p className="text-xs text-slate-400">
                      <strong className="text-slate-300">Como resolver:</strong> {issue.recommendation}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Saúde das Integrações + Profiler de Consultas SQL */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-2xl bg-slate-900/75 border border-slate-800 p-5 space-y-4">
          <div className="flex items-center gap-2.5">
            <FiLink2 size={18} className="text-sky-400 shrink-0" />
            <div>
              <h3 className="text-sm font-bold text-white">Saúde das Integrações</h3>
              <p className="text-xs text-slate-400">
                Status atual de banco, RabbitMQ, storage, Meta API, e-mail e filas.
              </p>
            </div>
          </div>

          <div className="divide-y divide-slate-800/70">
            {integrations.map((item, idx) => (
              <div key={idx} className="py-3 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs font-bold text-slate-100">{item.name}</p>
                  <p className="text-[11px] text-slate-400 break-words">{item.detail}</p>
                </div>
                <span
                  className={`shrink-0 px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                    item.status === 'error'
                      ? 'bg-rose-500/15 text-rose-400 border-rose-500/30'
                      : item.status === 'warning'
                        ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                        : 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30'
                  }`}
                >
                  {item.status === 'error' ? 'Erro' : item.status === 'warning' ? 'Aviso' : 'OK'}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl bg-slate-900/75 border border-slate-800 p-5 space-y-4">
          <div className="flex items-center gap-2.5">
            <FiDatabase size={18} className="text-purple-400 shrink-0" />
            <div>
              <h3 className="text-sm font-bold text-white">Profiler de Consultas SQL</h3>
              <p className="text-xs text-slate-400">
                Média: {Number(audit?.avg_db_query_ms || 0).toFixed(2)} ms · Máx:{' '}
                {Number(audit?.max_db_query_ms || 0).toFixed(2)} ms · Total: {audit?.total_sql_queries || 0} queries
              </p>
            </div>
          </div>

          <div className="divide-y divide-slate-800/70">
            {sqlModules.map((mod, idx) => (
              <div key={idx} className="py-3 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs font-bold text-slate-100">{mod.name}</p>
                  <p className="text-[11px] text-slate-400">
                    {mod.records} registro(s) · {mod.queries} query(s)
                  </p>
                </div>
                <span
                  className={`shrink-0 px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold border ${
                    mod.speed === 'slow'
                      ? 'bg-rose-500/15 text-rose-400 border-rose-500/30'
                      : mod.speed === 'attention'
                        ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                        : 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30'
                  }`}
                >
                  {Number(mod.duration_ms || 0).toFixed(2)} ms
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
