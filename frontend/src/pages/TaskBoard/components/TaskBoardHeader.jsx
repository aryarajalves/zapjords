import React from 'react';
import { FiCheckSquare, FiClock, FiPlus, FiRefreshCw, FiSearch } from 'react-icons/fi';
import { PRIORITIES, formatMinutes, formatSeconds } from '../constants';

export default function TaskBoardHeader({
  filters,
  setFilters,
  onApplyFilters,
  teamMembers,
  totalCards,
  totalEstimatedMinutes,
  totalTrackedSeconds,
  loading,
  onNewCard,
  onNewColumn,
  onRefresh,
}) {
  return (
    <div className="shrink-0 bg-white/80 dark:bg-slate-900/80 backdrop-blur-md border-b border-gray-200 dark:border-white/10 px-4 py-3 sm:px-6">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div className="flex items-center gap-3 flex-wrap">
          <div className="w-10 h-10 rounded-xl bg-blue-600/15 border border-blue-500/30 flex items-center justify-center text-blue-500">
            <FiCheckSquare size={20} />
          </div>
          <div>
            <h1 className="text-lg sm:text-xl font-bold text-gray-900 dark:text-white leading-tight">
              Quadro de Tarefas
            </h1>
            <p className="text-xs text-gray-500 dark:text-slate-400">
              Compartilhado com toda a equipe · {totalCards} {totalCards === 1 ? 'tarefa' : 'tarefas'}
            </p>
          </div>

          <div className="hidden sm:flex items-center gap-2 ml-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20">
              <FiClock size={12} /> Estimado: {formatMinutes(totalEstimatedMinutes)}
            </span>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
              <FiClock size={12} /> Tempo real: {formatSeconds(totalTrackedSeconds)}
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <FiSearch className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" size={14} />
            <input
              type="text"
              value={filters.search}
              onChange={(e) => {
                const next = { ...filters, search: e.target.value };
                setFilters(next);
                onApplyFilters(next);
              }}
              placeholder="Buscar tarefa..."
              className="pl-8 pr-3 py-1.5 text-xs rounded-xl bg-gray-100 dark:bg-slate-800 border border-gray-200 dark:border-slate-700 text-gray-800 dark:text-slate-100 focus:outline-none focus:border-blue-500 w-40 sm:w-48"
            />
          </div>

          <select
            value={filters.priority}
            onChange={(e) => {
              const next = { ...filters, priority: e.target.value };
              setFilters(next);
              onApplyFilters(next);
            }}
            aria-label="Filtrar por prioridade"
            className="px-2.5 py-1.5 text-xs rounded-xl bg-gray-100 dark:bg-slate-800 border border-gray-200 dark:border-slate-700 text-gray-800 dark:text-slate-100 focus:outline-none focus:border-blue-500"
          >
            <option value="">Todas prioridades</option>
            {Object.entries(PRIORITIES).map(([key, cfg]) => (
              <option key={key} value={key}>{cfg.label}</option>
            ))}
          </select>

          <select
            value={filters.assigneeId}
            onChange={(e) => {
              const next = { ...filters, assigneeId: e.target.value };
              setFilters(next);
              onApplyFilters(next);
            }}
            aria-label="Filtrar por responsável"
            className="px-2.5 py-1.5 text-xs rounded-xl bg-gray-100 dark:bg-slate-800 border border-gray-200 dark:border-slate-700 text-gray-800 dark:text-slate-100 focus:outline-none focus:border-blue-500"
          >
            <option value="">Todos responsáveis</option>
            {teamMembers.map((member) => (
              <option key={member.id} value={String(member.id)}>{member.name}</option>
            ))}
          </select>

          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            title="Atualizar quadro"
            className="p-2 rounded-xl bg-gray-100 dark:bg-slate-800 hover:bg-gray-200 dark:hover:bg-slate-700 border border-gray-200 dark:border-slate-700 text-gray-600 dark:text-slate-300 transition-colors cursor-pointer disabled:opacity-50"
          >
            <FiRefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          </button>

          <button
            type="button"
            onClick={onNewColumn}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-white border border-slate-700 transition-colors cursor-pointer"
          >
            <FiPlus size={14} /> Nova Coluna
          </button>

          <button
            type="button"
            onClick={onNewCard}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold bg-blue-600 hover:bg-blue-500 text-white shadow-lg shadow-blue-600/20 transition-colors cursor-pointer"
          >
            <FiPlus size={14} /> Nova Tarefa
          </button>
        </div>
      </div>
    </div>
  );
}
