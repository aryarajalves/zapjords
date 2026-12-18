import React from 'react';
import TriggerTableTip from './TriggerTableTip';

export default function TriggerBulkMetrics({
  triggerWithActions,
  hasInteractionTracking,
  handleViewContacts,
  handleSyncStats
}) {
  const total = triggerWithActions.total_contacts || (triggerWithActions.contacts_list?.length) || 0;
  const retryingCount = triggerWithActions.retrying_count || 0;
  const cancelledCount = triggerWithActions.cancelled_count || 0;
  const processedNum = (triggerWithActions.total_sent || 0) + (triggerWithActions.total_failed || 0) + (triggerWithActions.total_skipped || 0) + (triggerWithActions.total_blocked || 0) + retryingCount + cancelledCount;
  const processedArr = triggerWithActions.processed_contacts?.length || 0;
  const processed = Math.max(processedArr, processedNum);
  const remaining = Math.max(0, total - processed);

  const queueCount = triggerWithActions.queue_count !== undefined && triggerWithActions.queue_count !== null
    ? triggerWithActions.queue_count
    : Math.max(0, (triggerWithActions.total_sent || 0) - (triggerWithActions.total_delivered || 0) - cancelledCount);

  return (
    <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 mt-2 pb-0.5">
      <button 
        onClick={() => handleViewContacts(triggerWithActions, 'total')}
        className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0" 
        title="Ver Total na Lista"
      >
        <span className="text-sm">🚀</span>
        <span className="text-xs font-black text-gray-500">{total}</span>
      </button>

      <button
        onClick={() => handleViewContacts(triggerWithActions, 'sent')}
        className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0"
        title="Ver Enviados"
      >
        <span className="text-sm">✅</span>
        <span className="text-xs font-black text-gray-500">{triggerWithActions.total_sent || 0}</span>
      </button>
      
      <button 
        onClick={() => handleViewContacts(triggerWithActions, 'queue')} 
        className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0" 
        title="Ver Fila de Envio (Meta)"
      >
        <span className="text-sm">⏳</span>
        <span className="text-xs font-black text-blue-500">{queueCount}</span>
      </button>

      <button
        onClick={() => handleViewContacts(triggerWithActions, 'retrying')}
        className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0"
        title="Ver Contatos em Retentativa (Fila 3 min)"
        data-testid="metric-retrying-btn"
      >
        <span className="text-sm">🔁</span>
        <span className="text-xs font-black text-cyan-500">{retryingCount}</span>
      </button>

      <button
        onClick={() => handleViewContacts(triggerWithActions, 'delivered')}
        className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0"
        title="Ver Entregues"
      >
        <span className="text-sm">📬</span>
        <span className="text-xs font-black text-emerald-500">{triggerWithActions.total_delivered || 0}</span>
      </button>
      
      <button
        onClick={() => handleViewContacts(triggerWithActions, 'read')}
        className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0"
        title="Ver Lidos"
      >
        <span className="text-sm">👀</span>
        <span className="text-xs font-black text-indigo-500">{triggerWithActions.total_read || 0}</span>
      </button>

      {hasInteractionTracking && (
        <button
          onClick={() => handleViewContacts(triggerWithActions, 'interaction')}
          className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0"
          title="Ver Cliques"
        >
          <span className="text-sm">👆</span>
          <span className="text-xs font-black text-amber-500">{triggerWithActions.total_interactions || 0}</span>
        </button>
      )}

      <button
        onClick={() => handleViewContacts(triggerWithActions, 'blocked')}
        className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0"
        title="Ver Bloqueios"
      >
        <span className="text-sm">🚫</span>
        <span className="text-xs font-black text-rose-500">{triggerWithActions.total_blocked || 0}</span>
      </button>

      <button
        onClick={() => handleViewContacts(triggerWithActions, 'skipped')}
        className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0"
        title="Ver Pulados — Template já enviado nas últimas 24h"
      >
        <span className="text-sm">⏭️</span>
        <span className="text-xs font-black text-amber-500">{triggerWithActions.total_skipped || 0}</span>
      </button>

      <button
        onClick={() => handleViewContacts(triggerWithActions, 'failed')}
        className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0"
        title="Ver Falhas"
      >
        <span className="text-sm">❌</span>
        <span className="text-xs font-black text-red-500">{triggerWithActions.total_failed || 0}</span>
      </button>

      {cancelledCount > 0 && (
        <span
          className="flex items-center gap-1 shrink-0"
          title="Contatos cancelados manualmente da Fila (Meta)"
          data-testid="metric-cancelled-count"
        >
          <span className="text-sm">🛑</span>
          <span className="text-xs font-black text-rose-400">{cancelledCount}</span>
        </span>
      )}

      <button
        onClick={() => handleViewContacts(triggerWithActions, 'remaining')}
        className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer select-none group shrink-0"
        title="Ver Contatos Restantes"
      >
        <span className="text-sm">⏳</span>
        <span className="text-xs font-black text-slate-500 dark:text-slate-400 group-hover:text-blue-500">Restam {remaining}</span>
      </button>

      {handleSyncStats && (
        <TriggerTableTip text="Recalcular os contadores (enviados, entregues, lidos, interações) a partir dos registros reais. Use quando os números da linha não batem com os da lista de contatos.">
          <button
            onClick={() => handleSyncStats(triggerWithActions.id)}
            className="flex items-center gap-1 hover:opacity-80 transition cursor-pointer shrink-0"
          >
            <span className="text-sm">🔄</span>
            <span className="text-[10px] font-black text-slate-400 hover:text-blue-500">Sync</span>
          </button>
        </TriggerTableTip>
      )}
    </div>
  );
}
