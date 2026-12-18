import React, { useState } from 'react';
import { FiCheckCircle, FiExternalLink, FiImage, FiLink, FiTrash2, FiUpload } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { resolveUrl } from '../../../config';
import { isSafeHttpUrl } from '../constants';

export default function TaskCardImagesSection({
  attachments,
  uploadingImage,
  onImageFileChange,
  onRemoveAttachment,
  onUpdateAttachment,
  checklist = [],
  highlightedCheckId = null,
  onHoverCheckId,
}) {
  const [confirmRemove, setConfirmRemove] = useState(null);

  const handleConfirmRemove = () => {
    if (!confirmRemove) return;
    onRemoveAttachment(confirmRemove.idx);
    setConfirmRemove(null);
    toast.success('Imagem removida da lista!');
  };

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <label className="flex items-center gap-1.5 text-xs font-bold text-slate-300">
            <FiImage size={13} /> Imagens Anexadas ({attachments.length})
          </label>
          <p className="text-[11px] text-slate-400">
            Você também pode colar um print com <kbd className="px-1.5 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-200 font-mono text-[10px]">Ctrl+V</kbd>
          </p>
        </div>
        <label
          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-white border border-slate-700 cursor-pointer transition-colors ${
            uploadingImage ? 'opacity-60 pointer-events-none' : ''
          }`}
        >
          <FiUpload size={13} />
          <span>{uploadingImage ? 'Enviando imagem...' : 'Enviar imagem do computador'}</span>
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif"
            onChange={onImageFileChange}
            disabled={uploadingImage}
            data-testid="task-image-upload-input"
            className="hidden"
          />
        </label>
      </div>

      {attachments.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
          {attachments.map((att, idx) => {
            const safe = isSafeHttpUrl(att.url);
            const imgSrc = att.previewUrl || (safe ? resolveUrl(att.url) : '');
            const linkHref = safe ? resolveUrl(att.url) : imgSrc;
            const linkedIdx = att.checklist_item_id
              ? checklist.findIndex((c) => c.id === att.checklist_item_id)
              : -1;
            const linkedItem = linkedIdx >= 0 ? checklist[linkedIdx] : null;
            const isResolved = Boolean(att.resolved || linkedItem?.done);
            const isCrossHighlighted = Boolean(
              highlightedCheckId && att.checklist_item_id && highlightedCheckId === att.checklist_item_id
            );

            return (
              <div
                key={att.id || idx}
                data-testid={`task-image-card-${idx}`}
                onMouseEnter={() => linkedItem && onHoverCheckId?.(linkedItem.id)}
                onMouseLeave={() => linkedItem && onHoverCheckId?.(null)}
                className={`group relative rounded-xl overflow-hidden border transition-all ${
                  isCrossHighlighted
                    ? 'bg-slate-800/90 border-cyan-400 ring-2 ring-cyan-400/50 shadow-[0_0_16px_rgba(34,211,238,0.2)]'
                    : isResolved
                      ? 'bg-emerald-950/30 border-emerald-400/80 shadow-[0_0_16px_rgba(16,185,129,0.2)]'
                      : 'bg-slate-800/80 border-slate-700'
                }`}
              >
                {isResolved && (
                  <span className="absolute top-2 left-2 z-10 inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500 text-slate-950 text-[10px] font-black shadow-lg">
                    ✅ Resolvida
                  </span>
                )}
                {imgSrc && (
                  <a href={linkHref} target="_blank" rel="noopener noreferrer" className="block aspect-video bg-slate-950 overflow-hidden">
                    <img
                      src={imgSrc}
                      alt={att.name}
                      loading="lazy"
                      decoding="async"
                      className={`w-full h-full object-cover group-hover:scale-105 transition-transform ${isResolved ? 'opacity-85' : ''}`}
                    />
                  </a>
                )}
                <div className="px-2.5 py-1.5 flex items-center justify-between gap-1 text-[11px]">
                  <span className="text-slate-300 truncate" title={att.name}>{att.name}</span>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {onUpdateAttachment && (
                      <button
                        type="button"
                        data-testid={`task-image-resolve-btn-${idx}`}
                        onClick={() => onUpdateAttachment(idx, { resolved: !isResolved })}
                        className={`cursor-pointer transition-colors ${
                          isResolved ? 'text-emerald-400 hover:text-emerald-300' : 'text-slate-400 hover:text-emerald-400'
                        }`}
                        title={isResolved ? 'Desmarcar como resolvida' : 'Marcar print como resolvido'}
                        aria-label={isResolved ? `Desmarcar imagem ${att.name} como resolvida` : `Marcar imagem ${att.name} como resolvida`}
                      >
                        <FiCheckCircle size={12} />
                      </button>
                    )}
                    {linkHref && (
                      <a href={linkHref} target="_blank" rel="noopener noreferrer" className="text-blue-400 hover:text-blue-300" title="Abrir imagem">
                        <FiExternalLink size={11} />
                      </a>
                    )}
                    <button
                      type="button"
                      onClick={() => setConfirmRemove({ idx, name: att.name })}
                      className="text-slate-400 hover:text-rose-400 cursor-pointer"
                      title="Remover imagem"
                      aria-label={`Remover imagem ${att.name}`}
                    >
                      <FiTrash2 size={11} />
                    </button>
                  </div>
                </div>
                {onUpdateAttachment && checklist.length > 0 && (
                  <div className="px-2.5 pb-2 pt-0.5">
                    <div className="flex items-center gap-1.5 px-2 py-1 rounded-lg bg-slate-900/80 border border-slate-700/80">
                      <FiLink size={10} className={linkedItem ? 'text-cyan-400 shrink-0' : 'text-slate-500 shrink-0'} />
                      <select
                        aria-label={`Vincular checklist à imagem ${att.name}`}
                        data-testid={`task-image-link-select-${idx}`}
                        value={linkedItem ? linkedItem.id : ''}
                        onChange={(e) => onUpdateAttachment(idx, { checklist_item_id: e.target.value || null })}
                        className="w-full bg-transparent text-[10px] font-semibold text-slate-300 outline-none truncate cursor-pointer"
                      >
                        <option value="" className="bg-slate-900 text-slate-400">Vincular checklist...</option>
                        {checklist.map((c, cIdx) => (
                          <option key={c.id || cIdx} value={c.id} className="bg-slate-900 text-white">
                            #{cIdx + 1} {c.text}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
      {confirmRemove && (
        <div className="fixed inset-0 z-[1100] flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-sm rounded-2xl bg-slate-900 border border-slate-700 p-5 space-y-4 shadow-2xl">
            <h4 className="text-sm font-bold text-white">Remover Imagem</h4>
            <p className="text-xs text-slate-300">
              Tem certeza que deseja remover a imagem <strong className="break-all">{confirmRemove.name}</strong> desta tarefa?
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmRemove(null)}
                className="px-3.5 py-2 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={handleConfirmRemove}
                className="px-3.5 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white cursor-pointer"
              >
                Remover imagem
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
