import React, { useState, useEffect } from 'react';

import { FiTrash2, FiChevronDown, FiChevronUp } from 'react-icons/fi';

import { getToolMetadata, groupParamKeys } from './mcpFieldMetadata';
import McpActionParamField from './McpActionParamField';
import McpActionFallbackSection from './McpActionFallbackSection';
import McpToolCombobox from './McpToolCombobox';

export default function McpActionCard({
  action,
  idx,
  actions,
  servers,
  isCollapsed,
  onToggleCollapse,
  onRemove,
  onActionChange,
  onArgChange,
  customFieldsMapping = {},
}) {
  const selectedServer = servers.find((s) => String(s.id) === String(action.server_id));
  const availableTools = selectedServer?.cached_tools || [];
  const selectedTool = availableTools.find((t) => t.name === action.tool_name);
  const toolMeta = getToolMetadata(selectedTool);
  const schemaProps = selectedTool?.inputSchema?.properties || {};
  const requiredFields = new Set(selectedTool?.inputSchema?.required || []);
  const prefix = (action.output_prefix || action.tool_name || `mcp_${idx + 1}`).trim();
  const argKeys = Array.from(
    new Set([...Object.keys(schemaProps), ...Object.keys(action.arguments || {})])
  );
  const hasListCoursesTool = availableTools.some((t) => t.name === 'list_courses');
  const hasCourseAccessField = argKeys.includes('course_access');
  const hasCourseIdsField = argKeys.includes('course_ids');
  const visibleArgKeys =
    hasCourseAccessField && hasCourseIdsField
      ? argKeys.filter((k) => k !== 'course_ids')
      : argKeys;

  const paramGroups = groupParamKeys(visibleArgKeys, requiredFields);
  const [activeParamTab, setActiveParamTab] = useState(paramGroups[0]?.id || 'basico');

  useEffect(() => {
    setActiveParamTab(paramGroups[0]?.id || 'basico');
  }, [idx, action.tool_name]);

  const currentParamGroup = paramGroups.find((g) => g.id === activeParamTab) || paramGroups[0];

  const previousActionVars = actions
    .slice(0, idx)
    .filter((prev) => prev && prev.enabled !== false)
    .flatMap((prev, prevIdx) => {
      const prevPrefix = (prev.output_prefix || prev.tool_name || `mcp_${prevIdx + 1}`).trim();
      return [
        { token: `{{${prevPrefix}.password}}`, label: `Senha da Ação #${prevIdx + 1} (${prevPrefix})` },
        { token: `{{${prevPrefix}.email}}`, label: `E-mail da Ação #${prevIdx + 1} (${prevPrefix})` },
      ];
    });

  const firstPrefix = (actions[0]?.output_prefix || actions[0]?.tool_name || 'mcp_1').trim();
  const sharedPasswordToken =
    actions[0]?.arguments?.password === '{{senha_compartilhada}}'
      ? '{{senha_compartilhada}}'
      : `{{${firstPrefix}.password}}`;

  return (
    <div className="bg-white dark:bg-[#0b1120]/70 border border-gray-200 dark:border-white/10 rounded-xl p-3.5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-xs font-bold text-gray-700 dark:text-gray-200 cursor-pointer">
            <input
              type="checkbox"
              checked={action.enabled !== false}
              onChange={(e) => onActionChange(idx, { enabled: e.target.checked })}
              className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
            />
            Ação MCP #{idx + 1} Ativa
          </label>
          {isCollapsed && (
            <span className="text-[11px] font-medium text-indigo-400 bg-indigo-500/10 border border-indigo-500/20 px-2 py-0.5 rounded-lg">
              {selectedServer?.name || 'Sem servidor'} • {toolMeta.label || action.tool_name || 'Sem ferramenta'}
            </span>
          )}
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => onToggleCollapse(idx)}
            aria-expanded={!isCollapsed}
            aria-label={isCollapsed ? `Expandir ação MCP ${idx + 1}` : `Recolher ação MCP ${idx + 1}`}
            className="px-2 py-1 text-[11px] font-semibold text-gray-500 dark:text-gray-300 hover:text-indigo-400 hover:bg-indigo-500/10 rounded-lg flex items-center gap-1 cursor-pointer"
          >
            {isCollapsed ? (
              <>
                <FiChevronDown size={14} /> Expandir
              </>
            ) : (
              <>
                <FiChevronUp size={14} /> Recolher
              </>
            )}
          </button>
          <button
            type="button"
            onClick={() => onRemove(idx)}
            aria-label={`Remover ação MCP ${idx + 1}`}
            className="p-1.5 text-gray-400 hover:text-red-500 hover:bg-red-500/10 rounded-lg cursor-pointer"
          >
            <FiTrash2 size={14} />
          </button>
        </div>
      </div>

      {!isCollapsed && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
            <div>
              <label className="block text-[10px] font-bold text-gray-500 dark:text-gray-400 uppercase mb-1">
                Servidor MCP
              </label>
              <select
                aria-label={`Servidor MCP da ação ${idx + 1}`}
                value={action.server_id || ''}
                onChange={(e) => {
                  const srvId = e.target.value ? Number(e.target.value) : '';
                  const srv = servers.find((s) => String(s.id) === String(srvId));
                  const firstTool = srv?.cached_tools?.[0]?.name || '';
                  const shouldAutoPrefix = !action.output_prefix || action.output_prefix === action.tool_name;
                  onActionChange(idx, {
                    server_id: srvId,
                    tool_name: firstTool,
                    output_prefix: shouldAutoPrefix ? firstTool : action.output_prefix,
                  });
                }}
                className="w-full px-2.5 py-2 text-xs rounded-lg bg-gray-50 dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none"
              >
                <option value="">Selecione um servidor...</option>
                {servers.map((srv) => (
                  <option key={srv.id} value={srv.id}>
                    {srv.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[10px] font-bold text-gray-500 dark:text-gray-400 uppercase mb-1">
                Ferramenta (Tool)
              </label>
              <McpToolCombobox
                ariaLabel={`Ferramenta da ação ${idx + 1}`}
                tools={availableTools}
                value={action.tool_name || ''}
                onChange={(tName) => {
                  const shouldAutoPrefix = !action.output_prefix || action.output_prefix === action.tool_name;
                  onActionChange(idx, {
                    tool_name: tName,
                    output_prefix: shouldAutoPrefix ? tName : action.output_prefix,
                  });
                }}
              />
            </div>

            <div>
              <label className="block text-[10px] font-bold text-gray-500 dark:text-gray-400 uppercase mb-1">
                Prefixo de Saída
              </label>
              <input
                type="text"
                aria-label={`Prefixo de saída da ação ${idx + 1}`}
                value={action.output_prefix || ''}
                onChange={(e) => onActionChange(idx, { output_prefix: e.target.value })}
                placeholder="Ex: comunidade"
                className="w-full px-2.5 py-2 text-xs rounded-lg bg-gray-50 dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none"
              />
            </div>
          </div>

          {toolMeta.description && (
            <div className="text-[11px] text-indigo-300 bg-indigo-500/5 border border-indigo-500/15 rounded-lg px-2.5 py-1.5">
              {toolMeta.description}
            </div>
          )}

          {visibleArgKeys.length > 0 && currentParamGroup && (
            <div className="space-y-2.5 pt-1">
              <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider">
                Parâmetros da Ferramenta (passe o mouse no ? para ver o que cada campo faz)
              </div>
              {paramGroups.length > 1 && (
                <div
                  role="tablist"
                  aria-label="Abas de parâmetros da ferramenta"
                  className="flex flex-wrap items-center gap-1.5 border-b border-gray-200 dark:border-white/10 pb-2"
                >
                  {paramGroups.map((group) => {
                    const isSelected = group.id === currentParamGroup.id;
                    return (
                      <button
                        key={group.id}
                        type="button"
                        role="tab"
                        aria-selected={isSelected}
                        onClick={() => setActiveParamTab(group.id)}
                        className={`px-2.5 py-1 text-[11px] font-semibold rounded-lg border transition-colors cursor-pointer ${
                          isSelected
                            ? 'bg-indigo-600/20 text-indigo-300 border-indigo-500/40'
                            : 'bg-gray-100 dark:bg-white/5 text-gray-500 dark:text-gray-400 border-transparent hover:text-gray-200'
                        }`}
                      >
                        {group.label} ({group.keys.length})
                      </button>
                    );
                  })}
                </div>
              )}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {currentParamGroup.keys.map((argKey) => (
                  <McpActionParamField
                    key={argKey}
                    idx={idx}
                    argKey={argKey}
                    action={action}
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
                    onArgChange={onArgChange}
                    onActionChange={onActionChange}
                  />
                ))}
              </div>
            </div>
          )}

          <McpActionFallbackSection
            action={action}
            idx={idx}
            availableTools={availableTools}
            customFieldsMapping={customFieldsMapping}
            previousActionVars={previousActionVars}
            firstPrefix={firstPrefix}
            sharedPasswordToken={sharedPasswordToken}
            onActionChange={onActionChange}
          />

          <div className="text-[10px] text-indigo-400 bg-indigo-500/10 border border-indigo-500/20 rounded-lg px-2.5 py-1.5 font-mono">
            Variáveis geradas: {`{{${prefix}.email}}`}, {`{{${prefix}.password}}`}, {`{{${prefix}.password_or_hint}}`}, {`{{${prefix}.login_url}}`}
          </div>
        </>
      )}
    </div>
  );
}
