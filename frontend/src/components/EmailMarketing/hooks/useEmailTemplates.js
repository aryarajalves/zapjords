import { useState, useEffect } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../config';

// Converte texto com marcações simples e HTML em estrutura completa de e-mail
export function formatTextToHtml(text) {
  if (!text) return '';

  // Se já for um documento HTML ou estrutura gerada pelo editor visual
  if (text.includes('<!DOCTYPE html>') || text.includes('<table role="presentation"') || text.includes('<table') || text.includes('<body')) {
    return text;
  }

  let html = text;

  // Processa listas com asterisco/bolinha (* item ou - item) se não estiverem envoltas em <ul>
  if (!html.includes('<ul') && !html.includes('<ol')) {
    html = html.replace(/(?:^(?:[\*\-]\s+.*)(?:\r?\n)?)+/gm, (match) => {
      const items = match.trim().split(/\r?\n/).map(line => {
        const cleanLine = line.replace(/^[\*\-]\s+/, '');
        return `<li style="margin-bottom: 6px;">${cleanLine}</li>`;
      }).join('');
      return `<ul style="margin: 12px 0 12px 20px; padding-left: 10px; color: inherit;">${items}</ul>`;
    });
  }

  // Substitui quebras de linha por <br /> apenas se não estiverem dentro de tags
  return html.replace(/\r?\n/g, '<br />');
}

export function useEmailTemplates({ activeClient }) {
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [limit, setLimit] = useState(6);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingTemplate, setEditingTemplate] = useState(null);

  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [templateToDelete, setTemplateToDelete] = useState(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [duplicatingId, setDuplicatingId] = useState(null);

  const [formData, setFormData] = useState({
    name: '',
    subject: '',
    body_html: '',
    auto_create_invite: true,
    bussola_auto_create_invite: true,
    invite_role: 'aluno',
    invite_duration_hours: 0,
    invite_course_access: [],
    bussola_invite_role: 'client',
    bussola_validity_type: 'never',
    bussola_custom_api_key: '',
    bussola_access_days: null,
    bussola_request_limit_mode: 'strict',
    bussola_max_total_requests: null,
    bussola_daily_request_limit: null,
    bussola_allow_multiple_profiles: false,
    bussola_max_extra_profiles: null
  });

  const getHeaders = () => {
    const token = localStorage.getItem('token');
    return {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      'X-Client-ID': activeClient?.id ? String(activeClient.id) : ''
    };
  };

  const fetchTemplates = async (targetPage = page, targetLimit = limit) => {
    if (!activeClient) return;
    try {
      setLoading(true);
      const res = await fetch(
        `${API_URL}/email/templates?page=${targetPage}&limit=${targetLimit}`,
        { headers: getHeaders() }
      );

      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          setTemplates(data);
          setTotal(data.length);
          setTotalPages(1);
        } else {
          setTemplates(data?.items || []);
          setTotal(Number(data?.total ?? 0));
          setTotalPages(Math.max(1, Number(data?.total_pages ?? 1)));
        }
      }
    } catch (err) {
      console.error("Erro ao listar templates de e-mail:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setPage(1);
    fetchTemplates(1, limit);
  }, [activeClient]);

  const handlePageChange = (newPage) => {
    const safePage = Math.max(1, Math.min(totalPages, newPage));
    setPage(safePage);
    fetchTemplates(safePage, limit);
  };

  const handleLimitChange = (newLimit) => {
    const parsed = Number(newLimit) || 6;
    setLimit(parsed);
    setPage(1);
    fetchTemplates(1, parsed);
  };

  const handleOpenModal = (tmpl = null) => {
    if (tmpl) {
      setEditingTemplate(tmpl);
      setFormData({
        name: tmpl.name,
        subject: tmpl.subject,
        body_html: tmpl.body_html || '',
        auto_create_invite: tmpl.auto_create_invite ?? true,
        bussola_auto_create_invite: tmpl.bussola_auto_create_invite ?? true,
        invite_role: tmpl.invite_role || 'aluno',
        invite_duration_hours: Number(tmpl.invite_duration_hours || 0),
        invite_course_access: Array.isArray(tmpl.invite_course_access) ? tmpl.invite_course_access : [],
        bussola_invite_role: tmpl.bussola_invite_role || 'client',
        bussola_validity_type: tmpl.bussola_validity_type || 'never',
        bussola_custom_api_key: tmpl.bussola_custom_api_key || '',
        bussola_access_days: tmpl.bussola_access_days ?? null,
        bussola_request_limit_mode: tmpl.bussola_request_limit_mode || 'strict',
        bussola_max_total_requests: tmpl.bussola_max_total_requests ?? null,
        bussola_daily_request_limit: tmpl.bussola_daily_request_limit ?? null,
        bussola_allow_multiple_profiles: Boolean(tmpl.bussola_allow_multiple_profiles),
        bussola_max_extra_profiles: tmpl.bussola_max_extra_profiles ?? null
      });
    } else {
      setEditingTemplate(null);
      setFormData({
        name: '',
        subject: '',
        body_html: '',
        auto_create_invite: true,
        bussola_auto_create_invite: true,
        invite_role: 'aluno',
        invite_duration_hours: 0,
        invite_course_access: [],
        bussola_invite_role: 'client',
        bussola_validity_type: 'never',
        bussola_custom_api_key: '',
        bussola_access_days: null,
        bussola_request_limit_mode: 'strict',
        bussola_max_total_requests: null,
        bussola_daily_request_limit: null,
        bussola_allow_multiple_profiles: false,
        bussola_max_extra_profiles: null
      });
    }
    setIsModalOpen(true);
  };

  const handleSave = async (e) => {
    if (e && e.preventDefault) e.preventDefault();
    if (!formData.name || !formData.subject || !formData.body_html) {
      toast.error("Preencha o nome, assunto e corpo do e-mail.");
      return false;
    }
    try {
      const finalBodyHtml = formatTextToHtml(formData.body_html);

      const payloadToSend = {
        ...formData,
        body_html: finalBodyHtml
      };

      let res;
      if (editingTemplate) {
        res = await fetch(`${API_URL}/email/templates/${editingTemplate.id}`, {
          method: 'PUT',
          headers: getHeaders(),
          body: JSON.stringify(payloadToSend)
        });
      } else {
        res = await fetch(`${API_URL}/email/templates`, {
          method: 'POST',
          headers: getHeaders(),
          body: JSON.stringify(payloadToSend)
        });
      }

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Erro ao salvar template de e-mail.");
      }
      toast.success(editingTemplate ? "Template de e-mail atualizado!" : "Template de e-mail criado com sucesso!");
      setIsModalOpen(false);
      fetchTemplates();
      return true;
    } catch (err) {
      toast.error(err.message || "Erro ao salvar template de e-mail.");
      return false;
    }
  };

  const openDeleteModal = (template) => {
    setTemplateToDelete(template);
    setIsDeleteModalOpen(true);
  };

  const confirmDeleteTemplate = async () => {
    if (!templateToDelete) return;
    try {
      setDeleteLoading(true);
      const res = await fetch(`${API_URL}/email/templates/${templateToDelete.id}`, {
        method: 'DELETE',
        headers: getHeaders()
      });

      if (!res.ok) throw new Error("Erro ao excluir template.");
      toast.success("Template de e-mail excluído com sucesso!");
      setIsDeleteModalOpen(false);
      setTemplateToDelete(null);
      fetchTemplates();
    } catch (err) {
      toast.error(err.message || "Erro ao excluir template.");
    } finally {
      setDeleteLoading(false);
    }
  };

  const handleDuplicateTemplate = async (template) => {
    if (!template || duplicatingId !== null) return;
    try {
      setDuplicatingId(template.id);
      const res = await fetch(`${API_URL}/email/templates/${template.id}/duplicate`, {
        method: 'POST',
        headers: getHeaders()
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || "Erro ao duplicar template de e-mail.");
      }
      toast.success(`Template duplicado: "${data.name || `${template.name} (Cópia)`}"`);
      setPage(1);
      await fetchTemplates(1, limit);
    } catch (err) {
      toast.error(err.message || "Erro ao duplicar template de e-mail.");
    } finally {
      setDuplicatingId(null);
    }
  };

  return {
    templates,
    loading,
    page,
    limit,
    total,
    totalPages,
    handlePageChange,
    handleLimitChange,
    isModalOpen,
    setIsModalOpen,
    editingTemplate,
    formData,
    setFormData,
    handleOpenModal,
    handleSave,
    isDeleteModalOpen,
    setIsDeleteModalOpen,
    templateToDelete,
    deleteLoading,
    duplicatingId,
    openDeleteModal,
    confirmDeleteTemplate,
    handleDuplicateTemplate,
    fetchTemplates
  };
}
