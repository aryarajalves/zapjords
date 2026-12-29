import React, { useMemo } from 'react';

import { FiMessageSquare, FiZap, FiMousePointer } from 'react-icons/fi';

import SearchableSelect from '../SearchableSelect';
import { buildTemplateOption } from '../templateOptionMeta';
import { HEADER_VAR_OPTIONS, BODY_VAR_OPTIONS } from '../../constants';
import MediaHeaderUploader from '../../../../components/BulkSender/common/MediaHeaderUploader';
import ButtonActionsSection from '../../../../components/BulkSender/steps/ButtonActionsSection';
import McpFallbackEmailSection from './McpFallbackEmailSection';

function extractVarsFromTemplate(templateObj) {
  if (!templateObj || !Array.isArray(templateObj.components)) return [];
  const vars = [];

  templateObj.components.forEach((comp) => {
    const typeUpper = String(comp.type || '').toUpperCase();
    if (typeUpper === 'HEADER' && String(comp.format || '').toUpperCase() === 'TEXT' && comp.text) {
      const matches = comp.text.match(/\{\{(\d+)\}\}/g) || [];
      Array.from(new Set(matches)).forEach((m) => {
        const key = m.replace(/[^\d]/g, '');
        vars.push({ type: 'header', key, label: `Cabeçalho {{${key}}}` });
      });
    }
    if (typeUpper === 'BODY' && comp.text) {
      const matches = comp.text.match(/\{\{(\d+)\}\}/g) || [];
      Array.from(new Set(matches)).forEach((m) => {
        const key = m.replace(/[^\d]/g, '');
        vars.push({ type: 'body', key, label: `Corpo {{${key}}}` });
      });
    }
    if (typeUpper === 'BUTTONS' && Array.isArray(comp.buttons)) {
      comp.buttons.forEach((btn, bIdx) => {
        if (String(btn.type || '').toUpperCase() === 'URL' && btn.url && btn.url.includes('{{')) {
          const matches = btn.url.match(/\{\{(\d+)\}\}/g) || [];
          Array.from(new Set(matches)).forEach((m) => {
            const key = m.replace(/[^\d]/g, '');
            vars.push({ type: 'button', key: `${bIdx}_${key}`, label: `Botão URL #${bIdx + 1} {{${key}}}` });
          });
        }
      });
    }
  });

  return vars;
}

export default function McpFallbackTemplateSection({
  mapping,
  mIndex,
  updateMapping,
  templates = [],
  funnels = [],
  emailTemplates = [],
  customFieldsMapping = {},
  activeAction = undefined,
}) {
  const actions = Array.isArray(mapping.mcp_actions) ? mapping.mcp_actions : [];
  const isFallbackCheckboxChecked =
    activeAction !== undefined
      ? Boolean(activeAction && activeAction.enabled !== false && activeAction.on_already_exists?.enabled)
      : actions.some((a) => a && a.enabled !== false && a.on_already_exists?.enabled);
  const hasSavedFallbackTpl = Boolean(mapping.mcp_fallback_template_id || mapping.mcp_fallback_template_name);
  const hasSavedFallbackEmail = Boolean(mapping.mcp_fallback_email_template_id);

  const selectedFallbackTpl = useMemo(
    () =>
      (templates || []).find(
        (t) =>
          (mapping.mcp_fallback_template_id && String(t.id) === String(mapping.mcp_fallback_template_id)) ||
          (mapping.mcp_fallback_template_name && t.name === mapping.mcp_fallback_template_name)
      ),
    [templates, mapping.mcp_fallback_template_id, mapping.mcp_fallback_template_name]
  );

  const fallbackVars = useMemo(() => extractVarsFromTemplate(selectedFallbackTpl), [selectedFallbackTpl]);

  const headerComp = selectedFallbackTpl?.components?.find(
    (c) => String(c.type || '').toUpperCase() === 'HEADER'
  );
  const headerFmt = String(headerComp?.format || '').toUpperCase();
  const hasMediaHeader = Boolean(headerComp && ['IMAGE', 'VIDEO', 'DOCUMENT'].includes(headerFmt));

  const buttonsComp = selectedFallbackTpl?.components?.find(
    (c) => String(c.type || '').toUpperCase() === 'BUTTONS'
  );
  const templateButtons = useMemo(
    () => (Array.isArray(buttonsComp?.buttons) ? buttonsComp.buttons.map((b) => b.text).filter(Boolean) : []),
    [buttonsComp]
  );

  const templateOptions = useMemo(() => (templates || []).map(buildTemplateOption), [templates]);

  if (!isFallbackCheckboxChecked) {
    return null;
  }

  const customOptions = Object.keys(customFieldsMapping || {}).map((key) => ({
    value: key,
    label: `Personalizado: {{${key}}}`,
  }));

  const activeMcpActions = actions.filter(
    (act) => act && act.enabled !== false && (act.output_prefix || act.tool_name)
  );
  const mcpOptions = [
    ...activeMcpActions.flatMap((act) => {
      const prefix = String(act.output_prefix || act.tool_name).trim();
      return [
        { value: `${prefix}.email`, label: `MCP (${prefix}): {{${prefix}.email}}` },
        { value: `${prefix}.password`, label: `MCP (${prefix}): {{${prefix}.password}}` },
        { value: `${prefix}.password_or_hint`, label: `MCP (${prefix}): Senha ou aviso conta existente ({{${prefix}.password_or_hint}})` },
        { value: `${prefix}.login_url`, label: `MCP (${prefix}): {{${prefix}.login_url}}` },
      ];
    }),
    ...(activeMcpActions.length > 0
      ? [
          { value: 'senha_compartilhada', label: 'MCP: Senha única compartilhada ({{senha_compartilhada}})' },
          { value: 'mcp_password', label: 'MCP: Última senha gerada ({{mcp_password}})' },
        ]
      : []),
  ];

  const getDynamicOptions = (baseOptions) => {
    const options = [...baseOptions];
    const customIdx = options.findIndex((opt) => opt.value === 'custom');
    const extraOptions = [...mcpOptions, ...customOptions];
    if (customIdx !== -1) {
      options.splice(customIdx, 0, ...extraOptions);
    } else {
      options.push(...extraOptions);
    }
    return options;
  };

  const dynamicBodyOptions = getDynamicOptions(BODY_VAR_OPTIONS);
  const dynamicHeaderOptions = getDynamicOptions(HEADER_VAR_OPTIONS);
  const currentMappings = Array.isArray(mapping.mcp_fallback_variables_mapping)
    ? mapping.mcp_fallback_variables_mapping
    : [];

  const headerVar = currentMappings.find((v) => v.type === 'header');
  const currentHeaderUrl = headerVar ? headerVar.custom_value || '' : '';

  const handleMediaHeaderChange = (_key, url) => {
    const next = [...currentMappings];
    const existingIdx = next.findIndex((v) => v.type === 'header');
    if (url) {
      const entry = { type: 'header', key: '0', value: 'custom', custom_value: url };
      if (existingIdx !== -1) {
        next[existingIdx] = entry;
      } else {
        next.push(entry);
      }
    } else if (existingIdx !== -1) {
      next.splice(existingIdx, 1);
    }
    updateMapping(mIndex, 'mcp_fallback_variables_mapping', next);
  };

  const handleSelectFallbackTemplate = (val) => {
    const found = (templates || []).find((t) => String(t.id) === String(val));
    updateMapping(mIndex, {
      mcp_fallback_template_id: val || null,
      mcp_fallback_template_name: found ? found.name : null,
      mcp_fallback_variables_mapping: [],
      mcp_fallback_button_actions: {},
    });
  };

  const handleUpdateFallbackVar = (tplVar, field, value) => {
    const next = [...currentMappings];
    const existingIdx = next.findIndex(
      (v) => v.key === tplVar.key && (v.type === tplVar.type || (tplVar.type === 'body' && !v.type))
    );
    if (existingIdx !== -1) {
      next[existingIdx] = { ...next[existingIdx], [field]: value };
    } else {
      next.push({ key: tplVar.key, type: tplVar.type, value: '', [field]: value });
    }
    updateMapping(mIndex, 'mcp_fallback_variables_mapping', next);
  };

  return (
    <div className="space-y-4">
      {(templates.length > 0 || hasSavedFallbackTpl) && (
      <div className="bg-amber-500/[0.04] border border-amber-500/25 rounded-2xl p-4 space-y-4">
      <div>
        <h5 className="text-xs font-black text-amber-400 uppercase tracking-wider flex items-center gap-2">
          <FiMessageSquare size={14} /> Template Alternativo do WhatsApp (Conta já Existente)
        </h5>
        <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5">
          Quando qualquer ação MCP acima cair no fallback de conta já existente, este template será disparado no lugar do template principal.
          Se ficar vazio, continua usando o template principal.
        </p>
      </div>

      <div className="space-y-1.5">
        <label className="text-[10px] font-bold text-gray-500 dark:text-gray-400 uppercase tracking-wider">
          Template Alternativo (Opcional)
        </label>
        <SearchableSelect
          options={templateOptions}
          value={mapping.mcp_fallback_template_id || ''}
          onChange={handleSelectFallbackTemplate}
          placeholder="Selecione um template alternativo (opcional)..."
          allowNone
        />
      </div>

      {/* Upload de Mídia do Cabeçalho (quando o template alternativo possui Imagem/Vídeo/Documento) */}
      {selectedFallbackTpl && hasMediaHeader && (
        <MediaHeaderUploader
          format={headerFmt}
          templateParams={{ HEADER_0: currentHeaderUrl }}
          handleParamChange={handleMediaHeaderChange}
        />
      )}

      {/* Variáveis Detectadas do Template Alternativo */}
      {selectedFallbackTpl && fallbackVars.length > 0 && (
        <div className="bg-white/60 dark:bg-[#0b1120]/50 border border-amber-500/20 rounded-xl p-3.5 space-y-3">
          <h6 className="text-[10px] font-black text-amber-400 uppercase tracking-wider flex items-center gap-1.5">
            <FiZap size={12} /> Variáveis do Template Alternativo ({fallbackVars.length})
          </h6>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {fallbackVars.map((tplVar) => {
              const existing = currentMappings.find(
                (v) => v.key === tplVar.key && (v.type === tplVar.type || (tplVar.type === 'body' && !v.type))
              ) || { key: tplVar.key, type: tplVar.type, value: '' };

              return (
                <div
                  key={`fb-var-${tplVar.type}-${tplVar.key}`}
                  className="bg-white dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 rounded-xl p-2.5 space-y-2"
                >
                  <div className="text-[10px] font-bold text-gray-500 dark:text-gray-400 uppercase">
                    {tplVar.label}
                  </div>
                  <div className="flex gap-2">
                    <div className="flex-1">
                      <SearchableSelect
                        options={tplVar.type === 'header' ? dynamicHeaderOptions : dynamicBodyOptions}
                        value={existing.value}
                        onChange={(val) => handleUpdateFallbackVar(tplVar, 'value', val)}
                        placeholder="Mapear campo..."
                      />
                    </div>
                    {existing.value === 'custom' && (
                      <input
                        type="text"
                        aria-label={`Valor personalizado da variável ${tplVar.key} do template alternativo`}
                        value={existing.custom_value || ''}
                        onChange={(e) => handleUpdateFallbackVar(tplVar, 'custom_value', e.target.value)}
                        placeholder="Texto fixo..."
                        className="w-1/2 px-2.5 py-1.5 text-xs rounded-lg bg-gray-50 dark:bg-[#0b1120] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none"
                      />
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Ações / Funis dos Botões do Template Alternativo */}
      {selectedFallbackTpl && templateButtons.length > 0 && (
        <div className="bg-white/60 dark:bg-[#0b1120]/50 border border-amber-500/20 rounded-xl p-3.5 space-y-3">
          <div className="flex items-center justify-between">
            <h6 className="text-[10px] font-black text-amber-400 uppercase tracking-wider flex items-center gap-1.5">
              <FiMousePointer size={12} /> Funil / Ação dos Botões do Template Alternativo
            </h6>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/25">
              {templateButtons.length} Botão(ões)
            </span>
          </div>
          <ButtonActionsSection
            templateButtons={templateButtons}
            buttonActions={mapping.mcp_fallback_button_actions || {}}
            setButtonActions={(newActions) => {
              const updated =
                typeof newActions === 'function'
                  ? newActions(mapping.mcp_fallback_button_actions || {})
                  : newActions;
              updateMapping(mIndex, 'mcp_fallback_button_actions', updated);
            }}
            funnels={funnels || []}
          />
        </div>
      )}
      </div>
      )}

      {(emailTemplates.length > 0 || hasSavedFallbackEmail) && (
        <McpFallbackEmailSection
          mapping={mapping}
          mIndex={mIndex}
          updateMapping={updateMapping}
          emailTemplates={emailTemplates}
          activeMcpActions={activeMcpActions}
        />
      )}
    </div>
  );
}
