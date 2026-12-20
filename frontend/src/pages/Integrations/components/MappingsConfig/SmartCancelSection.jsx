import React, { useState } from 'react';
import { FiChevronDown, FiShield } from 'react-icons/fi';
import SearchableSelect from '../SearchableSelect';
import { EVENT_TYPES } from '../../constants';

const SmartCancelSection = ({ mapping, mIndex, updateMapping }) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const selectedCount = (mapping.cancel_event_types || []).length;

  return (
    <div className="pt-6 border-t border-gray-50 dark:border-slate-800">
      <div className="bg-red-500/5 border border-red-500/10 rounded-2xl p-5 space-y-4">
        <div
          role="button"
          tabIndex={0}
          aria-expanded={isExpanded}
          data-testid="smart-cancel-accordion-toggle"
          onClick={() => setIsExpanded((prev) => !prev)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              setIsExpanded((prev) => !prev);
            }
          }}
          className="flex items-center justify-between gap-3 cursor-pointer select-none"
        >
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-8 h-8 bg-red-500/10 rounded-lg flex items-center justify-center text-red-500 shrink-0">
              <FiShield size={16} />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <h5 className="text-[11px] font-black text-red-600 dark:text-red-400 uppercase tracking-tight">
                  Interrupção Inteligente
                </h5>
                {mapping.cancel_pending_on_trigger && selectedCount > 0 && !isExpanded && (
                  <span className="px-1.5 py-0.5 rounded-full bg-red-500/15 text-red-400 text-[9px] font-bold">
                    {selectedCount} evento{selectedCount > 1 ? 's' : ''}
                  </span>
                )}
              </div>
              <p className="text-[9px] text-gray-500">
                Cancele mensagens de outros gatilhos quando este for disparado
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <label
              className="relative inline-flex items-center cursor-pointer"
              onClick={(e) => e.stopPropagation()}
            >
              <input
                type="checkbox"
                data-testid="smart-cancel-switch"
                className="sr-only peer"
                checked={mapping.cancel_pending_on_trigger}
                onChange={(e) => updateMapping(mIndex, 'cancel_pending_on_trigger', e.target.checked)}
              />
              <div className="w-9 h-5 bg-gray-200 peer-focus:outline-none rounded-full peer dark:bg-slate-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all dark:border-slate-600 peer-checked:bg-red-600"></div>
            </label>
            <FiChevronDown
              size={16}
              className={`text-red-400 transition-transform duration-200 ${isExpanded ? 'rotate-180' : ''}`}
            />
          </div>
        </div>

        {isExpanded && (
          mapping.cancel_pending_on_trigger ? (
            <div data-testid="smart-cancel-content" className="pt-2 border-t border-red-500/10">
              <label className="text-[9px] font-black text-red-400/80 uppercase tracking-[0.2em] mb-2 block">
                Gatilhos a cancelar:
              </label>
              <SearchableSelect
                isMulti={true}
                options={EVENT_TYPES.map(e => ({ value: e.value, label: e.label }))}
                value={mapping.cancel_event_types || []}
                onChange={(val) => updateMapping(mIndex, 'cancel_event_types', val)}
                placeholder="Escolha os eventos..."
                colorClass="focus-within:ring-red-500/20"
              />
              <p className="mt-2 text-[9px] text-red-400/60 italic font-medium leading-tight">
                * Quando o evento {EVENT_TYPES.find(e => e.value === mapping.event_type)?.label} ocorrer, qualquer mensagem pendente na fila dos eventos selecionados acima será cancelada e seus templates serão bloqueados por 24 horas para este contato.
              </p>
            </div>
          ) : (
            <p
              data-testid="smart-cancel-disabled-hint"
              className="pt-2 border-t border-red-500/10 text-[10px] text-gray-500 italic"
            >
              Ative a chave ao lado para escolher os gatilhos a cancelar.
            </p>
          )
        )}
      </div>
    </div>
  );
};

export default SmartCancelSection;
