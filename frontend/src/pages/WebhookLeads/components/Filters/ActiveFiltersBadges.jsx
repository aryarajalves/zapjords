import React from 'react';
import { FiX, FiTag } from 'react-icons/fi';
import { formatDddOption, formatDdiOption } from '../../../../utils/dddInfo';
import { getInteractionPresetLabel } from './ChatInteractionFilter';

const MONTHS = [
  'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
  'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'
];

const QUICK_PRESETS = [
  { value: 'last7',      label: 'Últimos 7 dias' },
  { value: 'last14',     label: 'Últimos 14 dias' },
  { value: 'last30',     label: 'Últimos 30 dias' },
  { value: 'this_month', label: 'Este mês' },
  { value: 'last_month', label: 'Mês passado' },
];

function getPresetLabel(datePreset) {
  if (!datePreset) return null;
  const found = QUICK_PRESETS.find(p => p.value === datePreset);
  if (found) return found.label;
  if (datePreset === 'custom') return 'Período personalizado';
  if (/^\d{4}-\d{2}$/.test(datePreset)) {
    const [year, month] = datePreset.split('-').map(Number);
    return `${MONTHS[month - 1]} ${year}`;
  }
  return null;
}

export default function ActiveFiltersBadges({
  hasDateFilter,
  datePreset,
  handleClearDateFilters,
  interactionPreset,
  handleClearInteractionFilters,
  filterDdi,
  setFilterDdi,
  filterDdd,
  setFilterDdd,
  blockStatusFilter,
  setBlockStatusFilter,
  selectedTags = [],
  setSelectedTags,
  tagMode = 'OR',
  setTagMode,
  excludedTags = [],
  setExcludedTags,
  total
}) {
  const hasActiveBadges = hasDateFilter || !!interactionPreset || filterDdi || filterDdd || blockStatusFilter || (selectedTags && selectedTags.length > 0) || (excludedTags && excludedTags.length > 0);

  if (!hasActiveBadges) {
    return (
      <div className="flex items-center justify-end px-1">
        <span className="text-xs font-semibold text-gray-400">Total: {total} contatos</span>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-2 px-1">
      <span className="text-xs text-gray-400 font-medium">Filtros ativos:</span>

      {blockStatusFilter && (
        <span className={`inline-flex items-center gap-1.5 pl-3 pr-2 py-1 rounded-full text-xs font-semibold border ${
          blockStatusFilter === 'blocked'
            ? 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300 border-red-200 dark:border-red-700/50'
            : blockStatusFilter === 'unblocked'
            ? 'bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-700/50'
            : 'bg-amber-100 dark:bg-amber-900/30 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-700/50'
        }`}>
          {blockStatusFilter === 'blocked' ? '🚫 Bloqueados' : blockStatusFilter === 'unblocked' ? '✅ Não Bloqueados' : '😴 Em Repouso'}
          <button
            type="button"
            onClick={() => setBlockStatusFilter('')}
            className="ml-0.5 opacity-70 hover:opacity-100 transition-opacity cursor-pointer"
          >
            <FiX size={11} />
          </button>
        </span>
      )}

      {filterDdi && (
        <span className="inline-flex items-center gap-1.5 pl-3 pr-2 py-1 rounded-full text-xs font-semibold bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300 border border-green-200 dark:border-green-700/50">
          {formatDdiOption(filterDdi)}
          <button
            type="button"
            onClick={() => setFilterDdi('')}
            className="ml-0.5 text-green-400 hover:text-green-600 transition-colors cursor-pointer"
          >
            <FiX size={11} />
          </button>
        </span>
      )}

      {filterDdd && (
        <span className="inline-flex items-center gap-1.5 pl-3 pr-2 py-1 rounded-full text-xs font-semibold bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300 border border-green-200 dark:border-green-700/50">
          {formatDddOption(filterDdd)}
          <button
            type="button"
            onClick={() => setFilterDdd('')}
            className="ml-0.5 text-green-400 hover:text-green-600 transition-colors cursor-pointer"
          >
            <FiX size={11} />
          </button>
        </span>
      )}

      {hasDateFilter && (
        <span className="inline-flex items-center gap-1.5 pl-3 pr-2 py-1 rounded-full text-xs font-semibold bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-700/50">
          {datePreset === 'custom' ? 'Período personalizado' : getPresetLabel(datePreset)}
          <button
            id="contacts-date-badge-remove"
            type="button"
            onClick={handleClearDateFilters}
            className="ml-0.5 text-blue-400 hover:text-blue-600 transition-colors cursor-pointer"
          >
            <FiX size={11} />
          </button>
        </span>
      )}

      {interactionPreset && (
        <span className="inline-flex items-center gap-1.5 pl-3 pr-2 py-1 rounded-full text-xs font-semibold bg-indigo-100 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-700/50">
          {getInteractionPresetLabel(interactionPreset)}
          <button
            id="contacts-interaction-badge-remove"
            type="button"
            onClick={handleClearInteractionFilters}
            className="ml-0.5 text-indigo-400 hover:text-indigo-600 transition-colors cursor-pointer"
            title="Remover filtro de interação"
          >
            <FiX size={11} />
          </button>
        </span>
      )}

      {selectedTags && selectedTags.map(tag => (
        <span key={tag} title={tag} className="inline-flex items-center gap-1.5 pl-3 pr-2 py-1 rounded-full text-xs font-semibold bg-purple-100 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-700/50">
          <FiTag size={11} />
          {tag}
          <button
            id={`contacts-tag-badge-remove-${tag}`}
            type="button"
            onClick={() => setSelectedTags(prev => prev.filter(t => t !== tag))}
            className="ml-0.5 text-purple-400 hover:text-purple-600 transition-colors cursor-pointer"
          >
            <FiX size={11} />
          </button>
        </span>
      ))}

      {/* Badge interativo para alternar regra de combinação (E / OU) */}
      {selectedTags && selectedTags.length >= 2 && (
        <button
          id="contacts-tag-mode-toggle-badge"
          type="button"
          onClick={() => setTagMode?.(tagMode === 'AND' ? 'OR' : 'AND')}
          title="Clique para alternar entre 'Todas juntas (E)' e 'Qualquer uma (OU)'"
          className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold border transition-all cursor-pointer shadow-sm ${
            tagMode === 'AND'
              ? 'bg-purple-600 text-white border-purple-500 shadow-purple-900/20 hover:bg-purple-700'
              : 'bg-purple-100 dark:bg-purple-950/60 text-purple-700 dark:text-purple-300 border-purple-300 dark:border-purple-800 hover:bg-purple-200'
          }`}
        >
          <span className="text-[10px] uppercase tracking-wider font-extrabold opacity-75">Regra:</span>
          <span>{tagMode === 'AND' ? 'Todas juntas (E)' : 'Qualquer uma (OU)'}</span>
          <span className="text-[10px] ml-0.5 opacity-80">⇄</span>
        </button>
      )}

      {/* Badges de etiquetas excluídas */}
      {excludedTags && excludedTags.map(tag => (
        <span key={`ex-${tag}`} title={tag} className="inline-flex items-center gap-1.5 pl-3 pr-2 py-1 rounded-full text-xs font-semibold bg-rose-100 dark:bg-rose-900/30 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-700/50">
          <FiTag size={11} />
          <span className="line-through">{tag}</span>
          <button
            id={`contacts-excluded-tag-badge-remove-${tag}`}
            type="button"
            onClick={() => setExcludedTags?.(prev => prev.filter(t => t !== tag))}
            className="ml-0.5 text-rose-400 hover:text-rose-600 transition-colors cursor-pointer"
          >
            <FiX size={11} />
          </button>
        </span>
      ))}

      <span className="ml-auto text-xs font-semibold text-gray-400">
        {total} resultado{total !== 1 ? 's' : ''}
      </span>
    </div>
  );
}
