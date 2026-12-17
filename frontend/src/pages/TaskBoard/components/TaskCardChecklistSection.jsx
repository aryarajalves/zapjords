import React, { useEffect, useRef, useState } from 'react';
import { FiCheck, FiCheckSquare, FiCopy, FiEdit2, FiPlus, FiTrash2 } from 'react-icons/fi';
import { toast } from 'react-hot-toast';

const MAX_ITEM_LENGTH = 200;

function GripIcon() {
  return (
    <svg
      width="12"
      height="12"
      viewBox="0 0 12 12"
      fill="currentColor"
      aria-hidden="true"
      className="shrink-0"
    >
      <circle cx="3.5" cy="2.5" r="1" />
      <circle cx="8.5" cy="2.5" r="1" />
      <circle cx="3.5" cy="6" r="1" />
      <circle cx="8.5" cy="6" r="1" />
      <circle cx="3.5" cy="9.5" r="1" />
      <circle cx="8.5" cy="9.5" r="1" />
    </svg>
  );
}

export default function TaskCardChecklistSection({
  checklist,
  setChecklist,
  newCheckText,
  setNewCheckText,
  onAddItem,
}) {
  const textareaRef = useRef(null);
  const [draggedIdx, setDraggedIdx] = useState(null);
  const [dropTarget, setDropTarget] = useState(null); // { index, position: 'before' | 'after' }
  const [editingIdx, setEditingIdx] = useState(null);
  const [editText, setEditText] = useState('');
  const [copiedIdx, setCopiedIdx] = useState(null);
  const copiedTimerRef = useRef(null);
  const editRef = useRef(null);

  useEffect(() => () => clearTimeout(copiedTimerRef.current), []);

  useEffect(() => {
    const el = editRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 144)}px`;
  }, [editText, editingIdx]);

  const startEdit = (idx) => {
    setEditingIdx(idx);
    setEditText(checklist[idx]?.text || '');
  };

  const cancelEdit = () => {
    setEditingIdx(null);
    setEditText('');
  };

  const saveEdit = () => {
    if (editingIdx === null) return;
    const text = editText.trim().slice(0, MAX_ITEM_LENGTH);
    if (!text) {
      toast.error('O item não pode ficar vazio.');
      return;
    }
    const idx = editingIdx;
    setChecklist((p) => p.map((x, i) => (i === idx ? { ...x, text } : x)));
    cancelEdit();
  };

  const handleCopy = async (idx, text) => {
    try {
      await navigator.clipboard.writeText(text || '');
      setCopiedIdx(idx);
      clearTimeout(copiedTimerRef.current);
      copiedTimerRef.current = setTimeout(() => setCopiedIdx(null), 1500);
      toast.success('Texto copiado!');
    } catch {
      toast.error('Não foi possível copiar o texto.');
    }
  };

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    const nextHeight = Math.min(el.scrollHeight, 144);
    el.style.height = `${nextHeight}px`;
    el.style.overflowY = el.scrollHeight > 144 ? 'auto' : 'hidden';
  }, [newCheckText]);

  const resetDrag = () => {
    setDraggedIdx(null);
    setDropTarget(null);
  };

  const handleDragStart = (e, idx) => {
    cancelEdit();
    setDraggedIdx(idx);
    if (e.dataTransfer) {
      e.dataTransfer.effectAllowed = 'move';
      e.dataTransfer.setData('text/plain', String(idx));
    }
  };

  const handleDragOver = (e, idx) => {
    e.preventDefault();
    e.stopPropagation();
    if (draggedIdx === null || draggedIdx === idx) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const midY = rect.top + rect.height / 2;
    const position = e.clientY < midY ? 'before' : 'after';
    setDropTarget((prev) =>
      prev && prev.index === idx && prev.position === position ? prev : { index: idx, position }
    );
  };

  const handleDrop = (e, targetIdx) => {
    e.preventDefault();
    e.stopPropagation();
    const fromIdx = draggedIdx;
    const position =
      dropTarget && dropTarget.index === targetIdx ? dropTarget.position : 'before';
    resetDrag();

    if (fromIdx === null || fromIdx === targetIdx) return;

    setChecklist((prev) => {
      if (fromIdx < 0 || fromIdx >= prev.length) return prev;
      const next = [...prev];
      const [moved] = next.splice(fromIdx, 1);
      const adjustedTargetIdx = fromIdx < targetIdx ? targetIdx - 1 : targetIdx;
      const insertAt = position === 'after' ? adjustedTargetIdx + 1 : adjustedTargetIdx;
      next.splice(Math.max(0, Math.min(insertAt, next.length)), 0, moved);
      return next;
    });
  };

  const doneCount = checklist.filter((i) => i.done).length;
  const percent = checklist.length > 0 ? Math.round((doneCount / checklist.length) * 100) : 0;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <label className="flex items-center gap-1.5 text-xs font-bold text-slate-300">
          <FiCheckSquare size={13} /> Checklist de Subtarefas
        </label>
        <div className="flex items-center gap-2">
          {checklist.length > 1 && (
            <span className="text-[10px] text-slate-500">Arraste para reordenar</span>
          )}
          {checklist.length > 0 && (
            <span className="text-[11px] font-bold text-blue-400">
              {doneCount}/{checklist.length} ({percent}%)
            </span>
          )}
        </div>
      </div>

      {checklist.length > 0 && (
        <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
          <div
            className="h-full rounded-full bg-gradient-to-r from-blue-500 to-emerald-400 transition-all duration-300"
            style={{ width: `${percent}%` }}
          />
        </div>
      )}

      <div className="space-y-1.5" data-testid="checklist-items-list">
        {checklist.map((item, idx) => {
          const isDragging = draggedIdx === idx;
          const isEditing = editingIdx === idx;
          const indicator =
            dropTarget && dropTarget.index === idx && draggedIdx !== idx
              ? dropTarget.position
              : null;

          return (
            <div
              key={item.id || idx}
              draggable={!isEditing}
              onDragStart={(e) => handleDragStart(e, idx)}
              onDragOver={(e) => handleDragOver(e, idx)}
              onDrop={(e) => handleDrop(e, idx)}
              onDragEnd={resetDrag}
              data-testid={`checklist-item-${idx}`}
              className={`relative flex items-start justify-between gap-2 px-3 py-2 rounded-xl bg-slate-800/60 border border-slate-700/70 transition-all ${
                isDragging ? 'opacity-40 scale-[0.99]' : 'hover:border-slate-600'
              }`}
            >
              {indicator === 'before' && (
                <div
                  data-testid={`checklist-drop-before-${idx}`}
                  className="absolute -top-1 left-2 right-2 h-0.5 rounded-full bg-blue-500 shadow-[0_0_6px_rgba(59,130,246,0.9)] pointer-events-none"
                />
              )}
              {indicator === 'after' && (
                <div
                  data-testid={`checklist-drop-after-${idx}`}
                  className="absolute -bottom-1 left-2 right-2 h-0.5 rounded-full bg-blue-500 shadow-[0_0_6px_rgba(59,130,246,0.9)] pointer-events-none"
                />
              )}

              <span
                title="Arraste para reordenar"
                className="mt-0.5 text-slate-500 hover:text-slate-300 cursor-grab active:cursor-grabbing shrink-0"
              >
                <GripIcon />
              </span>

              {isEditing ? (
                <div className="flex-1 min-w-0 space-y-1">
                  <textarea
                    ref={editRef}
                    autoFocus
                    rows={1}
                    value={editText}
                    maxLength={MAX_ITEM_LENGTH}
                    onChange={(e) => setEditText(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        e.stopPropagation();
                        saveEdit();
                      } else if (e.key === 'Escape') {
                        e.preventDefault();
                        e.stopPropagation();
                        cancelEdit();
                      }
                    }}
                    data-testid={`checklist-edit-textarea-${idx}`}
                    className="w-full px-2 py-1 rounded-lg bg-slate-900 border border-blue-500 text-xs text-white leading-relaxed resize-none overflow-y-auto max-h-36 whitespace-pre-wrap break-words [overflow-wrap:anywhere] focus:outline-none"
                  />
                  <div className="flex items-center justify-between text-[10px] px-0.5">
                    <span className="text-slate-500">Enter salva · Esc cancela · Shift+Enter quebra linha</span>
                    <span className={editText.length >= MAX_ITEM_LENGTH ? 'font-semibold text-rose-400' : 'text-slate-500'}>
                      {editText.length}/{MAX_ITEM_LENGTH}
                    </span>
                  </div>
                </div>
              ) : (
              <label className="flex items-start gap-2 text-xs text-slate-200 cursor-pointer flex-1 min-w-0">
                <input
                  type="checkbox"
                  checked={Boolean(item.done)}
                  onChange={() =>
                    setChecklist((p) => p.map((x, i) => (i === idx ? { ...x, done: !x.done } : x)))
                  }
                  className="mt-0.5 shrink-0"
                />
                <span
                  className={`min-w-0 flex-1 whitespace-pre-wrap break-words [overflow-wrap:anywhere] leading-relaxed ${
                    item.done ? 'line-through text-slate-500' : ''
                  }`}
                >
                  {item.text}
                </span>
              </label>
              )}

              {!isEditing && (
                <>
                  <button
                    type="button"
                    onClick={() => handleCopy(idx, item.text)}
                    aria-label={`Copiar item ${item.text}`}
                    title={copiedIdx === idx ? 'Copiado!' : 'Copiar texto'}
                    className={`mt-0.5 cursor-pointer shrink-0 ${
                      copiedIdx === idx ? 'text-emerald-400' : 'text-slate-400 hover:text-blue-400'
                    }`}
                  >
                    {copiedIdx === idx ? <FiCheck size={12} /> : <FiCopy size={12} />}
                  </button>
                  <button
                    type="button"
                    onClick={() => startEdit(idx)}
                    aria-label={`Editar item ${item.text}`}
                    title="Editar texto"
                    className="mt-0.5 text-slate-400 hover:text-amber-400 cursor-pointer shrink-0"
                  >
                    <FiEdit2 size={12} />
                  </button>
                </>
              )}

              <button
                type="button"
                onClick={() => {
                  cancelEdit();
                  setChecklist((p) => p.filter((_, i) => i !== idx));
                }}
                aria-label={`Remover item ${item.text}`}
                className="mt-0.5 text-slate-400 hover:text-rose-400 cursor-pointer shrink-0"
              >
                <FiTrash2 size={12} />
              </button>
            </div>
          );
        })}
      </div>

      <div className="space-y-1">
        <div className="flex items-end gap-2">
          <textarea
            ref={textareaRef}
            rows={1}
            value={newCheckText}
            onChange={(e) => setNewCheckText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                e.stopPropagation();
                onAddItem();
              }
            }}
            maxLength={200}
            placeholder="Adicionar item ao checklist..."
            data-testid="checklist-new-textarea"
            className="flex-1 min-w-0 px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white leading-relaxed resize-none overflow-hidden max-h-36 whitespace-pre-wrap break-words [overflow-wrap:anywhere] focus:outline-none focus:border-blue-500"
          />
          <button
            type="button"
            onClick={onAddItem}
            aria-label="Adicionar item ao checklist"
            className="h-[34px] px-3 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-white border border-slate-700 cursor-pointer shrink-0 flex items-center justify-center"
          >
            <FiPlus size={13} />
          </button>
        </div>
        <div className="flex items-center justify-between px-1 text-[10px]">
          <span className="text-slate-500">Enter adiciona · Shift+Enter quebra linha</span>
          <span
            data-testid="checklist-char-counter"
            className={
              newCheckText.length >= 200
                ? 'font-semibold text-rose-400'
                : newCheckText.length >= 170
                  ? 'font-semibold text-amber-400'
                  : 'text-slate-500'
            }
          >
            {newCheckText.length}/200 caracteres
          </span>
        </div>
      </div>
    </div>
  );
}
