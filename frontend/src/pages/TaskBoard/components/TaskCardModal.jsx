import React, { useState, useEffect, useCallback } from 'react';
import {
  FiCheckSquare,
  FiPause,
  FiPlay,
  FiPlus,
  FiRotateCcw,
  FiTag,
  FiTrash2,
  FiX,
} from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import {
  LABEL_COLORS,
  PRIORITIES,
  formatSeconds,
  getCardLiveSeconds,
} from '../constants';
import TaskCardCommentsSection from './TaskCardCommentsSection';
import TaskCardImagesSection from './TaskCardImagesSection';

export default function TaskCardModal({
  isOpen,
  card,
  defaultColumnId,
  columns,
  teamMembers,
  tools = [],
  nowMs,
  saving,
  onClose,
  onSave,
  onDeleteRequest,
  onControlTimer,
  fetchComments,
  addComment,
  deleteComment,
  onUploadImage,
}) {
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [columnId, setColumnId] = useState('');
  const [priority, setPriority] = useState('medium');
  const [assigneeId, setAssigneeId] = useState('');
  const [toolId, setToolId] = useState('');
  const [estHours, setEstHours] = useState(0);
  const [estMinutes, setEstMinutes] = useState(0);
  const [dueDate, setDueDate] = useState('');
  const [labels, setLabels] = useState([]);
  const [newLabelName, setNewLabelName] = useState('');
  const [newLabelColor, setNewLabelColor] = useState('blue');
  const [checklist, setChecklist] = useState([]);
  const [newCheckText, setNewCheckText] = useState('');
  const [attachments, setAttachments] = useState([]);
  const [uploadingImage, setUploadingImage] = useState(false);
  const [comments, setComments] = useState([]);
  const [commentText, setCommentText] = useState('');

  useEffect(() => {
    if (!isOpen) return;
    if (card) {
      setTitle(card.title || '');
      setDescription(card.description || '');
      setColumnId(String(card.column_id || defaultColumnId || columns[0]?.id || ''));
      setPriority(card.priority || 'medium');
      setAssigneeId(card.assignee_id ? String(card.assignee_id) : '');
      setToolId(card.tool_id ? String(card.tool_id) : '');
      const totalMins = Number(card.estimated_minutes || 0);
      setEstHours(Math.floor(totalMins / 60));
      setEstMinutes(totalMins % 60);
      setDueDate(card.due_date || '');
      setLabels(Array.isArray(card.labels) ? card.labels : []);
      setChecklist(Array.isArray(card.checklist) ? card.checklist : []);
      setAttachments(Array.isArray(card.attachments) ? card.attachments : []);
      fetchComments(card.id).then((res) => setComments(res.items || [])).catch(() => setComments([]));
    } else {
      setTitle('');
      setDescription('');
      setColumnId(String(defaultColumnId || columns[0]?.id || ''));
      setPriority('medium');
      setAssigneeId('');
      setToolId('');
      setEstHours(0);
      setEstMinutes(0);
      setDueDate('');
      setLabels([]);
      setChecklist([]);
      setAttachments([]);
      setComments([]);
    }
    setCommentText('');
  }, [isOpen, card, defaultColumnId, columns]); // eslint-disable-line react-hooks/exhaustive-deps

  const uploadImageFile = useCallback(async (file) => {
    if (!file || !onUploadImage) return;
    setUploadingImage(true);
    try {
      const uploaded = await onUploadImage(file);
      if (uploaded) {
        setAttachments((prev) => [...prev, uploaded]);
      }
    } finally {
      setUploadingImage(false);
    }
  }, [onUploadImage]);

  useEffect(() => {
    if (!isOpen || !onUploadImage) return undefined;
    const handlePaste = (e) => {
      const items = Array.from(e.clipboardData?.items || []);
      const imgItem = items.find((item) => item.type && item.type.startsWith('image/'));
      const rawFile = imgItem ? imgItem.getAsFile() : Array.from(e.clipboardData?.files || []).find((f) => f.type && f.type.startsWith('image/'));
      if (!rawFile) return;

      e.preventDefault();
      const ext = (rawFile.type.split('/')[1] || 'png').replace('jpeg', 'jpg');
      const namedFile = rawFile.name && rawFile.name !== 'image.png'
        ? rawFile
        : new File([rawFile], `print-${Date.now()}.${ext}`, { type: rawFile.type || 'image/png' });
      uploadImageFile(namedFile);
    };
    window.addEventListener('paste', handlePaste);
    return () => window.removeEventListener('paste', handlePaste);
  }, [isOpen, onUploadImage, uploadImageFile]);

  if (!isOpen) return null;

  const handleAddLabel = () => {
    const clean = newLabelName.trim();
    if (!clean) return;
    setLabels((prev) => [...prev, { id: `lbl-${Date.now()}`, name: clean.slice(0, 30), color: newLabelColor }]);
    setNewLabelName('');
  };

  const handleAddCheckItem = () => {
    const clean = newCheckText.trim();
    if (!clean) return;
    setChecklist((prev) => [...prev, { id: `chk-${Date.now()}`, text: clean.slice(0, 200), done: false }]);
    setNewCheckText('');
  };

  const handleImageFileChange = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    await uploadImageFile(file);
  };

  const handleSubmit = async (e) => {
    if (e && e.preventDefault) e.preventDefault();
    if (!title.trim() || !columnId) return;
    const totalEstimated = Math.max(0, Number(estHours || 0) * 60 + Number(estMinutes || 0));
    await onSave({
      column_id: Number(columnId),
      title: title.trim(),
      description,
      priority,
      estimated_minutes: totalEstimated,
      due_date: dueDate || null,
      clear_due_date: !dueDate,
      assignee_id: assigneeId ? Number(assigneeId) : null,
      clear_assignee: !assigneeId,
      tool_id: toolId ? Number(toolId) : null,
      clear_tool: !toolId,
      labels,
      checklist,
      attachments: attachments.map(({ id, name, url }) => ({ id, name, url })),
    });
  };

  const handleSendComment = async () => {
    if (!card || !commentText.trim()) return;
    try {
      const created = await addComment(card.id, commentText.trim());
      setComments((prev) => [created, ...prev]);
      setCommentText('');
    } catch (err) {
      toast.error(err.message || 'Erro ao comentar.');
    }
  };

  const handleDeleteComment = async (commentId) => {
    if (!card) return;
    try {
      await deleteComment(card.id, commentId);
      setComments((p) => p.filter((x) => x.id !== commentId));
    } catch (err) {
      toast.error(err.message || 'Erro ao excluir comentário.');
    }
  };

  const isRunning = Boolean(card?.timer_started_at);
  const liveSeconds = card ? getCardLiveSeconds(card, nowMs) : 0;

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="w-full max-w-3xl max-h-[90vh] flex flex-col rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800 shrink-0">
          <h3 className="text-base font-bold text-white">
            {card ? 'Editar Tarefa' : 'Nova Tarefa'}
          </h3>
          <button type="button" onClick={onClose} aria-label="Cancelar" className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer">
            <FiX size={18} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="md:col-span-2">
              <label className="block text-xs font-bold text-slate-300 mb-1">Título *</label>
              <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required placeholder="O que precisa ser feito?" className="w-full px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-sm text-white focus:outline-none focus:border-blue-500" />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-300 mb-1">Coluna</label>
              <select value={columnId} onChange={(e) => setColumnId(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-sm text-white focus:outline-none focus:border-blue-500">
                {columns.map((c) => <option key={c.id} value={String(c.id)}>{c.name}</option>)}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-300 mb-1">Descrição</label>
            <textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Detalhes técnicos, passos para reproduzir, links ou observações..." className="w-full px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white focus:outline-none focus:border-blue-500" />
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
            <div>
              <label className="block text-xs font-bold text-slate-300 mb-1">Prioridade</label>
              <select value={priority} onChange={(e) => setPriority(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white">
                {Object.entries(PRIORITIES).map(([k, cfg]) => <option key={k} value={k}>{cfg.label}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-300 mb-1">Responsável</label>
              <select value={assigneeId} onChange={(e) => setAssigneeId(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white">
                <option value="">Sem responsável</option>
                {teamMembers.map((m) => <option key={m.id} value={String(m.id)}>{m.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-300 mb-1">Ferramenta</label>
              <select value={toolId} onChange={(e) => setToolId(e.target.value)} aria-label="Ferramenta" className="w-full px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white">
                <option value="">Sem ferramenta</option>
                {tools.map((t) => <option key={t.id} value={String(t.id)}>{t.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-300 mb-1">Estimativa (h / min)</label>
              <div className="flex gap-1.5">
                <input type="number" min={0} max={999} value={estHours} onChange={(e) => setEstHours(e.target.value)} className="w-1/2 px-2 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white" title="Horas" />
                <input type="number" min={0} max={59} value={estMinutes} onChange={(e) => setEstMinutes(e.target.value)} className="w-1/2 px-2 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white" title="Minutos" />
              </div>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-300 mb-1">Prazo</label>
              <input type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white" />
            </div>
          </div>

          {card && (
            <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl bg-slate-800/70 border border-slate-700">
              <div>
                <p className="text-[11px] font-bold text-slate-400 uppercase">Cronômetro de Tempo Real</p>
                <p className="text-lg font-mono font-bold text-emerald-400">{formatSeconds(liveSeconds)}</p>
              </div>
              <div className="flex items-center gap-2">
                <button type="button" onClick={() => onControlTimer(card.id, isRunning ? 'pause' : 'start')} className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold cursor-pointer ${isRunning ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40' : 'bg-emerald-600 text-white'}`}>
                  {isRunning ? <FiPause size={13} /> : <FiPlay size={13} />} {isRunning ? 'Pausar' : 'Iniciar'}
                </button>
                <button type="button" onClick={() => onControlTimer(card.id, 'reset')} className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl text-xs font-bold bg-slate-700 hover:bg-slate-600 text-slate-200 cursor-pointer">
                  <FiRotateCcw size={13} /> Zerar
                </button>
              </div>
            </div>
          )}

          {/* Etiquetas */}
          <div className="space-y-2">
            <label className="flex items-center gap-1.5 text-xs font-bold text-slate-300"><FiTag size={13} /> Etiquetas</label>
            <div className="flex flex-wrap gap-1.5">
              {labels.map((lbl, idx) => {
                const c = LABEL_COLORS.find((x) => x.id === lbl.color) || LABEL_COLORS[0];
                return (
                  <span key={lbl.id || idx} className={`inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-0.5 rounded-full border ${c.cls}`}>
                    {lbl.name}
                    <button type="button" onClick={() => setLabels((p) => p.filter((_, i) => i !== idx))} className="hover:text-white cursor-pointer"><FiX size={11} /></button>
                  </span>
                );
              })}
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={newLabelName}
                onChange={(e) => setNewLabelName(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    e.stopPropagation();
                    handleAddLabel();
                  }
                }}
                maxLength={30}
                placeholder="Nova etiqueta (ex: Bug, Frontend)"
                className="flex-1 px-3 py-1.5 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white"
              />
              <select value={newLabelColor} onChange={(e) => setNewLabelColor(e.target.value)} className="px-2.5 py-1.5 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white">
                {LABEL_COLORS.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
              </select>
              <button type="button" onClick={handleAddLabel} className="px-3 py-1.5 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-white border border-slate-700 cursor-pointer">
                <FiPlus size={13} />
              </button>
            </div>
          </div>

          {/* Checklist */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-1.5 text-xs font-bold text-slate-300"><FiCheckSquare size={13} /> Checklist de Subtarefas</label>
              {checklist.length > 0 && (
                <span className="text-[11px] font-bold text-blue-400">
                  {checklist.filter((i) => i.done).length}/{checklist.length} ({Math.round((checklist.filter((i) => i.done).length / checklist.length) * 100)}%)
                </span>
              )}
            </div>
            {checklist.length > 0 && (
              <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-blue-500 to-emerald-400 transition-all duration-300"
                  style={{ width: `${Math.round((checklist.filter((i) => i.done).length / checklist.length) * 100)}%` }}
                />
              </div>
            )}
            <div className="space-y-1.5">
              {checklist.map((item, idx) => (
                <div key={item.id || idx} className="flex items-center justify-between gap-2 px-3 py-1.5 rounded-xl bg-slate-800/60 border border-slate-700/70">
                  <label className="flex items-center gap-2 text-xs text-slate-200 cursor-pointer flex-1">
                    <input type="checkbox" checked={Boolean(item.done)} onChange={() => setChecklist((p) => p.map((x, i) => (i === idx ? { ...x, done: !x.done } : x)))} />
                    <span className={item.done ? 'line-through text-slate-500' : ''}>{item.text}</span>
                  </label>
                  <button type="button" onClick={() => setChecklist((p) => p.filter((_, i) => i !== idx))} className="text-slate-400 hover:text-rose-400 cursor-pointer"><FiTrash2 size={12} /></button>
                </div>
              ))}
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={newCheckText}
                onChange={(e) => setNewCheckText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    e.stopPropagation();
                    handleAddCheckItem();
                  }
                }}
                maxLength={200}
                placeholder="Adicionar item ao checklist..."
                className="flex-1 px-3 py-1.5 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white"
              />
              <button type="button" onClick={handleAddCheckItem} className="px-3 py-1.5 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-white border border-slate-700 cursor-pointer"><FiPlus size={13} /></button>
            </div>
          </div>

          <TaskCardImagesSection
            attachments={attachments}
            uploadingImage={uploadingImage}
            onImageFileChange={handleImageFileChange}
            onRemoveAttachment={(idx) => setAttachments((p) => p.filter((_, i) => i !== idx))}
          />

          {card && (
            <TaskCardCommentsSection
              comments={comments}
              commentText={commentText}
              setCommentText={setCommentText}
              onSendComment={handleSendComment}
              onDeleteComment={handleDeleteComment}
            />
          )}

          <div className="flex items-center justify-between pt-3 border-t border-slate-800">
            {card ? (
              <button type="button" onClick={() => onDeleteRequest(card)} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-rose-500/15 hover:bg-rose-500/25 text-rose-400 border border-rose-500/30 cursor-pointer">
                <FiTrash2 size={13} /> Excluir Tarefa
              </button>
            ) : <div />}

            <div className="flex items-center gap-2">
              <button type="button" onClick={onClose} className="px-4 py-2 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer">
                Cancelar
              </button>
              <button type="button" onClick={handleSubmit} disabled={saving || !title.trim()} className="px-4 py-2 rounded-xl text-xs font-bold bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50 cursor-pointer">
                {saving ? 'Salvando...' : card ? 'Salvar Alterações' : 'Criar Tarefa'}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
