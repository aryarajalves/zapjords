import React from 'react';
import { FiClock, FiEdit2, FiPlus, FiTrash2 } from 'react-icons/fi';
import { COLUMN_COLORS, formatMinutes, formatSeconds, getCardLiveSeconds } from '../constants';
import TaskCard from './TaskCard';

export default function TaskColumn({
  column,
  totalColumns,
  nowMs,
  isDragOver,
  draggedCardId = null,
  dragOverCardTarget = null,
  onDragOver,
  onDragLeave,
  onDrop,
  onDragStartCard,
  onDragEndCard,
  onDragOverCard,
  onDropOnCard,
  onAddCard,
  onOpenCard,
  onToggleTimer,
  onEditColumn,
  onDeleteColumn,
}) {
  const colorCfg = COLUMN_COLORS[column.color] || COLUMN_COLORS.blue;
  const cards = column.cards || [];
  const totalEstimated = cards.reduce((acc, c) => acc + Number(c.estimated_minutes || 0), 0);
  const totalTracked = cards.reduce((acc, c) => acc + getCardLiveSeconds(c, nowMs), 0);

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        onDragOver(column.id);
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) {
          onDragLeave(column.id);
        }
      }}
      onDrop={(e) => onDrop(e, column.id)}
      data-testid={`task-column-${column.id}`}
      className={`w-80 shrink-0 flex flex-col max-h-full rounded-2xl bg-gray-100/90 dark:bg-slate-900/75 border border-gray-200 dark:border-slate-800 border-t-4 ${colorCfg.border} transition-all ${
        isDragOver ? 'ring-2 ring-blue-500 bg-blue-500/5' : ''
      }`}
    >
      <div className="p-3.5 border-b border-gray-200/80 dark:border-slate-800 shrink-0">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <span className={`w-2.5 h-2.5 rounded-full shrink-0 ${colorCfg.dot}`} />
            <h3 className="text-sm font-bold text-gray-900 dark:text-white truncate">{column.name}</h3>
            <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-gray-200 dark:bg-slate-800 text-gray-700 dark:text-slate-300">
              {cards.length}
            </span>
          </div>

          <div className="flex items-center gap-1 shrink-0">
            <button
              type="button"
              onClick={() => onEditColumn(column)}
              title="Editar coluna"
              aria-label={`Editar coluna ${column.name}`}
              className="p-1.5 rounded-lg text-slate-400 hover:text-blue-400 hover:bg-slate-800/60 transition-colors cursor-pointer"
            >
              <FiEdit2 size={13} />
            </button>
            {totalColumns > 1 && (
              <button
                type="button"
                onClick={() => onDeleteColumn(column)}
                title="Excluir coluna"
                aria-label={`Excluir coluna ${column.name}`}
                className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800/60 transition-colors cursor-pointer"
              >
                <FiTrash2 size={13} />
              </button>
            )}
          </div>
        </div>

        <div className="mt-2 flex items-center gap-3 text-[11px] text-gray-500 dark:text-slate-400">
          <span className="inline-flex items-center gap-1">
            <FiClock size={11} className="text-blue-400" /> Est: <strong className="text-gray-700 dark:text-slate-200">{formatMinutes(totalEstimated)}</strong>
          </span>
          <span className="inline-flex items-center gap-1">
            <FiClock size={11} className="text-emerald-400" /> Real: <strong className="text-gray-700 dark:text-slate-200">{formatSeconds(totalTracked)}</strong>
          </span>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-2.5 min-h-[120px]">
        {cards.length === 0 ? (
          <div className="py-8 text-center text-xs text-gray-400 dark:text-slate-500 border border-dashed border-gray-300 dark:border-slate-700/70 rounded-xl">
            Nenhuma tarefa nesta coluna
          </div>
        ) : (
          cards.map((card) => (
            <TaskCard
              key={card.id}
              card={card}
              nowMs={nowMs}
              onOpen={onOpenCard}
              onToggleTimer={onToggleTimer}
              onDragStart={onDragStartCard}
              onDragEnd={onDragEndCard}
              onDragOverCard={onDragOverCard}
              onDropOnCard={onDropOnCard}
              isDragging={draggedCardId === card.id}
              dropIndicator={
                dragOverCardTarget &&
                dragOverCardTarget.cardId === card.id &&
                draggedCardId !== card.id
                  ? dragOverCardTarget.position
                  : null
              }
            />
          ))
        )}
      </div>

      <div className="p-2.5 border-t border-gray-200/80 dark:border-slate-800 shrink-0">
        <button
          type="button"
          onClick={() => onAddCard(column.id)}
          className="w-full flex items-center justify-center gap-1.5 py-2 rounded-xl text-xs font-semibold text-gray-600 dark:text-slate-300 hover:text-white hover:bg-blue-600/20 border border-dashed border-gray-300 dark:border-slate-700 hover:border-blue-500/50 transition-colors cursor-pointer"
        >
          <FiPlus size={14} /> Adicionar tarefa
        </button>
      </div>
    </div>
  );
}
