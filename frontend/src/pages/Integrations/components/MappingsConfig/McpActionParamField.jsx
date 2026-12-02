import React, { useState } from 'react';

import { FiHelpCircle } from 'react-icons/fi';

import { getParamMetadata } from './mcpFieldMetadata';
import McpVariablePickerButton from './McpVariablePickerButton';
import McpCourseAccessField from './McpCourseAccessField';

export default function McpActionParamField({
  idx,
  argKey,
  action,
  propMeta,
  required,
  isCourseSelector,
  hasListCoursesTool,
  hasCourseAccessField,
  hasCourseIdsField,
  customFieldsMapping,
  previousActionVars,
  firstPrefix,
  sharedPasswordToken,
  onArgChange,
  onActionChange,
}) {
  const [showTooltip, setShowTooltip] = useState(false);
  const meta = getParamMetadata(argKey, propMeta);
  const currentVal = action.arguments?.[argKey];

  return (
    <div className={isCourseSelector ? 'md:col-span-2' : ''}>
      <div className="flex items-center gap-1.5 mb-1">
        <label className="text-[11px] font-semibold text-gray-700 dark:text-gray-200">
          {meta.label}
          {required && <span className="text-red-400 ml-0.5">*</span>}
        </label>
        <span className="text-[9px] font-mono text-gray-400 bg-gray-100 dark:bg-white/5 px-1.5 py-0.5 rounded">
          {argKey}
        </span>
        <span
          className="relative inline-flex items-center"
          onMouseEnter={() => setShowTooltip(true)}
          onMouseLeave={() => setShowTooltip(false)}
        >
          <FiHelpCircle
            size={13}
            className="text-gray-400 hover:text-indigo-400 cursor-help"
            aria-label={`Ajuda sobre ${meta.label}`}
          />
          {showTooltip && (
            <span
              role="tooltip"
              className="pointer-events-none absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 w-60 p-2 rounded-lg bg-slate-900 text-white text-[10px] leading-relaxed shadow-xl border border-white/10 z-50"
            >
              {meta.tooltip}
            </span>
          )}
        </span>
      </div>

      {isCourseSelector ? (
        <McpCourseAccessField
          serverId={action.server_id}
          hasListCoursesTool={hasListCoursesTool}
          hasCourseAccessField={hasCourseAccessField}
          value={
            hasCourseAccessField
              ? action.arguments?.course_access
              : action.arguments?.course_ids
          }
          onChange={(nextList) => {
            const ids = nextList
              .map((c) => Number(c.course_id))
              .filter((id) => Number.isFinite(id) && id > 0);
            const nextArgs = { ...(action.arguments || {}) };
            if (hasCourseAccessField) {
              nextArgs.course_access = nextList;
            }
            if (hasCourseIdsField) {
              nextArgs.course_ids = ids;
            }
            onActionChange(idx, { arguments: nextArgs });
          }}
        />
      ) : meta.inputKind === 'boolean' ? (
        <select
          aria-label={meta.label}
          value={
            currentVal === true || currentVal === 'true'
              ? 'true'
              : currentVal === false || currentVal === 'false'
                ? 'false'
                : ''
          }
          onChange={(e) => {
            const v = e.target.value;
            onArgChange(idx, argKey, v === '' ? '' : v === 'true');
          }}
          className="w-full px-2.5 py-1.5 text-xs rounded-lg bg-gray-50 dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none"
        >
          <option value="">Padrão (não enviar)</option>
          <option value="true">Sim (Ativado)</option>
          <option value="false">Não (Desativado)</option>
        </select>
      ) : meta.inputKind === 'enum' ? (
        <select
          aria-label={meta.label}
          value={currentVal ?? ''}
          onChange={(e) => onArgChange(idx, argKey, e.target.value)}
          className="w-full px-2.5 py-1.5 text-xs rounded-lg bg-gray-50 dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none"
        >
          <option value="">Padrão (não enviar)</option>
          {meta.enumValues.map((opt) => {
            const optVal = typeof opt === 'object' && opt !== null ? opt.value : String(opt);
            const optLabel = typeof opt === 'object' && opt !== null ? opt.label : String(opt);
            return (
              <option key={optVal} value={optVal}>
                {optLabel}
              </option>
            );
          })}
        </select>
      ) : (
        <div className="space-y-1.5">
          <div className="flex items-center gap-1.5">
            <input
              type="text"
              aria-label={meta.label}
              value={currentVal ?? ''}
              onChange={(e) => onArgChange(idx, argKey, e.target.value)}
              placeholder={meta.placeholder}
              className="w-full px-2.5 py-1.5 text-xs rounded-lg bg-gray-50 dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none"
            />
            <McpVariablePickerButton
              fieldLabel={meta.label}
              customFieldsMapping={customFieldsMapping}
              extraVariables={previousActionVars}
              onSelect={(token) => onArgChange(idx, argKey, token)}
            />
          </div>
          {argKey === 'password' && idx > 0 && (
            <label className="flex items-center gap-1.5 text-[11px] text-indigo-300 cursor-pointer">
              <input
                type="checkbox"
                checked={currentVal === sharedPasswordToken}
                onChange={(e) =>
                  onArgChange(idx, 'password', e.target.checked ? sharedPasswordToken : '')
                }
                className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
              />
              <span>Usar a mesma senha gerada na Ação #1 ({firstPrefix})</span>
            </label>
          )}
        </div>
      )}
    </div>
  );
}
