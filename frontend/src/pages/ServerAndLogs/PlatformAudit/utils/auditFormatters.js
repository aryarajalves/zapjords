export function formatBrasiliaDateTime(isoString) {
  if (!isoString) return '—';
  try {
    const dt = new Date(isoString);
    if (Number.isNaN(dt.getTime())) return isoString;
    return new Intl.DateTimeFormat('pt-BR', {
      timeZone: 'America/Sao_Paulo',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }).format(dt);
  } catch {
    return isoString;
  }
}

export function formatStopwatch(ms) {
  const safe = Math.max(0, Number(ms) || 0);
  const totalSeconds = Math.floor(safe / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  const tenths = Math.floor((safe % 1000) / 100);
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}.${tenths}`;
}

export function buildUiAuditReportText(audit) {
  if (!audit) return '';
  const ui = audit.perf_metrics?.ui_audit;
  const screens = ui?.screens || [];
  const errored = screens.filter((s) => s.status === 'error' || (s.errors && s.errors.length > 0));

  const lines = [
    `RELATÓRIO DE AUDITORIA DE PLATAFORMA #${audit.id}`,
    `Data (Brasília): ${formatBrasiliaDateTime(audit.created_at)}`,
    `Status Geral: ${(audit.status || 'ok').toUpperCase()} | Erros: ${audit.error_count} | Avisos: ${audit.warning_count}`,
    `SQL Médio: ${Number(audit.avg_db_query_ms || 0).toFixed(2)} ms | Máx: ${Number(audit.max_db_query_ms || 0).toFixed(2)} ms (${audit.total_sql_queries || 0} queries)`,
    `Telas Auditadas: ${ui?.total_screens || 0} | Botões Testados: ${ui?.total_buttons_tested || 0} | Duração Total: ${audit.duration_ms || 0} ms`,
    '',
  ];

  if (errored.length > 0) {
    lines.push('=== ERROS ENCONTRADOS NA INTERFACE ===');
    for (const s of errored) {
      lines.push(`- ${s.label}:`);
      for (const err of s.errors || []) {
        lines.push(`  * [${err.type}] ${err.message}`);
      }
    }
    lines.push('');
  }

  lines.push('=== DETALHAMENTO POR SEÇÃO ===');
  for (const s of screens) {
    lines.push(
      `- ${s.label} | Botões: ${s.buttons_tested} | Tempo: ${s.duration_ms} ms | Status: ${s.status === 'error' ? 'ERRO' : 'OK'}`
    );
  }

  return lines.join('\n');
}

export function buildIssuesClipboardText(issues = []) {
  if (!issues.length) return 'Nenhum problema detectado nesta auditoria.';
  const lines = [`PROBLEMAS DETECTADOS (${issues.length})`, ''];
  issues.forEach((issue, idx) => {
    const sev = issue.severity === 'error' ? 'ERRO' : 'AVISO';
    const entityPart = issue.entity_title
      ? ` | Entidade: ${issue.entity_title}${issue.entity_id ? ` (#${issue.entity_id})` : ''}`
      : '';
    lines.push(`${idx + 1}. [${sev}] [${issue.category || 'Geral'}] ${issue.section || ''}${entityPart}`);
    lines.push(`   Problema: ${issue.message}`);
    if (issue.recommendation) {
      lines.push(`   Como resolver: ${issue.recommendation}`);
    }
    lines.push('');
  });
  return lines.join('\n').trim();
}
