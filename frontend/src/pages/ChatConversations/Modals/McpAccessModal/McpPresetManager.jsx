import React, { useState } from 'react';
import { toast } from 'react-hot-toast';
import { FiPlus, FiEdit2, FiTrash2, FiSave, FiArrowLeft } from 'react-icons/fi';

import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';
import McpActionsSection from '../../../Integrations/components/MappingsConfig/McpActionsSection';

export default function McpPresetManager({
  presets = [],
  templates = [],
  activeClientId,
  onPresetsChanged,
  onBack,
  hideBackButton = false,
}) {
  const [editingPreset, setEditingPreset] = useState(null);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [mcpActions, setMcpActions] = useState([]);
  const [defaultDeliveryMode, setDefaultDeliveryMode] = useState('template');
  const [templateName, setTemplateName] = useState('');
  const [templateVariablesText, setTemplateVariablesText] = useState(
    'E-mail: {{create_student.email}}\nSenha: {{create_student.password}}'
  );
  const [freeMessageTemplate, setFreeMessageTemplate] = useState('');
  const [savePrivateNote, setSavePrivateNote] = useState(true);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const openNewForm = () => {
    setEditingPreset({ id: null });
    setName('');
    setDescription('');
    setMcpActions([]);
    setDefaultDeliveryMode('template');
    setTemplateName('');
    setTemplateVariablesText('E-mail: {{create_student.email}}\nSenha: {{create_student.password}}');
    setFreeMessageTemplate('');
    setSavePrivateNote(true);
  };

  const openEditForm = (preset) => {
    setEditingPreset(preset);
    setName(preset.name || '');
    setDescription(preset.description || '');
    setMcpActions(Array.isArray(preset.mcp_actions) ? preset.mcp_actions : []);
    setDefaultDeliveryMode(preset.default_delivery_mode || 'template');
    setTemplateName(preset.template_name || '');
    setTemplateVariablesText((preset.template_variables || []).join('\n'));
    setFreeMessageTemplate(preset.free_message_template || '');
    setSavePrivateNote(preset.save_private_note !== false);
  };

  const handleSave = async (e) => {
    if (e?.preventDefault) e.preventDefault();
    if (e?.stopPropagation) e.stopPropagation();
    if (!name.trim()) {
      toast.error('Informe o nome do Preset.');
      return;
    }
    if (!mcpActions.length) {
      toast.error('Adicione pelo menos uma ação MCP ao combo.');
      return;
    }

    setSaving(true);
    try {
      const parsedVars = templateVariablesText
        .split('\n')
        .map((line) => line.trim())
        .filter(Boolean);

      const body = {
        name: name.trim(),
        description: description.trim() || null,
        mcp_actions: mcpActions,
        default_delivery_mode: defaultDeliveryMode,
        template_name: templateName || null,
        template_language: 'pt_BR',
        template_variables: parsedVars,
        free_message_template: freeMessageTemplate.trim() || null,
        save_private_note: savePrivateNote,
        is_active: true,
      };

      const isEdit = Boolean(editingPreset?.id);
      const url = isEdit
        ? `${API_URL}/mcp-presets/${editingPreset.id}`
        : `${API_URL}/mcp-presets`;

      const res = await fetchWithAuth(
        url,
        {
          method: isEdit ? 'PUT' : 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        },
        activeClientId
      );

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Falha ao salvar preset MCP.');
      }

      toast.success(isEdit ? 'Preset atualizado com sucesso!' : 'Preset criado com sucesso!');
      setEditingPreset(null);
      await onPresetsChanged();
    } catch (err) {
      toast.error(err.message || 'Erro ao salvar preset.');
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      const res = await fetchWithAuth(
        `${API_URL}/mcp-presets/${deleteTarget.id}`,
        { method: 'DELETE' },
        activeClientId
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Falha ao excluir preset.');
      }
      toast.success('Preset removido com sucesso!');
      setDeleteTarget(null);
      await onPresetsChanged();
    } catch (err) {
      toast.error(err.message || 'Erro ao excluir preset.');
    } finally {
      setDeleting(false);
    }
  };

  if (editingPreset) {
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between border-b border-white/10 pb-3">
          <button
            type="button"
            onClick={() => setEditingPreset(null)}
            className="text-xs font-semibold text-gray-300 hover:text-white flex items-center gap-1.5 cursor-pointer"
          >
            <FiArrowLeft size={14} /> Voltar para lista de Presets
          </button>
          <span className="text-xs font-bold text-indigo-400">
            {editingPreset.id ? 'Editar Preset' : 'Novo Preset de Combo MCP'}
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label className="block text-[11px] font-bold text-gray-300 mb-1">
              Nome do Preset *
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Ex: Combo Bússola + Comunidade (1 Ano)"
              className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white outline-none focus:border-indigo-500"
            />
          </div>
          <div>
            <label className="block text-[11px] font-bold text-gray-300 mb-1">
              Descrição curta
            </label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Ex: Libera Área de Membros + App Bússola com mesma senha"
              className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white outline-none focus:border-indigo-500"
            />
          </div>
        </div>

        <McpActionsSection
          mapping={{ mcp_actions: mcpActions }}
          mIndex={0}
          updateMapping={(_, __, next) => setMcpActions(next)}
          allowPresetImport={false}
        />

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 bg-white/[0.02] border border-white/10 rounded-xl p-3">
          <div>
            <label className="block text-[11px] font-bold text-gray-300 mb-1">
              Modo de Entrega Padrão
            </label>
            <select
              value={defaultDeliveryMode}
              onChange={(e) => setDefaultDeliveryMode(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white outline-none"
            >
              <option value="template">Disparar Template Oficial</option>
              <option value="free_message">Preencher Mensagem Livre (Janela 24h)</option>
              <option value="note_only">Só Criar + Nota Privada</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-bold text-gray-300 mb-1">
              Template Padrão
            </label>
            <select
              value={templateName}
              onChange={(e) => setTemplateName(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white outline-none"
            >
              <option value="">Selecione um template...</option>
              {templates.map((t) => (
                <option key={t.id || t.name} value={t.name}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-bold text-gray-300 mb-1">
              Variáveis do Template (1 linha por variável: {'{{1}}'}, {'{{2}}'}...)
            </label>
            <textarea
              rows={3}
              value={templateVariablesText}
              onChange={(e) => setTemplateVariablesText(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white font-mono outline-none"
            />
          </div>
          <div>
            <label className="block text-[11px] font-bold text-gray-300 mb-1">
              Mensagem Livre Padrão (opcional)
            </label>
            <textarea
              rows={3}
              value={freeMessageTemplate}
              onChange={(e) => setFreeMessageTemplate(e.target.value)}
              placeholder="Olá {{first_name}}! E-mail: {{email}} | Senha: {{mcp_password}}"
              className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white outline-none"
            />
          </div>
        </div>

        <label className="flex items-center gap-2 text-xs text-gray-300 cursor-pointer">
          <input
            type="checkbox"
            checked={savePrivateNote}
            onChange={(e) => setSavePrivateNote(e.target.checked)}
            className="rounded border-gray-500 text-indigo-600"
          />
          Salvar Nota Privada na conversa por padrão
        </label>

        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={handleSave}
            disabled={saving}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold rounded-xl flex items-center gap-1.5 disabled:opacity-60 cursor-pointer"
          >
            <FiSave size={14} /> {saving ? 'Salvando...' : 'Salvar Preset'}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        {hideBackButton ? (
          <p className="text-xs text-gray-400">
            Combos configurados aqui ficam disponíveis automaticamente nos Gatilhos de Webhook e no Chat.
          </p>
        ) : (
          <button
            type="button"
            onClick={onBack}
            className="text-xs font-semibold text-gray-300 hover:text-white flex items-center gap-1.5 cursor-pointer"
          >
            <FiArrowLeft size={14} /> Voltar para Execução
          </button>
        )}
        <button
          type="button"
          onClick={openNewForm}
          className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold rounded-xl flex items-center gap-1.5 cursor-pointer shrink-0"
        >
          <FiPlus size={14} /> Novo Preset
        </button>
      </div>

      {presets.length === 0 ? (
        <div className="text-center py-8 text-xs text-gray-400 border border-dashed border-white/10 rounded-xl">
          Nenhum preset cadastrado ainda. Clique em <b>Novo Preset</b> para montar seu primeiro combo.
        </div>
      ) : (
        <div className="space-y-2">
          {presets.map((p) => (
            <div
              key={p.id}
              className="flex items-center justify-between gap-3 p-3 rounded-xl bg-white/[0.03] border border-white/10"
            >
              <div>
                <div className="text-xs font-bold text-white">{p.name}</div>
                <div className="text-[11px] text-gray-400">
                  {p.description || `${(p.mcp_actions || []).length} ação(ões) MCP`}
                </div>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => openEditForm(p)}
                  aria-label={`Editar preset ${p.name}`}
                  className="p-2 text-gray-300 hover:text-indigo-400 hover:bg-indigo-500/10 rounded-lg cursor-pointer"
                >
                  <FiEdit2 size={14} />
                </button>
                <button
                  type="button"
                  onClick={() => setDeleteTarget(p)}
                  aria-label={`Excluir preset ${p.name}`}
                  className="p-2 text-gray-300 hover:text-red-400 hover:bg-red-500/10 rounded-lg cursor-pointer"
                >
                  <FiTrash2 size={14} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {deleteTarget && (
        <div className="fixed inset-0 z-[10000] bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-[#111827] border border-white/10 rounded-2xl max-w-md w-full p-5 space-y-4 shadow-2xl">
            <h4 className="text-sm font-bold text-white">Excluir Preset MCP</h4>
            <p className="text-xs text-gray-300">
              Tem certeza que deseja excluir o preset <b>{deleteTarget.name}</b>?
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                disabled={deleting}
                className="px-3.5 py-2 text-xs font-semibold text-gray-300 bg-white/5 hover:bg-white/10 rounded-xl cursor-pointer"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={deleting}
                className="px-3.5 py-2 text-xs font-bold text-white bg-red-600 hover:bg-red-700 rounded-xl disabled:opacity-60 cursor-pointer"
              >
                {deleting ? 'Excluindo...' : 'Confirmar Exclusão'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
