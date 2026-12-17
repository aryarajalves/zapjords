import React from 'react';
import { FiTag } from 'react-icons/fi';

import { LabelMultiSelect, uniqueLabels } from '../../../../../components/LabelFolderGroups';
import ContactSaveFieldsSection from '../ContactSaveFieldsSection';

export default function ContactTabContent({
  mapping,
  mIndex,
  updateMapping,
  chatwootLabels,
  existingInternalTags,
}) {
  const shouldUpdateContact = mapping.update_contact_on_trigger !== false;

  // Cadastro único: as duas listas antigas (conversa + internas) viram um campo só
  const labelOptions = React.useMemo(
    () => uniqueLabels([...(chatwootLabels || []), ...(existingInternalTags || [])]),
    [chatwootLabels, existingInternalTags]
  );
  const selectedLabels = React.useMemo(() => {
    const conv = Array.isArray(mapping.chatwoot_label) ? mapping.chatwoot_label : String(mapping.chatwoot_label || '').split(',');
    const internal = String(mapping.internal_tags || '').split(',');
    return uniqueLabels([...conv, ...internal]);
  }, [mapping.chatwoot_label, mapping.internal_tags]);

  const handleLabelsChange = (labels) => {
    updateMapping(mIndex, { chatwoot_label: labels, internal_tags: '' });
  };

  return (
    <div className="p-5 space-y-4">
      {/* Toggle: Atualizar contato */}
      <div className="flex items-center justify-between p-4 bg-gray-50 dark:bg-white/[0.03] rounded-xl border border-gray-100 dark:border-white/5">
        <div>
          <p className="text-xs font-black text-gray-700 dark:text-gray-200 uppercase tracking-widest">
            Atualizar contato na aba Contatos
          </p>
          <p className="text-[11px] text-gray-400 mt-0.5">
            Quando ativado, o contato é criado/atualizado na aba Contatos ao disparar este gatilho
          </p>
        </div>
        <label className="relative inline-flex items-center cursor-pointer ml-4 flex-shrink-0">
          <input
            type="checkbox"
            className="sr-only peer"
            checked={shouldUpdateContact}
            onChange={(e) => updateMapping(mIndex, 'update_contact_on_trigger', e.target.checked)}
          />
          <div className="w-9 h-5 bg-gray-200 peer-focus:outline-none rounded-full peer dark:bg-slate-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all dark:border-slate-600 peer-checked:bg-blue-600"></div>
        </label>
      </div>

      <div className="space-y-2">
        <label className="text-[10px] font-black text-gray-400 dark:text-gray-500 uppercase tracking-widest flex items-center gap-1.5 px-1">
          <FiTag size={12} /> Etiquetas
        </label>
        <LabelMultiSelect
          id={`mapping-${mIndex}-labels`}
          value={selectedLabels}
          onChange={handleLabelsChange}
          options={labelOptions}
          placeholder="Adicione etiquetas..."
        />
        <p className="text-[11px] text-gray-400 px-1">Aplicadas ao contato e à conversa (cadastro único de etiquetas).</p>
      </div>

      {/* Campos do contato */}
      {shouldUpdateContact && (
        <ContactSaveFieldsSection mapping={mapping} mIndex={mIndex} updateMapping={updateMapping} />
      )}
    </div>
  );
}
