import React, { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { FiMail, FiX, FiCode, FiEye } from 'react-icons/fi';

const EmailPreviewModal = ({ isOpen, onClose, item }) => {
  const [viewMode, setViewMode] = useState('visual');

  useEffect(() => {
    if (!isOpen) return undefined;
    setViewMode('visual');
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown, true);
    return () => window.removeEventListener('keydown', handleKeyDown, true);
  }, [isOpen, onClose]);

  if (!isOpen || !item) return null;

  const pdata = item.processed_data && typeof item.processed_data === 'object' ? item.processed_data : {};
  const recipientEmail = pdata.email_to || pdata.email || item.contact_phone || '-';
  const recipientName = item.contact_name || pdata.name || '';
  const templateLabel = pdata.email_template_name || (item.template_name || '').replace(/^E-mail:\s*/i, '') || '-';
  const subjectRendered = pdata.email_subject_rendered || pdata.email_subject || '';
  const bodyHtmlRendered = pdata.email_body_html_rendered || '';
  const sentAt = item.scheduled_time || item.created_at;
  const formattedDate = sentAt ? new Date(sentAt).toLocaleString('pt-BR') : '-';

  return createPortal(
    <div
      className="fixed inset-0 z-[10050] flex items-center justify-center p-4 md:p-8 bg-black/75 backdrop-blur-sm animate-in fade-in duration-200"
      role="dialog"
      aria-modal="true"
      aria-label="Prévia do e-mail disparado"
    >
      <div className="bg-[#0f172a] border border-white/10 rounded-3xl w-full max-w-4xl max-h-[88vh] flex flex-col shadow-[0_0_80px_rgba(0,0,0,0.6)] overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 bg-[#1e293b]/80 border-b border-white/10 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-sky-500/15 border border-sky-500/30 text-sky-400 flex items-center justify-center shrink-0">
              <FiMail size={18} />
            </div>
            <div className="min-w-0">
              <h3 className="text-sm font-black text-white uppercase tracking-wider truncate">
                Prévia do E-mail Disparado
              </h3>
              <p className="text-[11px] text-gray-400 truncate">
                {templateLabel} · {formattedDate}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {bodyHtmlRendered && (
              <div className="flex items-center bg-[#0b1120] border border-white/10 rounded-xl p-0.5">
                <button
                  type="button"
                  onClick={() => setViewMode('visual')}
                  className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[10px] font-bold uppercase tracking-wider transition-colors cursor-pointer ${
                    viewMode === 'visual'
                      ? 'bg-sky-600 text-white'
                      : 'text-gray-400 hover:text-gray-200'
                  }`}
                >
                  <FiEye size={12} /> Visual
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode('html')}
                  className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[10px] font-bold uppercase tracking-wider transition-colors cursor-pointer ${
                    viewMode === 'html'
                      ? 'bg-sky-600 text-white'
                      : 'text-gray-400 hover:text-gray-200'
                  }`}
                >
                  <FiCode size={12} /> HTML
                </button>
              </div>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label="Fechar prévia do e-mail"
              className="p-2 rounded-xl text-gray-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
            >
              <FiX size={18} />
            </button>
          </div>
        </div>

        {/* Metadata */}
        <div className="px-6 py-3 bg-[#1e293b]/40 border-b border-white/5 grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
          <div className="truncate">
            <span className="text-[10px] font-black uppercase tracking-wider text-gray-500 mr-2">Para:</span>
            <span className="text-gray-200 font-semibold">
              {recipientName ? `${recipientName} <${recipientEmail}>` : recipientEmail}
            </span>
          </div>
          <div className="truncate">
            <span className="text-[10px] font-black uppercase tracking-wider text-gray-500 mr-2">Assunto:</span>
            <span className="text-sky-300 font-semibold">
              {subjectRendered || '(Não registrado neste disparo antigo)'}
            </span>
          </div>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-auto p-5 bg-[#0b1120]">
          {!bodyHtmlRendered ? (
            <div className="h-full min-h-[220px] flex flex-col items-center justify-center text-center gap-2 text-gray-400 border border-dashed border-white/10 rounded-2xl p-8">
              <FiMail size={32} className="text-gray-600" />
              <p className="text-sm font-bold text-gray-300">
                Conteúdo HTML não disponível para este envio antigo
              </p>
              <p className="text-xs text-gray-500 max-w-md">
                Este e-mail foi disparado antes da ativação do histórico de prévia. Todos os novos e-mails enviados a partir de agora terão o assunto e o conteúdo completo salvos automaticamente aqui.
              </p>
            </div>
          ) : viewMode === 'visual' ? (
            <iframe
              title="Prévia HTML do e-mail disparado"
              sandbox=""
              srcDoc={bodyHtmlRendered}
              className="w-full min-h-[420px] h-[58vh] bg-white rounded-2xl border border-white/10"
            />
          ) : (
            <pre className="w-full p-4 rounded-2xl bg-[#020617] border border-white/10 text-[11px] font-mono text-sky-200 whitespace-pre-wrap break-words overflow-x-auto">
              {bodyHtmlRendered}
            </pre>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-3.5 bg-[#1e293b]/80 border-t border-white/10 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="px-5 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-white text-xs font-bold uppercase tracking-wider transition-colors cursor-pointer"
          >
            Fechar
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
};

export default EmailPreviewModal;
