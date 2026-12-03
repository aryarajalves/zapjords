import React from 'react';
import { FiExternalLink, FiImage, FiTrash2, FiUpload } from 'react-icons/fi';
import { resolveUrl } from '../../../config';
import { isSafeHttpUrl } from '../constants';

export default function TaskCardImagesSection({
  attachments,
  uploadingImage,
  onImageFileChange,
  onRemoveAttachment,
}) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <label className="flex items-center gap-1.5 text-xs font-bold text-slate-300">
          <FiImage size={13} /> Imagens Anexadas ({attachments.length})
        </label>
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
            return (
              <div key={att.id || idx} className="group relative rounded-xl overflow-hidden bg-slate-800/80 border border-slate-700">
                {imgSrc && (
                  <a href={linkHref} target="_blank" rel="noopener noreferrer" className="block aspect-video bg-slate-950 overflow-hidden">
                    <img
                      src={imgSrc}
                      alt={att.name}
                      loading="lazy"
                      decoding="async"
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform"
                    />
                  </a>
                )}
                <div className="px-2.5 py-1.5 flex items-center justify-between gap-1 text-[11px]">
                  <span className="text-slate-300 truncate" title={att.name}>{att.name}</span>
                  <div className="flex items-center gap-1 shrink-0">
                    {linkHref && (
                      <a href={linkHref} target="_blank" rel="noopener noreferrer" className="text-blue-400 hover:text-blue-300" title="Abrir imagem">
                        <FiExternalLink size={11} />
                      </a>
                    )}
                    <button
                      type="button"
                      onClick={() => onRemoveAttachment(idx)}
                      className="text-slate-400 hover:text-rose-400 cursor-pointer"
                      title="Remover imagem"
                    >
                      <FiTrash2 size={11} />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
