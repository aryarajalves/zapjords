import React, { useState, useEffect, useCallback } from 'react';
import { FiAlertTriangle, FiChevronLeft, FiChevronRight, FiPlus, FiSearch, FiTag, FiX } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../../config';
import AutoTagRuleForm from './AutoTagRuleForm';
import AutoTagRuleCard from './AutoTagRuleCard';

export default function AutoTagRulesModal({
  isOpen,
  onClose,
  activeClient,
  availableAgents = [],
  availableLabels = [],
  onApplied,
}) {
  const [rules, setRules] = useState([]);
  const [page, setPage] = useState(1);
  const [limit, setLimit] = useState(10);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [applyingId, setApplyingId] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [editingRule, setEditingRule] = useState(null);
  const [ruleToDelete, setRuleToDelete] = useState(null);

  const getHeaders = useCallback(() => ({
    'Content-Type': 'application/json',
    Authorization: `Bearer ${localStorage.getItem('token')}`,
    'X-Client-ID': activeClient?.id ? String(activeClient.id) : '',
  }), [activeClient]);

  const fetchRules = useCallback(async (targetPage = 1, targetLimit = limit, targetSearch = search) => {
    if (!activeClient?.id) return;
    try {
      setLoading(true);
      const params = new URLSearchParams({
        page: String(targetPage),
        limit: String(targetLimit),
      });
      if (targetSearch && targetSearch.trim()) {
        params.set('search', targetSearch.trim());
      }
      const res = await fetch(`${API_URL}/chat/auto-tag-rules?${params.toString()}`, { headers: getHeaders() });
      if (!res.ok) throw new Error('Erro ao carregar regras.');
      const data = await res.json();
      setRules(data.items || []);
      setTotal(Number(data.total || 0));
      setTotalPages(Math.max(1, Number(data.total_pages || 1)));
      setPage(Number(data.page || targetPage));
    } catch (err) {
      toast.error(err.message || 'Falha ao carregar regras.');
    } finally {
      setLoading(false);
    }
  }, [activeClient, getHeaders, limit, search]);

  useEffect(() => {
    if (isOpen) {
      setShowForm(false);
      setEditingRule(null);
      setRuleToDelete(null);
      setPage(1);
      setSearch('');
      fetchRules(1, limit, '');
    }
  }, [isOpen]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!isOpen) return null;

  const handleSaveRule = async (payload) => {
    try {
      setSaving(true);
      const url = editingRule
        ? `${API_URL}/chat/auto-tag-rules/${editingRule.id}`
        : `${API_URL}/chat/auto-tag-rules`;
      const method = editingRule ? 'PUT' : 'POST';
      const res = await fetch(url, { method, headers: getHeaders(), body: JSON.stringify(payload) });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || 'Erro ao salvar regra.');
      toast.success(editingRule ? 'Regra atualizada!' : 'Regra criada!');
      setShowForm(false);
      setEditingRule(null);
      await fetchRules(page, limit, search);
    } catch (err) {
      toast.error(err.message || 'Erro ao salvar regra.');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleRule = async (rule) => {
    try {
      const res = await fetch(`${API_URL}/chat/auto-tag-rules/${rule.id}/toggle`, {
        method: 'PATCH',
        headers: getHeaders(),
      });
      if (!res.ok) throw new Error('Erro ao alterar status.');
      toast.success(rule.is_active ? 'Regra pausada.' : 'Regra ativada!');
      await fetchRules(page, limit, search);
    } catch (err) {
      toast.error(err.message);
    }
  };

  const handleApplyRetroactive = async (rule) => {
    try {
      setApplyingId(rule.id);
      const res = await fetch(`${API_URL}/chat/auto-tag-rules/${rule.id}/apply-retroactive`, {
        method: 'POST',
        headers: getHeaders(),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || 'Erro ao aplicar regra.');
      toast.success(
        `Aplicado! ${data.updated_conversations || 0} conversa(s) atualizada(s) de ${data.scanned_conversations || 0} analisadas.`
      );
      await fetchRules(page, limit, search);
      onApplied?.();
    } catch (err) {
      toast.error(err.message || 'Erro ao aplicar retroativamente.');
    } finally {
      setApplyingId(null);
    }
  };

  const handleConfirmDelete = async () => {
    if (!ruleToDelete) return;
    try {
      setSaving(true);
      const res = await fetch(`${API_URL}/chat/auto-tag-rules/${ruleToDelete.id}`, {
        method: 'DELETE',
        headers: getHeaders(),
      });
      if (!res.ok) throw new Error('Erro ao excluir regra.');
      toast.success('Regra excluída!');
      setRuleToDelete(null);
      await fetchRules(page, limit, search);
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="w-full max-w-3xl max-h-[88vh] flex flex-col rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800 shrink-0">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-blue-600/15 border border-blue-500/30 flex items-center justify-center text-blue-400">
              <FiTag size={17} />
            </div>
            <div>
              <h3 className="text-base font-bold text-white">Regras Automáticas de Etiquetagem</h3>
              <p className="text-xs text-slate-400">
                Etiquete conversas, contatos e atribua atendentes automaticamente conforme a mensagem recebida.
              </p>
            </div>
          </div>
          <button type="button" onClick={onClose} aria-label="Fechar" className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer">
            <FiX size={18} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {showForm ? (
            <AutoTagRuleForm
              editingRule={editingRule}
              availableAgents={availableAgents}
              availableLabels={availableLabels}
              saving={saving}
              onCancel={() => {
                setShowForm(false);
                setEditingRule(null);
              }}
              onSave={handleSaveRule}
            />
          ) : (
            <>
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
                <div className="relative flex-1 sm:max-w-xs">
                  <FiSearch size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => {
                      const val = e.target.value;
                      setSearch(val);
                      fetchRules(1, limit, val);
                    }}
                    placeholder="Buscar regra..."
                    className="w-full pl-8 pr-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white placeholder-slate-400 focus:outline-none focus:border-blue-500"
                  />
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setEditingRule(null);
                    setShowForm(true);
                  }}
                  className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-blue-600 hover:bg-blue-500 text-white cursor-pointer shrink-0"
                >
                  <FiPlus size={14} /> Nova Regra
                </button>
              </div>

              {loading ? (
                <div className="py-10 text-center text-xs text-slate-400">Carregando regras...</div>
              ) : rules.length === 0 ? (
                <div className="py-10 text-center text-xs text-slate-400 border border-dashed border-slate-700 rounded-xl">
                  Nenhuma regra cadastrada ainda. Clique em <strong>Nova Regra</strong> para começar.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {rules.map((rule) => (
                    <AutoTagRuleCard
                      key={rule.id}
                      rule={rule}
                      applyingId={applyingId}
                      onApplyRetroactive={handleApplyRetroactive}
                      onToggle={handleToggleRule}
                      onEdit={(r) => {
                        setEditingRule(r);
                        setShowForm(true);
                      }}
                      onDeleteRequest={setRuleToDelete}
                    />
                  ))}
                </div>
              )}
            </>
          )}
        </div>

        {!showForm && (
          <div className="px-5 py-3 border-t border-slate-800 bg-slate-900/90 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400 shrink-0">
            <div className="flex items-center gap-2">
              <span>Total: <strong className="text-slate-200">{total}</strong> regra(s)</span>
              <select
                aria-label="Itens por página"
                value={limit}
                onChange={(e) => {
                  const nextLimit = Number(e.target.value);
                  setLimit(nextLimit);
                  fetchRules(1, nextLimit, search);
                }}
                className="px-2 py-1 rounded-lg bg-slate-800 border border-slate-700 text-xs text-slate-200"
              >
                <option value={5}>5 / pág</option>
                <option value={10}>10 / pág</option>
                <option value={20}>20 / pág</option>
              </select>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => fetchRules(page - 1, limit, search)}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
              >
                <FiChevronLeft size={13} /> Anterior
              </button>
              <span className="text-slate-300 font-semibold">
                Página {page} de {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages || loading}
                onClick={() => fetchRules(page + 1, limit, search)}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
              >
                Próxima <FiChevronRight size={13} />
              </button>
            </div>
          </div>
        )}
      </div>

      {ruleToDelete && (
        <div className="fixed inset-0 z-[1100] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl bg-slate-900 border border-slate-700 p-5 space-y-4 shadow-2xl">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-rose-500/15 border border-rose-500/30 flex items-center justify-center text-rose-400 shrink-0">
                <FiAlertTriangle size={18} />
              </div>
              <div>
                <h4 className="text-sm font-bold text-white">Excluir Regra Automática</h4>
                <p className="text-xs text-slate-300 mt-1">
                  Tem certeza que deseja excluir a regra "{ruleToDelete.name}"?
                </p>
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setRuleToDelete(null)} className="px-4 py-2 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer">
                Cancelar
              </button>
              <button type="button" disabled={saving} onClick={handleConfirmDelete} className="px-4 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white cursor-pointer">
                {saving ? 'Excluindo...' : 'Excluir'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
