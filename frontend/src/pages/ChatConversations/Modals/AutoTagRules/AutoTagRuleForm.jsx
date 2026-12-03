import React, { useState, useEffect } from 'react';
import { FiPlus, FiTag, FiUser, FiX } from 'react-icons/fi';

const MAX_TAG_LEN = 25;

export default function AutoTagRuleForm({
  editingRule,
  availableAgents = [],
  availableLabels = [],
  saving,
  onCancel,
  onSave,
}) {
  const [name, setName] = useState('');
  const [keywords, setKeywords] = useState([]);
  const [keywordInput, setKeywordInput] = useState('');
  const [matchType, setMatchType] = useState('contains');
  const [triggerScope, setTriggerScope] = useState('any_message');
  const [conversationLabels, setConversationLabels] = useState([]);
  const [convoLabelInput, setConvoLabelInput] = useState('');
  const [contactTags, setContactTags] = useState([]);
  const [contactTagInput, setContactTagInput] = useState('');
  const [assignUserId, setAssignUserId] = useState('');
  const [assignOnlyIfUnassigned, setAssignOnlyIfUnassigned] = useState(true);

  useEffect(() => {
    if (editingRule) {
      setName(editingRule.name || '');
      setKeywords(editingRule.keywords || []);
      setMatchType(editingRule.match_type || 'contains');
      setTriggerScope(editingRule.trigger_scope || 'any_message');
      setConversationLabels(editingRule.conversation_labels || []);
      setContactTags(editingRule.contact_tags || []);
      setAssignUserId(editingRule.assign_user_id ? String(editingRule.assign_user_id) : '');
      setAssignOnlyIfUnassigned(editingRule.assign_only_if_unassigned ?? true);
    } else {
      setName('');
      setKeywords([]);
      setMatchType('contains');
      setTriggerScope('any_message');
      setConversationLabels([]);
      setContactTags([]);
      setAssignUserId('');
      setAssignOnlyIfUnassigned(true);
    }
    setKeywordInput('');
    setConvoLabelInput('');
    setContactTagInput('');
  }, [editingRule]);

  const addItem = (val, list, setter, inputSetter, maxLen = 150) => {
    const clean = val.trim().slice(0, maxLen);
    if (!clean) return;
    if (!list.some((x) => x.toLowerCase() === clean.toLowerCase())) {
      setter([...list, clean]);
    }
    inputSetter('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const pendingKw = keywordInput.trim();
    const finalKeywords = pendingKw && !keywords.some((k) => k.toLowerCase() === pendingKw.toLowerCase())
      ? [...keywords, pendingKw]
      : keywords;

    const pendingLbl = convoLabelInput.trim().slice(0, MAX_TAG_LEN);
    const finalLabels = pendingLbl && !conversationLabels.some((l) => l.toLowerCase() === pendingLbl.toLowerCase())
      ? [...conversationLabels, pendingLbl]
      : conversationLabels;

    const pendingTag = contactTagInput.trim().slice(0, MAX_TAG_LEN);
    const finalTags = pendingTag && !contactTags.some((t) => t.toLowerCase() === pendingTag.toLowerCase())
      ? [...contactTags, pendingTag]
      : contactTags;

    await onSave({
      name: name.trim(),
      keywords: finalKeywords,
      match_type: matchType,
      trigger_scope: triggerScope,
      conversation_labels: finalLabels,
      contact_tags: finalTags,
      assign_user_id: assignUserId ? Number(assignUserId) : null,
      clear_assign_user: !assignUserId,
      assign_only_if_unassigned: assignOnlyIfUnassigned,
    });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4 p-4 rounded-xl bg-slate-800/60 border border-slate-700">
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-bold text-white">
          {editingRule ? 'Editar Regra Automática' : 'Nova Regra Automática'}
        </h4>
        <button type="button" onClick={onCancel} className="text-xs text-slate-400 hover:text-white cursor-pointer">
          Voltar para lista
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="sm:col-span-1">
          <label className="block text-xs font-bold text-slate-300 mb-1">Nome da Regra *</label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={120}
            required
            placeholder="Ex: Interesse Bússola"
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white focus:outline-none focus:border-blue-500"
          />
        </div>
        <div>
          <label className="block text-xs font-bold text-slate-300 mb-1">Correspondência</label>
          <select value={matchType} onChange={(e) => setMatchType(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white">
            <option value="contains">Contém a frase</option>
            <option value="exact">Mensagem exata</option>
            <option value="starts_with">Começa com</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-bold text-slate-300 mb-1">Quando avaliar</label>
          <select value={triggerScope} onChange={(e) => setTriggerScope(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white">
            <option value="any_message">Qualquer mensagem do cliente</option>
            <option value="first_message">Apenas 1ª mensagem</option>
          </select>
        </div>
      </div>

      {/* Palavras/Frases gatilho */}
      <div className="space-y-1.5">
        <label className="block text-xs font-bold text-slate-300">Palavras ou Frases Gatilho * (ignora acentos/maiúsculas)</label>
        <div className="flex flex-wrap gap-1.5">
          {keywords.map((kw, idx) => (
            <span key={idx} className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs bg-blue-500/20 text-blue-300 border border-blue-500/30">
              {kw}
              <button type="button" onClick={() => setKeywords((p) => p.filter((_, i) => i !== idx))} className="hover:text-white cursor-pointer"><FiX size={11} /></button>
            </span>
          ))}
        </div>
        <div className="flex gap-2">
          <input
            type="text"
            value={keywordInput}
            onChange={(e) => setKeywordInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                addItem(keywordInput, keywords, setKeywords, setKeywordInput, 150);
              }
            }}
            placeholder="Ex: Bussola Astrologica"
            className="flex-1 px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
          <button type="button" onClick={() => addItem(keywordInput, keywords, setKeywords, setKeywordInput, 150)} className="px-3 py-1.5 rounded-xl text-xs font-bold bg-slate-700 hover:bg-slate-600 text-white cursor-pointer">
            <FiPlus size={13} />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {/* Marcadores na Conversa */}
        <div className="space-y-1.5">
          <label className="flex items-center gap-1 text-xs font-bold text-slate-300">
            <FiTag size={12} className="text-blue-400" /> Marcadores na Conversa (máx 25 chars)
          </label>
          <div className="flex flex-wrap gap-1">
            {conversationLabels.map((lbl, idx) => (
              <span key={idx} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                {lbl}
                <button type="button" onClick={() => setConversationLabels((p) => p.filter((_, i) => i !== idx))} className="cursor-pointer"><FiX size={10} /></button>
              </span>
            ))}
          </div>
          <div className="flex gap-1.5">
            <input
              type="text"
              value={convoLabelInput}
              onChange={(e) => setConvoLabelInput(e.target.value.slice(0, MAX_TAG_LEN))}
              maxLength={MAX_TAG_LEN}
              placeholder="Ex: lead_bussola"
              className="flex-1 px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            />
            <button type="button" onClick={() => addItem(convoLabelInput, conversationLabels, setConversationLabels, setConvoLabelInput, MAX_TAG_LEN)} className="px-2.5 py-1.5 rounded-xl text-xs font-bold bg-slate-700 text-white cursor-pointer">
              <FiPlus size={13} />
            </button>
          </div>
          {availableLabels.length > 0 && (
            <div className="flex flex-wrap gap-1 pt-0.5">
              {availableLabels.slice(0, 6).map((lbl) => (
                <button key={lbl} type="button" onClick={() => addItem(lbl, conversationLabels, setConversationLabels, setConvoLabelInput, MAX_TAG_LEN)} className="text-[10px] px-2 py-0.5 rounded bg-slate-900 text-slate-400 hover:text-white border border-slate-700 cursor-pointer">
                  + {lbl}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Etiquetas no Contato */}
        <div className="space-y-1.5">
          <label className="flex items-center gap-1 text-xs font-bold text-slate-300">
            <FiUser size={12} className="text-amber-400" /> Etiquetas no Contato (máx 25 chars)
          </label>
          <div className="flex flex-wrap gap-1">
            {contactTags.map((tag, idx) => (
              <span key={idx} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] bg-amber-500/20 text-amber-300 border border-amber-500/30">
                {tag}
                <button type="button" onClick={() => setContactTags((p) => p.filter((_, i) => i !== idx))} className="cursor-pointer"><FiX size={10} /></button>
              </span>
            ))}
          </div>
          <div className="flex gap-1.5">
            <input
              type="text"
              value={contactTagInput}
              onChange={(e) => setContactTagInput(e.target.value.slice(0, MAX_TAG_LEN))}
              maxLength={MAX_TAG_LEN}
              placeholder="Ex: interesse_bussola"
              className="flex-1 px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            />
            <button type="button" onClick={() => addItem(contactTagInput, contactTags, setContactTags, setContactTagInput, MAX_TAG_LEN)} className="px-2.5 py-1.5 rounded-xl text-xs font-bold bg-slate-700 text-white cursor-pointer">
              <FiPlus size={13} />
            </button>
          </div>
        </div>
      </div>

      {/* Atendente */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center pt-1">
        <div>
          <label className="block text-xs font-bold text-slate-300 mb-1">Atribuir ao Atendente (Opcional)</label>
          <select value={assignUserId} onChange={(e) => setAssignUserId(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white">
            <option value="">Não atribuir atendente</option>
            {availableAgents.map((ag) => (
              <option key={ag.id} value={String(ag.id)}>{ag.full_name || ag.email}</option>
            ))}
          </select>
        </div>
        <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer mt-4 sm:mt-5">
          <input type="checkbox" checked={assignOnlyIfUnassigned} onChange={(e) => setAssignOnlyIfUnassigned(e.target.checked)} />
          <span>Só atribuir se a conversa estiver sem atendente</span>
        </label>
      </div>

      <div className="flex justify-end gap-2 pt-2 border-t border-slate-700">
        <button type="button" onClick={onCancel} className="px-4 py-2 rounded-xl text-xs font-bold bg-slate-700 hover:bg-slate-600 text-slate-200 cursor-pointer">
          Cancelar
        </button>
        <button type="submit" disabled={saving || !name.trim()} className="px-4 py-2 rounded-xl text-xs font-bold bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50 cursor-pointer">
          {saving ? 'Salvando...' : editingRule ? 'Salvar Regra' : 'Criar Regra'}
        </button>
      </div>
    </form>
  );
}
