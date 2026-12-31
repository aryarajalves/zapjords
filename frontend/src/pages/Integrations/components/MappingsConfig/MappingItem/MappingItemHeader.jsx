import React from 'react';
import { FiPlay, FiTrash2, FiChevronDown } from 'react-icons/fi';
import { BsPinAngle, BsPinAngleFill } from 'react-icons/bs';
import { EVENT_TYPES } from '../../../constants';
import { formatFeedbackFilterDisplay } from '../FeedbackFilterMultiSelect';
import { formatProductFilterDisplay, parseProductFilterToArray } from '../ProductFilterMultiSelect';

export default function MappingItemHeader({
  mapping,
  mIndex,
  isExpanded,
  toggleMapping,
  updateMapping,
  removeMapping,
  onTogglePin,
  isPinning = false,
  templates,
}) {
  const isPinned = Boolean(mapping.is_pinned);
  const eventLabel = EVENT_TYPES.find(e => e.value === mapping.event_type)?.label || 'Evento';
  const selectedTemplate = templates.find(t => String(t.id) === String(mapping.template_id));
  const abEnabled = Boolean(mapping.ab_test_config?.enabled);
  const abVariantsCount = Array.isArray(mapping.ab_test_config?.variants)
    ? mapping.ab_test_config.variants.length
    : 0;
  const feedbackBadge = mapping.feedback_filter && mapping.feedback_filter !== 'all'
    ? formatFeedbackFilterDisplay(mapping.feedback_filter)
    : null;

  return (
    <div
      className={`px-6 py-4 border-b border-gray-100 dark:border-white/5 flex justify-between items-center cursor-pointer transition-colors ${
        isPinned
          ? 'bg-amber-500/[0.06] hover:bg-amber-500/[0.1]'
          : 'bg-gray-50/50 dark:bg-white/[0.03] hover:bg-gray-100/50 dark:hover:bg-white/[0.05]'
      }`}
      onClick={() => toggleMapping(mIndex)}
    >
      <div className="flex items-center gap-3">
        <div className={`w-8 h-8 rounded-xl flex items-center justify-center transition-all ${isExpanded ? 'bg-blue-500/20 text-blue-500' : 'bg-gray-500/10 text-gray-500'}`}>
          <FiPlay size={14} className={isExpanded ? 'fill-current' : ''} />
        </div>
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-xs font-black text-gray-900 dark:text-white uppercase tracking-widest">
              Gatilho #{mIndex + 1}: {eventLabel}{parseProductFilterToArray(mapping.product_name).length > 0 ? ` (${formatProductFilterDisplay(mapping.product_name)})` : ''}
            </span>
            {isPinned && (
              <span className="text-[9px] font-black px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-400 border border-amber-500/30 normal-case tracking-normal inline-flex items-center gap-1">
                <BsPinAngleFill size={9} /> Fixado
              </span>
            )}
            {abEnabled && (
              <span className="text-[9px] font-black px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 border border-indigo-500/30 normal-case tracking-normal">
                🧪 A/B ({abVariantsCount || 2})
              </span>
            )}
            {feedbackBadge && (
              <span className="text-[9px] font-bold px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20 normal-case tracking-normal">
                {feedbackBadge}
              </span>
            )}
          </div>
          {!isExpanded && (mapping.template_id || abEnabled) && (
            <div className="text-[9px] text-gray-500 font-bold mt-0.5">
              {abEnabled
                ? `Teste A/B ativo (${abVariantsCount || 2} templates com failover)`
                : `Template: ${selectedTemplate?.name || '...'}`}
            </div>
          )}
        </div>
      </div>
      <div className="flex items-center gap-3" onClick={(e) => e.stopPropagation()}>
        {onTogglePin && (
          <button
            type="button"
            onClick={() => onTogglePin(mIndex)}
            disabled={isPinning}
            title={isPinned ? 'Desafixar gatilho do topo' : 'Fixar gatilho no topo'}
            aria-label={isPinned ? 'Desafixar gatilho do topo' : 'Fixar gatilho no topo'}
            className={`p-2 rounded-lg transition-all cursor-pointer active:scale-90 disabled:opacity-50 ${
              isPinned
                ? 'text-amber-400 bg-amber-400/10 hover:bg-amber-400/20'
                : 'text-gray-400 hover:text-amber-400 hover:bg-amber-500/10 opacity-60 hover:opacity-100'
            }`}
          >
            {isPinning ? (
              <span className="w-3.5 h-3.5 border-2 border-amber-400 border-t-transparent rounded-full animate-spin inline-block" />
            ) : isPinned ? (
              <BsPinAngleFill size={14} />
            ) : (
              <BsPinAngle size={14} />
            )}
          </button>
        )}
        <label className="relative inline-flex items-center cursor-pointer">
          <input
            type="checkbox"
            className="sr-only peer"
            checked={mapping.is_active}
            onChange={(e) => updateMapping(mIndex, 'is_active', e.target.checked)}
          />
          <div className="w-9 h-5 bg-gray-200 peer-focus:outline-none rounded-full peer dark:bg-slate-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all dark:border-slate-600 peer-checked:bg-blue-600"></div>
        </label>
        <button
          type="button"
          onClick={() => removeMapping(mIndex)}
          className="p-2 text-gray-400 hover:text-red-500 transition-all hover:bg-red-50 dark:hover:bg-red-900/20 rounded-lg"
        >
          <FiTrash2 size={16} />
        </button>
        <div className={`transition-transform duration-300 ${isExpanded ? 'rotate-180' : ''}`}>
          <FiChevronDown size={18} className="text-gray-400" />
        </div>
      </div>
    </div>
  );
}
