import React, { useMemo } from 'react';
import { FiMail } from 'react-icons/fi';
import SearchableSelect from '../SearchableSelect';

export default function McpFallbackEmailSection({
  mapping,
  mIndex,
  updateMapping,
  emailTemplates = [],
  activeMcpActions = [],
}) {
  const emailOptions = useMemo(
    () =>
      (emailTemplates || []).map((tpl) => ({
        value: tpl.id,
        label: tpl.subject ? `${tpl.name} — ${tpl.subject}` : tpl.name,
      })),
    [emailTemplates]
  );

  const selectedEmailTpl = useMemo(
    () =>
      (emailTemplates || []).find(
        (tpl) => String(tpl.id) === String(mapping.mcp_fallback_email_template_id)
      ),
    [emailTemplates, mapping.mcp_fallback_email_template_id]
  );

  const samplePrefix = useMemo(() => {
    const first = activeMcpActions[0];
    return first ? String(first.output_prefix || first.tool_name || 'mcp_1').trim() : 'create_student';
  }, [activeMcpActions]);

  const handleSelectEmailTemplate = (val) => {
    const parsedId = val ? Number(val) : null;
    updateMapping(mIndex, {
      mcp_fallback_email_template_id: Number.isNaN(parsedId) ? null : parsedId,
      ...(parsedId ? {} : { mcp_fallback_email_subject: '' }),
    });
  };

  return (
    <div className="bg-sky-500/[0.04] border border-sky-500/25 rounded-2xl p-4 space-y-3.5">
      <div>
        <h5 className="text-xs font-black text-sky-400 uppercase tracking-wider flex items-center gap-2">
          <FiMail size={14} /> Template Alternativo de E-mail Marketing (Conta já Existente)
        </h5>
        <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5">
          Quando qualquer ação MCP cair no fallback de conta já existente, este e-mail será enviado no lugar do e-mail principal.
          Se ficar vazio, continua usando o template de e-mail principal.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <label className="text-[10px] font-bold text-gray-500 dark:text-gray-400 uppercase tracking-wider">
            Template de E-mail Alternativo (Opcional)
          </label>
          <SearchableSelect
            options={emailOptions}
            value={mapping.mcp_fallback_email_template_id || ''}
            onChange={handleSelectEmailTemplate}
            placeholder="Selecione um template de e-mail alternativo..."
            allowNone
          />
        </div>

        <div className="space-y-1.5">
          <label className="text-[10px] font-bold text-gray-500 dark:text-gray-400 uppercase tracking-wider">
            Assunto Alternativo (Opcional)
          </label>
          <input
            type="text"
            name={`mcp_fallback_email_subject_${mIndex}`}
            aria-label="Assunto do e-mail alternativo MCP"
            autoComplete="off"
            value={mapping.mcp_fallback_email_subject || ''}
            onChange={(e) => updateMapping(mIndex, 'mcp_fallback_email_subject', e.target.value)}
            disabled={!mapping.mcp_fallback_email_template_id}
            placeholder={
              selectedEmailTpl?.subject
                ? `Padrão: ${selectedEmailTpl.subject}`
                : 'Deixe vazio para usar o assunto do template'
            }
            className="w-full px-3 py-2 text-xs rounded-xl bg-white dark:bg-[#0b1120] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none focus:ring-2 focus:ring-sky-500/30 disabled:opacity-50"
          />
        </div>
      </div>

      <p className="text-[10px] text-sky-400/90 font-mono bg-sky-500/10 border border-sky-500/20 rounded-lg px-2.5 py-1.5">
        Variáveis disponíveis no e-mail: {`{{${samplePrefix}.email}}`}, {`{{${samplePrefix}.password_or_hint}}`}, {`{{${samplePrefix}.login_url}}`}
      </p>
    </div>
  );
}
