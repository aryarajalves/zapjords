import { useState, useEffect, useCallback } from 'react';
import { API_URL, WS_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';
import { toast } from 'react-hot-toast';
import { normalizeChatwootLabel } from '../constants';
import { findUnmappedAbVariants } from '../components/MappingsConfig/abVariablesUtils';

export function useIntegrations(activeClient) {
  const [integrations, setIntegrations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [templates, setTemplates] = useState([]);
  const [chatwootLabels, setChatwootLabels] = useState([]);
  const [funnels, setFunnels] = useState([]);
  const [emailTemplates, setEmailTemplates] = useState([]);
  const [emailFunnels, setEmailFunnels] = useState([]);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [editingIntegration, setEditingIntegration] = useState(null);
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [integrationToDelete, setIntegrationToDelete] = useState(null);
  const [bulkResendProgress, setBulkResendProgress] = useState(null);
  const [pinningId, setPinningId] = useState(null);

  const [leadTags, setLeadTags] = useState([]);
  const [formData, setFormData] = useState({
    name: '',
    platform: 'hotmart',
    mappings: [],
    product_filtering: false,
    product_whitelist: [],
    discovered_products: [],
    upsell_products: [],
    custom_slug: ''
  });


  const fetchIntegrations = useCallback(async (isSilent = false) => {
    if (!activeClient) return;
    if (!isSilent) setLoading(true);
    try {
      const res = await fetchWithAuth(`${API_URL}/webhook-integrations?t=${Date.now()}`, {}, activeClient.id);
      if (res.ok) {
        setIntegrations(await res.json());
      } else if (!isSilent) {
        toast.error('Erro ao carregar integrações');
      }
    } catch (err) {
      console.error(err);
      if (!isSilent) toast.error('Erro ao carregar integrações');
    } finally {
      if (!isSilent) setLoading(false);
    }
  }, [activeClient]);

  const fetchTemplates = useCallback(async () => {
    if (!activeClient) return;
    try {
      const res = await fetchWithAuth(`${API_URL}/whatsapp/templates?include_paused=false`, {}, activeClient.id);
      if (res.ok) {
        const data = await res.json();
        const approvedOnly = (Array.isArray(data) ? data : []).filter(
          (t) => !t.status || String(t.status).toUpperCase() === 'APPROVED'
        );
        setTemplates(approvedOnly);
      }
    } catch (err) {
      console.error(err);
    }
  }, [activeClient]);

  const fetchChatwootLabels = useCallback(async () => {
    if (!activeClient) return;
    try {
      const res = await fetchWithAuth(`${API_URL}/chat/labels`, {}, activeClient.id);
      if (res.ok) {
        const labels = await res.json();
        setChatwootLabels(labels || []);
      }
    } catch (err) {
      console.error("Erro ao buscar etiquetas da conversa:", err);
    }
  }, [activeClient]);

  const fetchFunnels = useCallback(async () => {
    if (!activeClient) return;
    try {
      const res = await fetchWithAuth(`${API_URL}/funnels`, {}, activeClient.id);
      if (res.ok) {
        setFunnels(await res.json());
      }
    } catch (err) {
      console.error("Erro ao buscar funis:", err);
    }
  }, [activeClient]);

  const fetchEmailTemplates = useCallback(async () => {
    if (!activeClient) return;
    try {
      const res = await fetchWithAuth(`${API_URL}/email/templates`, {}, activeClient.id);
      if (res.ok) {
        setEmailTemplates(await res.json());
      }
    } catch (err) {
      console.error('Erro ao buscar templates de email:', err);
    }
  }, [activeClient]);

  const fetchEmailFunnels = useCallback(async () => {
    if (!activeClient) return;
    try {
      const res = await fetchWithAuth(`${API_URL}/email/funnels`, {}, activeClient.id);
      if (res.ok) {
        setEmailFunnels(await res.json());
      }
    } catch (err) {
      console.error('Erro ao buscar funis de email:', err);
    }
  }, [activeClient]);

  const fetchLeadTags = useCallback(async () => {
    if (!activeClient) return;
    try {
      const res = await fetchWithAuth(`${API_URL}/leads/filters`, {}, activeClient.id);
      if (res.ok) {
        const data = await res.json();
        setLeadTags(data.tags || []);
      }
    } catch (err) {
      console.error("Erro ao buscar tags de leads:", err);
    }
  }, [activeClient]);

  useEffect(() => {
    if (activeClient) {
      fetchIntegrations();
      fetchTemplates();
      fetchChatwootLabels();
      fetchFunnels();
      fetchLeadTags();
      fetchEmailTemplates();
      fetchEmailFunnels();
    }
  }, [activeClient, fetchIntegrations, fetchTemplates, fetchChatwootLabels, fetchFunnels, fetchLeadTags, fetchEmailTemplates, fetchEmailFunnels]);


  const handleSaveIntegration = async () => {
    if (!formData.name.trim()) return toast.error('Nome é obrigatório');

    // Validar se follow-up está ativo mas o tempo de espera é menor que 1 ou nulo/NaN
    const hasInvalidFollowup = (formData.mappings || []).some(mapping => {
      const active = mapping.followup_active === true || 
                     String(mapping.followup_active).toLowerCase() === 'true' ||
                     mapping.followup_active === 1 || 
                     String(mapping.followup_active) === '1';
      if (!active) return false;
      const val = Number(mapping.followup_delay_value);
      return isNaN(val) || val < 1;
    });
    if (hasInvalidFollowup) {
      return toast.error('O tempo de espera do Follow-up deve ser no mínimo 1.');
    }

    // Validar se follow-up está ativo mas o template não foi selecionado
    const hasMissingFollowupTemplate = (formData.mappings || []).some(mapping => {
      const active = mapping.followup_active === true || 
                     String(mapping.followup_active).toLowerCase() === 'true' ||
                     mapping.followup_active === 1 || 
                     String(mapping.followup_active) === '1';
      if (!active) return false;
      return !mapping.followup_template_name || !mapping.followup_template_name.trim();
    });
    if (hasMissingFollowupTemplate) {
      return toast.error('Você deve selecionar um Template para o Follow-up.');
    }

    // Teste A/B: avisa (sem bloquear) se alguma variante ficou com variável sem mapear
    const unmappedAb = (formData.mappings || []).flatMap((mapping, idx) =>
      findUnmappedAbVariants(mapping, templates).map((u) => `Gatilho #${idx + 1} · Var. ${u.key} (${u.missing})`)
    );
    if (unmappedAb.length > 0) {
      toast(
        `Teste A/B com variáveis sem mapear: ${unmappedAb.join(', ')}. Elas serão enviadas como "-". Confira na aba Variáveis.`,
        { icon: '⚠️', duration: 8000 }
      );
    }

    setIsSaving(true);

    const savePromise = new Promise(async (resolve, reject) => {
      try {
        const url = editingIntegration 
          ? `${API_URL}/webhook-integrations/${editingIntegration.id}` 
          : `${API_URL}/webhook-integrations`;
        const method = editingIntegration ? 'PUT' : 'POST';

        const res = await fetchWithAuth(url, {
          method,
          body: JSON.stringify(formData)
        }, activeClient.id);

        if (res.ok) {
          setIsModalOpen(false);
          fetchIntegrations();
          resolve(editingIntegration ? 'Integração atualizada!' : 'Integração criada!');
        } else {
          const err = await res.json().catch(() => ({}));
          let errMsg = 'Erro ao salvar';
          if (err.detail) {
            if (Array.isArray(err.detail)) {
              errMsg = err.detail.map(d => `${d.loc ? d.loc.join('.') : 'campo'}: ${d.msg}`).join(', ');
            } else if (typeof err.detail === 'object') {
              errMsg = JSON.stringify(err.detail);
            } else {
              errMsg = err.detail;
            }
          }
          reject(errMsg);
        }
      } catch (err) {
        console.error(err);
        reject('Erro de conexão');
      } finally {
        setIsSaving(false);
      }
    });

    toast.promise(savePromise, {
      loading: 'Salvando alterações...',
      success: (msg) => msg,
      error: (err) => err,
    }, {
      style: {
        minWidth: '250px',
      },
      success: {
        duration: 4000,
        icon: '✅',
      },
      error: {
        duration: 4000,
        icon: '❌',
      }
    });
  };

  const handleDeleteIntegration = async () => {
    if (!integrationToDelete) return;
    try {
      const res = await fetchWithAuth(`${API_URL}/webhook-integrations/${integrationToDelete.id}`, {
        method: 'DELETE'
      }, activeClient.id);
      if (res.ok) {
        toast.success('Integração removida');
        setIsDeleteModalOpen(false);
        fetchIntegrations();
      }
    } catch (err) {
      console.error(err);
      toast.error('Erro ao remover');
    }
  };

  const handleTogglePin = async (integration) => {
    if (!integration || !activeClient) return;
    const isCurrentlyPinned = Boolean(integration.is_pinned);
    const pinnedCount = (integrations || []).filter(i => i.is_pinned).length;
    if (!isCurrentlyPinned && pinnedCount >= 5) {
      toast.error('Você já atingiu o limite de 5 integrações fixadas no topo.');
      return;
    }

    setPinningId(integration.id);
    try {
      const res = await fetchWithAuth(
        `${API_URL}/webhook-integrations/${integration.id}/pin`,
        { method: 'PATCH' },
        activeClient.id
      );
      if (res.ok) {
        const updated = await res.json();
        toast.success(updated.is_pinned ? 'Integração fixada no topo!' : 'Integração desafixada do topo.');
        await fetchIntegrations(true);
      } else {
        const data = await res.json().catch(() => ({}));
        toast.error(data.detail || 'Erro ao alterar fixação da integração.');
      }
    } catch (err) {
      console.error(err);
      toast.error('Erro de conexão ao fixar integração.');
    } finally {
      setPinningId(null);
    }
  };

  const openNewModal = () => {
    setEditingIntegration(null);
    setFormData({
      name: '',
      platform: 'hotmart',
      mappings: [],
      product_filtering: false,
      product_whitelist: [],
      discovered_products: [],
      custom_slug: ''
    });

    setIsModalOpen(true);
  };

  const openEditModal = (integration) => {
    setEditingIntegration(integration);
    setFormData({
      id: integration.id,
      name: integration.name,
      platform: integration.platform,
      mappings: (integration.mappings || []).map(m => ({
        ...m,
        id: m.id || Date.now() + Math.random(),
        chatwoot_label: normalizeChatwootLabel(m.chatwoot_label || m.chatwoot_labels),
        variables_mapping: Array.isArray(m.variables_mapping) ? m.variables_mapping : [],
        followup_variables_mapping: Array.isArray(m.followup_variables_mapping) ? m.followup_variables_mapping : [],
        email_active: Boolean(m.email_active),
        email_template_id: m.email_template_id || null,
        email_funnel_id: m.email_funnel_id || null,
        email_subject: m.email_subject || '',
        mcp_fallback_email_template_id: m.mcp_fallback_email_template_id || null,
        mcp_fallback_email_subject: m.mcp_fallback_email_subject || '',
        lucroads_active: Boolean(m.lucroads_active),
        private_note: "true",
        publish_external_event: true,
        auto_create_invite: Boolean(m.auto_create_invite),
        invite_role: m.invite_role || 'aluno',
        invite_duration_hours: m.invite_duration_hours ?? 0,
        invite_course_access: Array.isArray(m.invite_course_access) ? m.invite_course_access : []
      })),
      product_filtering: integration.product_filtering || false,
      product_whitelist: integration.product_whitelist || [],
      discovered_products: integration.discovered_products || [],
      upsell_products: integration.upsell_products || [],
      custom_slug: integration.custom_slug || ''
    });

    setIsModalOpen(true);
  };

  return {
    integrations,
    setIntegrations,
    loading,
    templates,
    chatwootLabels,
    funnels,
    isModalOpen,
    setIsModalOpen,
    isSaving,
    editingIntegration,
    formData,
    setFormData,
    isDeleteModalOpen,
    setIsDeleteModalOpen,
    integrationToDelete,
    setIntegrationToDelete,
    bulkResendProgress,
    setBulkResendProgress,
    fetchIntegrations,
    handleSaveIntegration,
    handleDeleteIntegration,
    handleTogglePin,
    pinningId,
    openNewModal,
    openEditModal,
    leadTags,
    emailTemplates,
    emailFunnels
  };
}
