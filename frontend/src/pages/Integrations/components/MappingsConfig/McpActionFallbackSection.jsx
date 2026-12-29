import React from 'react';

import { FiRefreshCw } from 'react-icons/fi';

import { getToolMetadata } from './mcpFieldMetadata';
import McpActionParamField from './McpActionParamField';
import McpToolCombobox from './McpToolCombobox';

const DEFAULT_FALLBACK_TOOL_PREFERENCES = [
  'grant_course_access',
  'add_course_access',
  'enroll_student',
  'update_student',
];

export default function McpActionFallbackSection({
  action,
  idx,
  availableTools = [],
  customFieldsMapping = {},
  previousActionVars = [],
  firstPrefix = 'mcp_1',
  sharedPasswordToken = '{{senha_compartilhada}}',
  onActionChange,
}) {
  const fallbackCfg = action.on_already_exists || {};
  const isEnabled = Boolean(fallbackCfg.enabled);
  const selectedTool = availableTools.find((t) => t.name === fallbackCfg.tool_name);
  const toolMeta = getToolMetadata(selectedTool);
  const schemaProps = selectedTool?.inputSchema?.properties || {};
  const requiredFields = new Set(selectedTool?.inputSchema?.required || []);

  const argKeys = Array.from(
    new Set([...Object.keys(schemaProps), ...Object.keys(fallbackCfg.arguments || {})])
  );
  const hasListCoursesTool = availableTools.some((t) => t.name === 'list_courses');
  const hasCourseAccessField = argKeys.includes('course_access');
  const hasCourseIdsField = argKeys.includes('course_ids');
  const visibleArgKeys =
    hasCourseAccessField && hasCourseIdsField
      ? argKeys.filter((k) => k !== 'course_ids')
      : argKeys;

  const updateFallback = (patch) => {
    onActionChange(idx, {
      on_already_exists: {
        ...fallbackCfg,
        ...patch,
      },
    });
  };

  const buildSuggestedArgs = (toolObj, existingArgs = {}) => {
    const props = toolObj?.inputSchema?.properties || {};
    const nextArgs = { ...existingArgs };
    const mainArgs = action.arguments || {};

    if ('email' in props && !nextArgs.email) {
      nextArgs.email = mainArgs.email || '{{email}}';
    }
    if ('course_access' in props && !nextArgs.course_access && mainArgs.course_access) {
      nextArgs.course_access = mainArgs.course_access;
    }
    if ('course_ids' in props && !nextArgs.course_ids && mainArgs.course_ids) {
      nextArgs.course_ids = mainArgs.course_ids;
    }
    if ('course_id' in props && !nextArgs.course_id && Array.isArray(mainArgs.course_ids) && mainArgs.course_ids.length === 1) {
      nextArgs.course_id = mainArgs.course_ids[0];
    }
    return nextArgs;
  };

  const handleToggleEnabled = (checked) => {
    if (!checked) {
      updateFallback({ enabled: false });
      return;
    }

    let nextToolName = fallbackCfg.tool_name || '';
    if (!nextToolName && availableTools.length > 0) {
      const preferred = availableTools.find((t) => DEFAULT_FALLBACK_TOOL_PREFERENCES.includes(t.name));
      const alternative = availableTools.find((t) => t.name !== action.tool_name);
      nextToolName = preferred?.name || alternative?.name || availableTools[0].name;
    }
    const nextToolObj = availableTools.find((t) => t.name === nextToolName);
    const nextArgs = buildSuggestedArgs(nextToolObj, fallbackCfg.arguments || {});

    updateFallback({
      enabled: true,
      tool_name: nextToolName,
      arguments: nextArgs,
    });
  };

  const handleToolChange = (nextToolName) => {
    const nextToolObj = availableTools.find((t) => t.name === nextToolName);
    const nextArgs = buildSuggestedArgs(nextToolObj, {});
    updateFallback({
      tool_name: nextToolName,
      arguments: nextArgs,
    });
  };

  const handleFallbackArgChange = (_idx, argKey, argVal) => {
    updateFallback({
      arguments: {
        ...(fallbackCfg.arguments || {}),
        [argKey]: argVal,
      },
    });
  };

  const handleFallbackActionChange = (_idx, patch) => {
    if (patch?.arguments) {
      updateFallback({ arguments: patch.arguments });
    }
  };

  const syntheticFallbackAction = {
    server_id: action.server_id,
    arguments: fallbackCfg.arguments || {},
  };

  return (
    <div className="rounded-xl border border-amber-500/20 bg-amber-500/[0.04] p-3 space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="flex items-center gap-2 text-xs font-bold text-amber-300 cursor-pointer">
          <input
            type="checkbox"
            aria-label={`Ativar fallback de conta existente na ação ${idx + 1}`}
            checked={isEnabled}
            onChange={(e) => handleToggleEnabled(e.target.checked)}
            className="rounded border-amber-400/50 text-amber-500 focus:ring-amber-500"
          />
          <FiRefreshCw size={12} />
          Se a conta já existir, executar ação alternativa (fallback)
        </label>
        {isEnabled && (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/30">
            Fallback Ativo
          </span>
        )}
      </div>

      {!isEnabled ? (
        <p className="text-[11px] text-gray-500 dark:text-gray-400">
          Evita erro quando o cliente já tem conta cadastrada (ex.: chama automaticamente &quot;Liberar Acesso a Curso&quot; pelo e-mail).
        </p>
      ) : (
        <div className="space-y-3 pt-1 border-t border-amber-500/15">
          <div>
            <label className="block text-[10px] font-bold text-amber-300/90 uppercase mb-1">
              Ferramenta Alternativa (Fallback)
            </label>
            <McpToolCombobox
              ariaLabel={`Ferramenta de fallback da ação ${idx + 1}`}
              tools={availableTools}
              value={fallbackCfg.tool_name || ''}
              onChange={handleToolChange}
            />
          </div>

          {toolMeta.description && (
            <div className="text-[11px] text-amber-200/80 bg-amber-500/10 border border-amber-500/20 rounded-lg px-2.5 py-1.5">
              {toolMeta.description}
            </div>
          )}

          {visibleArgKeys.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {visibleArgKeys.map((argKey) => (
                <McpActionParamField
                  key={`fb-${argKey}`}
                  idx={idx}
                  argKey={argKey}
                  action={syntheticFallbackAction}
                  propMeta={schemaProps[argKey] || {}}
                  required={requiredFields.has(argKey)}
                  isCourseSelector={
                    argKey === 'course_access' || (argKey === 'course_ids' && !hasCourseAccessField)
                  }
                  hasListCoursesTool={hasListCoursesTool}
                  hasCourseAccessField={hasCourseAccessField}
                  hasCourseIdsField={hasCourseIdsField}
                  customFieldsMapping={customFieldsMapping}
                  previousActionVars={previousActionVars}
                  firstPrefix={firstPrefix}
                  sharedPasswordToken={sharedPasswordToken}
                  onArgChange={handleFallbackArgChange}
                  onActionChange={handleFallbackActionChange}
                />
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 pt-2 border-t border-amber-500/15">
            <div className="space-y-1">
              <label className="block text-[10px] font-bold text-amber-300/90 uppercase">
                Texto de Senha (Conta já Existente)
              </label>
              <input
                type="text"
                name={`mcp_fb_pwd_hint_${idx}`}
                aria-label={`Texto de senha quando conta já existe na ação ${idx + 1}`}
                autoComplete="off"
                value={fallbackCfg.password_hint || ''}
                onChange={(e) => updateFallback({ password_hint: e.target.value })}
                placeholder="Use a senha que você já cadastrou (ou clique em Esqueci minha senha)"
                className="w-full px-2.5 py-1.5 text-xs rounded-lg bg-white dark:bg-[#0b1120] border border-amber-500/25 text-gray-800 dark:text-white outline-none focus:ring-1 focus:ring-amber-500/40"
              />
              <p className="text-[10px] text-gray-500 dark:text-gray-400">
                Preenchido automaticamente em <code className="text-amber-300">{`{{${action.output_prefix || action.tool_name || `mcp_${idx + 1}`}.password_or_hint}}`}</code>.
              </p>
            </div>

            <div className="space-y-1">
              <label className="block text-[10px] font-bold text-amber-300/90 uppercase">
                Link de Acesso Fallback (Opcional)
              </label>
              <input
                type="text"
                name={`mcp_fb_login_url_${idx}`}
                aria-label={`Link de acesso fallback da ação ${idx + 1}`}
                autoComplete="off"
                value={fallbackCfg.default_login_url || ''}
                onChange={(e) => updateFallback({ default_login_url: e.target.value })}
                placeholder="https://app.seusite.com.br/login"
                className="w-full px-2.5 py-1.5 text-xs rounded-lg bg-white dark:bg-[#0b1120] border border-amber-500/25 text-gray-800 dark:text-white outline-none focus:ring-1 focus:ring-amber-500/40 font-mono"
              />
              <p className="text-[10px] text-gray-500 dark:text-gray-400">
                Usado em <code className="text-amber-300">{`{{${action.output_prefix || action.tool_name || `mcp_${idx + 1}`}.login_url}}`}</code> se a ação alternativa não retornar o link.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
