import React, { useState } from 'react';
import { FiClock, FiMessageSquare, FiTrash2 } from 'react-icons/fi';
import { formatBrasiliaDateTime } from '../constants';

export default function TaskCardCommentsSection({
  comments,
  commentText,
  setCommentText,
  onSendComment,
  onDeleteComment,
}) {
  const [sending, setSending] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const handleSend = async () => {
    if (!commentText.trim() || sending) return;
    setSending(true);
    try {
      await onSendComment();
    } finally {
      setSending(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!confirmDelete || deleting) return;
    setDeleting(true);
    try {
      await onDeleteComment(confirmDelete.id);
      setConfirmDelete(null);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-2 pt-2 border-t border-slate-800">
      <label className="flex items-center gap-1.5 text-xs font-bold text-slate-300">
        <FiMessageSquare size={13} /> Comentários ({comments.length})
      </label>

      <div className="flex gap-2">
        <input
          type="text"
          value={commentText}
          onChange={(e) => setCommentText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              e.stopPropagation();
              handleSend();
            }
          }}
          placeholder="Escreva um comentário..."
          className="flex-1 px-3 py-1.5 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white"
        />
        <button
          type="button"
          onClick={handleSend}
          disabled={sending || !commentText.trim()}
          className="px-3 py-1.5 rounded-xl text-xs font-bold bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50 cursor-pointer"
        >
          {sending ? 'Enviando...' : 'Comentar'}
        </button>
      </div>

      <div className="space-y-2 max-h-48 overflow-y-auto">
        {comments.map((c) => {
          const formattedDate = formatBrasiliaDateTime(c.created_at);
          return (
            <div
              key={c.id}
              className="p-2.5 rounded-xl bg-slate-800/50 border border-slate-700/60 text-xs flex justify-between items-start gap-2"
            >
              <div className="space-y-1 min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold text-blue-400">{c.author_name}</span>
                  {formattedDate && (
                    <span className="inline-flex items-center gap-1 text-[11px] text-slate-400">
                      <FiClock size={10} /> {formattedDate} (Brasília)
                    </span>
                  )}
                </div>
                <p className="text-slate-200 break-words">{c.content}</p>
              </div>
              <button
                type="button"
                onClick={() => setConfirmDelete(c)}
                title="Excluir comentário"
                aria-label={`Excluir comentário de ${c.author_name}`}
                className="text-slate-500 hover:text-rose-400 cursor-pointer shrink-0 p-1"
              >
                <FiTrash2 size={12} />
              </button>
            </div>
          );
        })}
      </div>

      {confirmDelete && (
        <div className="fixed inset-0 z-[1100] flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-sm rounded-2xl bg-slate-900 border border-slate-700 p-5 space-y-4 shadow-2xl">
            <h4 className="text-sm font-bold text-white">Excluir Comentário</h4>
            <p className="text-xs text-slate-300">
              Tem certeza que deseja excluir o comentário de <strong>{confirmDelete.author_name}</strong>?
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmDelete(null)}
                disabled={deleting}
                className="px-3.5 py-2 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={deleting}
                className="px-3.5 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white disabled:opacity-50 cursor-pointer"
              >
                {deleting ? 'Excluindo...' : 'Excluir comentário'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
