import React, { useEffect, useState, useCallback } from 'react';
import { toast } from 'react-hot-toast';
import { FiKey, FiSettings, FiCopy, FiCheck, FiSend, FiAlertCircle } from 'react-icons/fi';

import { API_URL } from '../../../../config';
import { fetchWithAuth, useAuth } from '../../../../AuthContext';
import McpActionsSection from '../../../Integrations/components/MappingsConfig/McpActionsSection';
import McpPresetManager from './McpPresetManager';

export default function McpAccessModal({
  isOpen,
  onClose,
  selectedConvo,
  activeClient,
  timeLeft24h,
  onFillChatInput,
  onRefreshMessages,
}) {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin' || user?.role === 'super_admin';
  const isWindowClosed =
    !timeLeft24h ||
    timeLeft24h === 'Janela Fechada' ||
    String(timeLeft24h).toLowerCase().includes('fechada');

  const [presets, setPresets] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [showPresetManager, setShowPresetManager] = useState(false);

  const [selectedPresetId, setSelectedPresetId] = useState('');
  const [manualActions, setManualActions] = useState([]);
  const [contactName, setContactName] = useState('');
  const [contactEmail, setContactEmail] = useState('');
  const [contactPhone, setContactPhone] = useState('');
  const [deliveryMode, setDeliveryMode] = useState('template');
  const [templateName, setTemplateName] = useState('');
  const [templateVariables, setTemplateVariables] = useState([]);
  const [freeMessageText, setFreeMessageText] = useState('');
  const [savePrivateNote, setSavePrivateNote] = useState(true);

  const [executing, setExecuting] = useState(false);
  const [resultData, setResultData] = useState(null);
  const [copiedField, setCopiedField] = useState(null);

  const loadData = useCallback(async () => {
    if (!activeClient?.id) return;
    try {
      const [presetsRes, tplRes] = await Promise.all([
        fetchWithAuth(`${API_URL}/mcp-presets?page=1&limit=100`, {}, activeClient.id),
        fetchWithAuth(`${API_URL}/whatsapp/templates?include_archived=false`, {}, activeClient.id),
      ]);
      if (presetsRes.ok) {
        const pData = await presetsRes.json();
        setPresets(pData?.items || []);
      }
      if (tplRes.ok) {
        const tData = await tplRes.json();
        const approved = (Array.isArray(tData) ? tData : tData?.templates || []).filter(
          (t) => t.status === 'APPROVED'
        );
        setTemplates(approved);
      }
    } catch {
      toast.error('Erro ao carregar presets MCP.');
    }
  }, [activeClient?.id]);

  useEffect(() => {
    if (!isOpen) return;
    setShowPresetManager(false);
    setResultData(null);
    setContactName(selectedConvo?.contact_name || '');
    setContactEmail(selectedConvo?.email || '');
    setContactPhone(selectedConvo?.phone || '');
    loadData();
  }, [isOpen, selectedConvo, loadData]);

  const handleSelectPreset = (presetId) => {
    setSelectedPresetId(presetId);
    const found = presets.find((p) => String(p.id) === String(presetId));
    if (!found) return;
    setDeliveryMode(
      found.default_delivery_mode === 'free_message' && isWindowClosed
        ? 'template'
        : found.default_delivery_mode || 'template'
    );
    setTemplateName(found.template_name || '');
    setTemplateVariables(Array.isArray(found.template_variables) ? found.template_variables : []);
    setFreeMessageText(found.free_message_template || '');
    setSavePrivateNote(found.save_private_note !== false);
  };

  const handleExecute = async (e) => {
    e.preventDefault();
    if (!selectedConvo?.id) return;
    if (!contactName.trim() || !contactEmail.trim()) {
      toast.error('Nome e E-mail do aluno são obrigatórios.');
      return;
    }
    if (!selectedPresetId && manualActions.length === 0) {
      toast.error('Escolha um Preset ou configure uma ação MCP manual.');
      return;
    }

    setExecuting(true);
    try {
      const payload = {
        preset_id: selectedPresetId ? Number(selectedPresetId) : null,
        mcp_actions: selectedPresetId ? null : manualActions,
        contact_name: contactName.trim(),
        contact_email: contactEmail.trim(),
        contact_phone: contactPhone.trim() || null,
        delivery_mode: deliveryMode,
        template_name: templateName || null,
        template_language: 'pt_BR',
        template_variables: templateVariables,
        free_message_text: freeMessageText || null,
        save_private_note: savePrivateNote,
      };

      const res = await fetchWithAuth(
        `${API_URL}/mcp-presets/execute-chat/${selectedConvo.id}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        },
        activeClient?.id
      );

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Falha ao criar acessos via MCP.');
      }

      setResultData(data);
      toast.success('Acessos criados com sucesso!');
      if (deliveryMode === 'free_message' && data.rendered_message && onFillChatInput) {
        onFillChatInput(data.rendered_message);
      }
      if (onRefreshMessages) {
        onRefreshMessages();
      }
    } catch (err) {
      toast.error(err.message || 'Erro ao executar ações MCP.');
    } finally {
      setExecuting(false);
    }
  };

  const copyText = async (key, text) => {
    try {
      await navigator.clipboard.writeText(text || '');
      setCopiedField(key);
      toast.success('Copiado!');
      setTimeout(() => setCopiedField(null), 1500);
    } catch {
      toast.error('Não foi possível copiar.');
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[9999] bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-[#111827] border border-white/10 rounded-2xl max-w-3xl w-full max-h-[90vh] flex flex-col overflow-hidden shadow-2xl">
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/10 bg-[#0b1120]">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-xl bg-indigo-500/15 text-indigo-400">
              <FiKey size={18} />
            </div>
            <div>
              <h3 className="text-sm font-bold text-white">Criar Acessos MCP pelo Chat</h3>
              <p className="text-[11px] text-gray-400">
                Libera contas nas plataformas integradas e entrega direto nesta conversa.
              </p>
            </div>
          </div>
          {isAdmin && !showPresetManager && !resultData && (
            <button
              type="button"
              onClick={() => setShowPresetManager(true)}
              className="px-3 py-1.5 text-xs font-bold text-indigo-300 bg-indigo-500/10 hover:bg-indigo-500/20 border border-indigo-500/30 rounded-xl flex items-center gap-1.5 cursor-pointer"
            >
              <FiSettings size={13} /> Gerenciar Presets
            </button>
          )}
        </div>

        <div className="p-5 overflow-y-auto flex-1 space-y-4">
          {showPresetManager ? (
            <McpPresetManager
              presets={presets}
              templates={templates}
              activeClientId={activeClient?.id}
              onPresetsChanged={loadData}
              onBack={() => setShowPresetManager(false)}
            />
          ) : resultData ? (
            <div className="space-y-4">
              <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs font-semibold">
                Contas criadas com sucesso!{' '}
                {resultData.delivery_status === 'template_sent' && 'Template enviado na conversa.'}
                {resultData.delivery_status === 'message_prepared' && 'Mensagem preenchida no campo do chat.'}
              </div>
              <div className="space-y-2 bg-white/[0.03] border border-white/10 rounded-xl p-4">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-gray-400">E-mail:</span>
                  <div className="flex items-center gap-2 font-mono text-white">
                    <span>{resultData.created_credentials?.email}</span>
                    <button
                      type="button"
                      onClick={() => copyText('email', resultData.created_credentials?.email)}
                      className="p-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-indigo-300 cursor-pointer"
                    >
                      {copiedField === 'email' ? <FiCheck size={13} /> : <FiCopy size={13} />}
                    </button>
                  </div>
                </div>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-gray-400">Senha gerada:</span>
                  <div className="flex items-center gap-2 font-mono text-white">
                    <span>{resultData.created_credentials?.password || '(definida na plataforma)'}</span>
                    {resultData.created_credentials?.password && (
                      <button
                        type="button"
                        onClick={() => copyText('password', resultData.created_credentials?.password)}
                        className="p-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-indigo-300 cursor-pointer"
                      >
                        {copiedField === 'password' ? <FiCheck size={13} /> : <FiCopy size={13} />}
                      </button>
                    )}
                  </div>
                </div>
              </div>
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-5 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold rounded-xl cursor-pointer"
                >
                  Fechar
                </button>
              </div>
            </div>
          ) : (
            <form id="mcp-chat-exec-form" onSubmit={handleExecute} className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div>
                  <label className="block text-[11px] font-bold text-gray-300 mb-1">Nome do Aluno *</label>
                  <input
                    type="text"
                    value={contactName}
                    onChange={(e) => setContactName(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white outline-none"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-gray-300 mb-1">E-mail de Acesso *</label>
                  <input
                    type="email"
                    value={contactEmail}
                    onChange={(e) => setContactEmail(e.target.value)}
                    placeholder="aluno@email.com"
                    className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white outline-none"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-gray-300 mb-1">WhatsApp</label>
                  <input
                    type="text"
                    value={contactPhone}
                    onChange={(e) => setContactPhone(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-bold text-gray-300 mb-1">
                  Preset de Combo MCP
                </label>
                <select
                  aria-label="Selecionar Preset MCP"
                  value={selectedPresetId}
                  onChange={(e) => handleSelectPreset(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white outline-none"
                >
                  <option value="">Configuração Manual (sem preset)</option>
                  {presets.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>

              {!selectedPresetId && (
                <McpActionsSection
                  mapping={{ mcp_actions: manualActions }}
                  mIndex={0}
                  updateMapping={(_, __, next) => setManualActions(next)}
                />
              )}

              <div className="space-y-3 bg-white/[0.02] border border-white/10 rounded-xl p-3.5">
                <div className="text-[11px] font-bold text-gray-300 uppercase">Entrega na Conversa</div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
                  {[
                    { id: 'template', label: 'Disparar Template' },
                    { id: 'free_message', label: 'Preencher no Chat', disabled: isWindowClosed },
                    { id: 'note_only', label: 'Só Criar + Nota Privada' },
                  ].map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      disabled={opt.disabled}
                      onClick={() => setDeliveryMode(opt.id)}
                      className={`px-3 py-2 text-xs font-bold rounded-xl border transition cursor-pointer disabled:opacity-40 ${
                        deliveryMode === opt.id
                          ? 'bg-indigo-600/25 text-indigo-300 border-indigo-500/50'
                          : 'bg-[#0f172a] text-gray-400 border-white/10'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>

                {isWindowClosed && (
                  <div className="flex items-center gap-1.5 text-[11px] text-amber-300">
                    <FiAlertCircle size={13} /> Janela 24h fechada: use <b>Disparar Template</b> ou <b>Só Criar</b>.
                  </div>
                )}

                {deliveryMode === 'template' && (
                  <div className="space-y-2">
                    <select
                      aria-label="Template de entrega"
                      value={templateName}
                      onChange={(e) => setTemplateName(e.target.value)}
                      className="w-full px-3 py-2 text-xs rounded-xl bg-[#0f172a] border border-white/10 text-white outline-none"
                    >
                      <option value="">Selecione um template aprovado...</option>
                      {templates.map((t) => (
                        <option key={t.id || t.name} value={t.name}>
                          {t.name}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
              </div>

              <label className="flex items-center gap-2 text-xs text-gray-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={savePrivateNote}
                  onChange={(e) => setSavePrivateNote(e.target.checked)}
                  className="rounded border-gray-500 text-indigo-600"
                />
                Registrar Nota Privada na conversa com o e-mail e senha criados
              </label>
            </form>
          )}
        </div>

        {!showPresetManager && !resultData && (
          <div className="px-5 py-3.5 border-t border-white/10 bg-[#0b1120] flex justify-end gap-2.5">
            <button
              type="button"
              onClick={onClose}
              disabled={executing}
              className="px-4 py-2 text-xs font-semibold text-gray-300 bg-white/5 hover:bg-white/10 rounded-xl cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              form="mcp-chat-exec-form"
              disabled={executing}
              className="px-4 py-2 text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl flex items-center gap-1.5 disabled:opacity-60 cursor-pointer"
            >
              <FiSend size={13} /> {executing ? 'Criando acessos...' : 'Criar Acessos e Executar'}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
