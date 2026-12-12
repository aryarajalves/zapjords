import { useState, useEffect, useCallback, useMemo } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../config';
import { useClient } from '../../../contexts/ClientContext';
import { compressImageForUpload } from '../utils/imageOptimizer';

export function useTaskBoard() {
  const { activeClient } = useClient();
  const [columns, setColumns] = useState([]);
  const [teamMembers, setTeamMembers] = useState([]);
  const [tools, setTools] = useState([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [filters, setFilters] = useState({ search: '', priority: '', assigneeId: '', toolId: '' });
  const [nowMs, setNowMs] = useState(() => Date.now());

  const getHeaders = useCallback(() => {
    const token = localStorage.getItem('token');
    return {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      'X-Client-ID': activeClient?.id ? String(activeClient.id) : '',
    };
  }, [activeClient]);

  const fetchBoard = useCallback(async (overrideFilters = null) => {
    if (!activeClient?.id) return;
    const f = overrideFilters || filters;
    const params = new URLSearchParams();
    if (f.search?.trim()) params.set('search', f.search.trim());
    if (f.priority) params.set('priority', f.priority);
    if (f.assigneeId) params.set('assignee_id', f.assigneeId);
    if (f.toolId) params.set('tool_id', f.toolId);

    try {
      setLoading(true);
      const qs = params.toString();
      const res = await fetch(`${API_URL}/task-board${qs ? `?${qs}` : ''}`, { headers: getHeaders() });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Erro ao carregar o Quadro de Tarefas.');
      }
      const data = await res.json();
      setColumns(data.columns || []);
      setTeamMembers(data.team_members || []);
      setTools(data.tools || []);
      setNowMs(Date.now());
    } catch (err) {
      toast.error(err.message || 'Falha ao carregar tarefas.');
    } finally {
      setLoading(false);
    }
  }, [activeClient, filters, getHeaders]);

  useEffect(() => {
    fetchBoard();
  }, [activeClient?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const hasRunningTimer = useMemo(
    () => columns.some((col) => (col.cards || []).some((card) => Boolean(card.timer_started_at))),
    [columns]
  );

  useEffect(() => {
    if (!hasRunningTimer) return undefined;
    const timer = setInterval(() => setNowMs(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [hasRunningTimer]);

  const runMutation = async (url, options, successMessage) => {
    try {
      setSaving(true);
      const res = await fetch(url, { ...options, headers: getHeaders() });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || 'Operação não concluída.');
      if (successMessage) toast.success(successMessage);
      await fetchBoard();
      return data;
    } catch (err) {
      toast.error(err.message || 'Erro ao processar operação.');
      return null;
    } finally {
      setSaving(false);
    }
  };

  const createColumn = (payload) =>
    runMutation(`${API_URL}/task-board/columns`, { method: 'POST', body: JSON.stringify(payload) }, 'Coluna criada!');

  const updateColumn = (columnId, payload) =>
    runMutation(`${API_URL}/task-board/columns/${columnId}`, { method: 'PUT', body: JSON.stringify(payload) }, 'Coluna atualizada!');

  const deleteColumn = (columnId, targetColumnId = null) => {
    const qs = targetColumnId ? `?target_column_id=${targetColumnId}` : '';
    return runMutation(`${API_URL}/task-board/columns/${columnId}${qs}`, { method: 'DELETE' }, 'Coluna excluída!');
  };

  const createTool = (payload) =>
    runMutation(`${API_URL}/task-board/tools`, { method: 'POST', body: JSON.stringify(payload) }, 'Ferramenta cadastrada!');

  const updateTool = (toolId, payload) =>
    runMutation(`${API_URL}/task-board/tools/${toolId}`, { method: 'PUT', body: JSON.stringify(payload) }, 'Ferramenta atualizada!');

  const deleteTool = (toolId) =>
    runMutation(`${API_URL}/task-board/tools/${toolId}`, { method: 'DELETE' }, 'Ferramenta excluída!');

  const createCard = (payload) =>
    runMutation(`${API_URL}/task-board/cards`, { method: 'POST', body: JSON.stringify(payload) }, 'Tarefa criada!');

  const updateCard = async (cardId, payload) => {
    const res = await runMutation(
      `${API_URL}/task-board/cards/${cardId}`,
      { method: 'PUT', body: JSON.stringify(payload) },
      null
    );
    if (res) {
      toast.success(
        res.timer_auto_paused ? 'Tarefa atualizada e cronômetro pausado!' : 'Tarefa atualizada!'
      );
    }
    return res;
  };

  const deleteCard = (cardId) =>
    runMutation(`${API_URL}/task-board/cards/${cardId}`, { method: 'DELETE' }, 'Tarefa excluída!');

  const moveCard = async (cardId, targetColumnId, targetPosition = 0, { isSameColumn = false } = {}) => {
    setColumns((prev) => {
      let movingCard = null;
      const targetColObj = prev.find((c) => c.id === targetColumnId);
      const targetIsDone = ['feito', 'feitos', 'concluido', 'concluído', 'concluidos', 'concluídos', 'finalizado', 'finalizados', 'done'].includes(
        (targetColObj?.name || '').trim().toLowerCase()
      );
      const withoutCard = prev.map((col) => {
        const found = (col.cards || []).find((c) => c.id === cardId);
        if (found) {
          movingCard = {
            ...found,
            column_id: targetColumnId,
            ...(targetIsDone ? { timer_started_at: null } : {}),
          };
        }
        return { ...col, cards: (col.cards || []).filter((c) => c.id !== cardId) };
      });
      if (!movingCard) return prev;
      return withoutCard.map((col) => {
        if (col.id !== targetColumnId) return col;
        const nextCards = [...col.cards];
        const insertAt = Math.max(0, Math.min(targetPosition, nextCards.length));
        nextCards.splice(insertAt, 0, movingCard);
        return { ...col, cards: nextCards };
      });
    });

    const res = await runMutation(
      `${API_URL}/task-board/cards/${cardId}/move`,
      { method: 'POST', body: JSON.stringify({ target_column_id: targetColumnId, target_position: targetPosition }) },
      null
    );
    if (res) {
      if (res.timer_auto_paused) {
        toast.success('Tarefa movida e cronômetro pausado!');
      } else {
        toast.success(isSameColumn ? 'Ordem da tarefa atualizada!' : 'Tarefa movida!');
      }
    } else {
      await fetchBoard();
    }
    return res;
  };

  const controlTimer = async (cardId, action) => {
    const labels = { start: 'Cronômetro iniciado!', pause: 'Cronômetro pausado!', reset: 'Cronômetro zerado!' };
    return runMutation(
      `${API_URL}/task-board/cards/${cardId}/timer`,
      { method: 'POST', body: JSON.stringify({ action }) },
      labels[action] || null
    );
  };

  const fetchComments = async (cardId, page = 1) => {
    const res = await fetch(`${API_URL}/task-board/cards/${cardId}/comments?page=${page}&limit=20`, { headers: getHeaders() });
    if (!res.ok) throw new Error('Erro ao carregar comentários.');
    return res.json();
  };

  const addComment = async (cardId, content) => {
    const res = await fetch(`${API_URL}/task-board/cards/${cardId}/comments`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ content }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Erro ao adicionar comentário.');
    toast.success('Comentário adicionado!');
    await fetchBoard();
    return data;
  };

  const deleteComment = async (cardId, commentId) => {
    const res = await fetch(`${API_URL}/task-board/cards/${cardId}/comments/${commentId}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Erro ao excluir comentário.');
    toast.success('Comentário removido!');
    await fetchBoard();
  };

  const uploadAttachmentImage = async (file) => {
    const allowed = ['image/png', 'image/jpeg', 'image/webp', 'image/gif'];
    if (!file || !allowed.includes(file.type)) {
      toast.error('Selecione uma imagem válida (PNG, JPG, WEBP ou GIF).');
      return null;
    }

    const optimizedFile = await compressImageForUpload(file);
    const previewUrl =
      typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function'
        ? URL.createObjectURL(optimizedFile)
        : null;

    const token = localStorage.getItem('token');
    const formData = new FormData();
    formData.append('file', optimizedFile);

    try {
      const res = await fetch(`${API_URL}/upload`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
          'X-Client-ID': activeClient?.id ? String(activeClient.id) : '',
        },
        body: formData,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.url) {
        throw new Error(data.detail || 'Erro ao enviar imagem.');
      }
      toast.success('Imagem anexada!');
      return {
        id: `att-${Date.now()}`,
        name: data.original_filename || file.name,
        url: data.url,
        previewUrl,
      };
    } catch (err) {
      if (previewUrl && typeof URL !== 'undefined' && typeof URL.revokeObjectURL === 'function') {
        URL.revokeObjectURL(previewUrl);
      }
      toast.error(err.message || 'Falha ao enviar imagem.');
      return null;
    }
  };

  return {
    columns,
    teamMembers,
    tools,
    loading,
    saving,
    filters,
    setFilters,
    nowMs,
    fetchBoard,
    createColumn,
    updateColumn,
    deleteColumn,
    createTool,
    updateTool,
    deleteTool,
    createCard,
    updateCard,
    deleteCard,
    moveCard,
    controlTimer,
    fetchComments,
    addComment,
    deleteComment,
    uploadAttachmentImage,
  };
}
