import React from 'react';
import { FiPlus } from 'react-icons/fi';

export default function McpServerForm({
  editingId,
  form,
  setForm,
  saving,
  onSubmit,
  onCancelEdit,
}) {
  return (
    <div className="bg-gray-50 dark:bg-[#0f172a]/70 border border-gray-200 dark:border-white/10 rounded-2xl p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h4 className="text-xs font-bold uppercase tracking-wider text-gray-700 dark:text-gray-200">
          {editingId ? 'Editar Servidor MCP' : 'Novo Servidor MCP'}
        </h4>
        {editingId && (
          <button
            type="button"
            onClick={onCancelEdit}
            className="text-xs font-semibold text-gray-500 hover:text-gray-700 dark:hover:text-white cursor-pointer"
          >
            Cancelar edição
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <label className="block text-[11px] font-bold text-gray-500 dark:text-gray-400 mb-1">
            Nome do Projeto
          </label>
          <input
            type="text"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            placeholder="Ex: Área de Membros"
            className="w-full px-3 py-2 text-xs rounded-xl bg-white dark:bg-[#1e293b] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none focus:ring-2 focus:ring-blue-500/30"
          />
        </div>
        <div>
          <label className="block text-[11px] font-bold text-gray-500 dark:text-gray-400 mb-1">
            URL Streamable HTTP (/mcp)
          </label>
          <input
            type="url"
            value={form.url}
            onChange={(e) => setForm({ ...form, url: e.target.value })}
            placeholder="https://seu-projeto.com/mcp"
            className="w-full px-3 py-2 text-xs rounded-xl bg-white dark:bg-[#1e293b] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none focus:ring-2 focus:ring-blue-500/30"
          />
        </div>
        <div>
          <label className="block text-[11px] font-bold text-gray-500 dark:text-gray-400 mb-1">
            Autenticação
          </label>
          <select
            value={form.auth_type}
            onChange={(e) => setForm({ ...form, auth_type: e.target.value })}
            className="w-full px-3 py-2 text-xs rounded-xl bg-white dark:bg-[#1e293b] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none"
          >
            <option value="api_key">API Key (Header customizado)</option>
            <option value="bearer">Bearer Token</option>
            <option value="none">Sem autenticação</option>
          </select>
        </div>
        {form.auth_type === 'api_key' && (
          <div>
            <label className="block text-[11px] font-bold text-gray-500 dark:text-gray-400 mb-1">
              Nome do Header
            </label>
            <input
              type="text"
              value={form.auth_header}
              onChange={(e) => setForm({ ...form, auth_header: e.target.value })}
              placeholder="X-API-Key"
              className="w-full px-3 py-2 text-xs rounded-xl bg-white dark:bg-[#1e293b] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none"
            />
          </div>
        )}
        {form.auth_type !== 'none' && (
          <div>
            <label className="block text-[11px] font-bold text-gray-500 dark:text-gray-400 mb-1">
              {editingId ? 'Novo Token / Chave (opcional)' : 'Token / Chave de API'}
            </label>
            <input
              type="password"
              value={form.auth_token}
              onChange={(e) => setForm({ ...form, auth_token: e.target.value })}
              placeholder={editingId ? 'Deixe em branco para manter o atual' : 'Cole sua chave aqui...'}
              className="w-full px-3 py-2 text-xs rounded-xl bg-white dark:bg-[#1e293b] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none"
            />
          </div>
        )}
        <div>
          <label className="block text-[11px] font-bold text-gray-500 dark:text-gray-400 mb-1">
            Timeout (segundos)
          </label>
          <input
            type="number"
            min={3}
            max={60}
            value={form.timeout_seconds}
            onChange={(e) => setForm({ ...form, timeout_seconds: e.target.value })}
            className="w-full px-3 py-2 text-xs rounded-xl bg-white dark:bg-[#1e293b] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none"
          />
        </div>
      </div>

      <div className="flex items-center justify-between pt-2">
        <label className="flex items-center gap-2 text-xs font-semibold text-gray-700 dark:text-gray-300 cursor-pointer">
          <input
            type="checkbox"
            checked={form.is_active}
            onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
            className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
          />
          Servidor ativo para execuções
        </label>
        <button
          type="button"
          onClick={onSubmit}
          disabled={saving}
          className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-xl flex items-center gap-1.5 disabled:opacity-60 cursor-pointer"
        >
          <FiPlus size={14} />
          {saving ? 'Salvando...' : editingId ? 'Atualizar Servidor' : 'Adicionar Servidor'}
        </button>
      </div>
    </div>
  );
}
