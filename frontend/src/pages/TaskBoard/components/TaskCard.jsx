import React from 'react';
import {
  FiCalendar,
  FiCheckSquare,
  FiClock,
  FiMessageSquare,
  FiPaperclip,
  FiPause,
  FiPlay,
  FiTool,
  FiUser,
} from 'react-icons/fi';
import {
  COLUMN_COLORS,
  LABEL_COLORS,
  PRIORITIES,
  formatMinutes,
  formatSeconds,
  getCardLiveSeconds,
  getDueDateStatus,
} from '../constants';

export default function TaskCard({
  card,
  nowMs,
  onOpen,
  onToggleTimer,
  onDragStart,
  onDragEnd,
  onDragOverCard,
  onDropOnCard,
  isDragging = false,
  dropIndicator = null,
}) {
  const priorityCfg = PRIORITIES[card.priority] || PRIORITIES.medium;
  const dueStatus = getDueDateStatus(card.due_date);
  const isRunning = Boolean(card.timer_started_at);
  const liveSeconds = getCardLiveSeconds(card, nowMs);

  const checklist = Array.isArray(card.checklist) ? card.checklist : [];
  const doneCount = checklist.filter((item) => item.done).length;
  const progressPercent = checklist.length > 0 ? Math.round((doneCount / checklist.length) * 100) : 0;
  const progressBarColor =
    progressPercent === 100
      ? 'bg-emerald-500'
      : progressPercent >= 50
        ? 'bg-gradient-to-r from-blue-500 to-emerald-400'
        : progressPercent > 0
          ? 'bg-blue-500'
          : 'bg-slate-500';
  const progressTextColor =
    progressPercent === 100
      ? 'text-emerald-400'
      : progressPercent >= 50
        ? 'text-blue-400'
        : 'text-slate-400';
  const labels = Array.isArray(card.labels) ? card.labels : [];
  const attachments = Array.isArray(card.attachments) ? card.attachments : [];

  return (
    <div
      draggable
      onDragStart={(e) => {
        if (e.dataTransfer) {
          e.dataTransfer.effectAllowed = 'move';
          e.dataTransfer.setData('text/plain', String(card.id));
        }
        onDragStart(e, card);
      }}
      onDragEnd={() => {
        if (onDragEnd) onDragEnd();
      }}
      onDragOver={(e) => {
        e.preventDefault();
        e.stopPropagation();
        if (!onDragOverCard) return;
        const rect = e.currentTarget.getBoundingClientRect();
        const midY = rect.top + rect.height / 2;
        const pos = e.clientY < midY ? 'before' : 'after';
        onDragOverCard(card, pos);
      }}
      onDrop={(e) => {
        e.preventDefault();
        e.stopPropagation();
        if (onDropOnCard) onDropOnCard(e, card);
      }}
      onClick={() => onOpen(card)}
      data-testid={`task-card-${card.id}`}
      className={`relative group rounded-xl p-3 bg-white dark:bg-slate-800/90 border border-gray-200 dark:border-slate-700/80 hover:border-blue-500/50 shadow-sm hover:shadow-md transition-all cursor-pointer select-none ${priorityCfg.ring} ${
        isDragging ? 'opacity-40 scale-[0.98]' : ''
      }`}
    >
      {dropIndicator === 'before' && (
        <div
          data-testid={`task-card-drop-before-${card.id}`}
          className="absolute -top-1.5 left-1 right-1 h-1 rounded-full bg-blue-500 shadow-[0_0_8px_rgba(59,130,246,0.8)] pointer-events-none z-10"
        />
      )}
      {dropIndicator === 'after' && (
        <div
          data-testid={`task-card-drop-after-${card.id}`}
          className="absolute -bottom-1.5 left-1 right-1 h-1 rounded-full bg-blue-500 shadow-[0_0_8px_rgba(59,130,246,0.8)] pointer-events-none z-10"
        />
      )}
      {labels.length > 0 && (
        <div className="flex flex-wrap gap-1 mb-2">
          {labels.map((lbl, idx) => {
            const colorObj = LABEL_COLORS.find((c) => c.id === lbl.color) || LABEL_COLORS[0];
            return (
              <span
                key={lbl.id || idx}
                className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${colorObj.cls}`}
              >
                {lbl.name}
              </span>
            );
          })}
        </div>
      )}

      <div className="flex items-start justify-between gap-2">
        <h4 className="text-sm font-semibold text-gray-900 dark:text-slate-100 leading-snug line-clamp-2">
          {card.title}
        </h4>
        <span className={`shrink-0 text-[10px] font-bold px-2 py-0.5 rounded-md border ${priorityCfg.badge}`}>
          {priorityCfg.label}
        </span>
      </div>

      {card.description && (
        <p className="mt-1.5 text-xs text-gray-500 dark:text-slate-400 line-clamp-2">
          {card.description}
        </p>
      )}

      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        {card.tool_name && (
          <span
            className={`inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-md border ${
              (COLUMN_COLORS[card.tool_color] || COLUMN_COLORS.indigo).badge
            }`}
          >
            <FiTool size={10} /> {card.tool_name}
          </span>
        )}

        {dueStatus && (
          <span className={`inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-md border ${dueStatus.cls}`}>
            <FiCalendar size={10} /> {dueStatus.label}
          </span>
        )}

        {card.estimated_minutes > 0 && (
          <span className="inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-md bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20">
            <FiClock size={10} /> Est: {formatMinutes(card.estimated_minutes)}
          </span>
        )}

        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onToggleTimer(card.id, isRunning ? 'pause' : 'start');
          }}
          title={isRunning ? 'Pausar cronômetro' : 'Iniciar cronômetro'}
          data-testid={`timer-toggle-${card.id}`}
          className={`inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-md border transition-colors cursor-pointer ${
            isRunning
              ? 'bg-emerald-500/20 text-emerald-400 border-emerald-500/40 animate-pulse'
              : 'bg-slate-100 dark:bg-slate-700/60 text-slate-600 dark:text-slate-300 border-slate-300 dark:border-slate-600 hover:border-emerald-500/50'
          }`}
        >
          {isRunning ? <FiPause size={10} /> : <FiPlay size={10} />}
          <span>{formatSeconds(liveSeconds)}</span>
        </button>
      </div>

      {checklist.length > 0 && (
        <div className="mt-2.5 space-y-1">
          <div className="flex items-center justify-between text-[10px] font-bold">
            <span className="text-slate-400">Progresso</span>
            <span className={progressTextColor}>{progressPercent}%</span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-gray-200 dark:bg-slate-700/80 overflow-hidden">
            <div
              data-testid={`task-card-progress-${card.id}`}
              className={`h-full rounded-full transition-all duration-300 ${progressBarColor}`}
              style={{ width: `${progressPercent}%` }}
            />
          </div>
        </div>
      )}

      <div className="mt-2.5 pt-2 border-t border-gray-100 dark:border-slate-700/60 flex items-center justify-between text-[11px] text-gray-500 dark:text-slate-400">
        <div className="flex items-center gap-2.5">
          {checklist.length > 0 && (
            <span className={`inline-flex items-center gap-1 ${doneCount === checklist.length ? 'text-emerald-400 font-semibold' : ''}`}>
              <FiCheckSquare size={12} /> {doneCount}/{checklist.length}
            </span>
          )}
          {attachments.length > 0 && (
            <span className="inline-flex items-center gap-1">
              <FiPaperclip size={12} /> {attachments.length}
            </span>
          )}
          {card.comments_count > 0 && (
            <span className="inline-flex items-center gap-1">
              <FiMessageSquare size={12} /> {card.comments_count}
            </span>
          )}
        </div>

        {card.assignee_name && (
          <span className="inline-flex items-center gap-1 max-w-[120px] truncate text-slate-300" title={card.assignee_name}>
            <FiUser size={11} className="shrink-0 text-blue-400" />
            <span className="truncate">{card.assignee_name.split(' ')[0]}</span>
          </span>
        )}
      </div>
    </div>
  );
}
