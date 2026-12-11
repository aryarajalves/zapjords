import React, { useState } from 'react';
import { FiCheck, FiEdit2, FiPlus, FiTool, FiTrash2, FiX } from 'react-icons/fi';
import { COLUMN_COLORS } from '../constants';

export default function ToolsModal({
  isOpen,
  tools,
  saving,
  onClose,
  onCreateTool,
  onUpdateTool,
  onDeleteTool,
}) {
  const [name, setName] = useState('');
  const [color, setColor] = useState('indigo');
  const [editingId, setEditingId] = useState(null);
  const [editName, setEditName] = useState('');
  const [editColor, setEditColor] = useState('indigo');
  const [confirmDeleteTool, setConfirmDeleteTool] = useState(null);

  if (!isOpen) return null;

  const handleAdd = async (e) => {
    e.preventDefault();
    const clean = name.trim();
    if (!clean) return;
    const created = await onCreateTool({ name: clean, color });
    if (created) {
      setName('');
      setColor('indigo');
    }
  };

  const handleStartEdit = (tool) => {
    setEditingId(tool.id);
    setEditName(tool.name);
    setEditColor(tool.color || 'indigo');
  };

  const handleSaveEdit = async (toolId) => {
    const clean = editName.trim();
    if (!clean) return;
    const ok = await onUpdateTool(toolId, { name: clean, color: editColor });
    if (ok) {
      setEditingId(null);
    }
  };

  const handleConfirmDelete = async () => {
    if (!confirmDeleteTool) return;
    const ok = await onDeleteTool(confirmDeleteTool.id);
    if (ok) {
      setConfirmDeleteTool(null);
    }
  };

  return (
    <div className="fixed inset-0 z-[1050] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="w-full max-w-lg rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl overflow-hidden flex flex-col max-h-[85vh]">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800 shrink-0">
          <div className="flex items-center gap-2">
            <FiTool className="text-indigo-400" size={16} />
            <h3 className="text-base font-bold text-white">Gerenciar Ferramentas</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
          >
            <FiX size={18} />
          </button>
        </div>

        <div className="p-5 space-y-5 overflow-y-auto flex-1">
          <form onSubmit={handleAdd} className="space-y-3">
            <label className="block text-xs font-bold text-slate-300">
              Nova Ferramenta (ex: Planilha de Vendas, Zapier, ManyChat)
            </label>
            <div className="flex flex-col sm:flex-row gap-2">
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={80}
                placeholder="Nome da ferramenta..."
                className="flex-1 px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white focus:outline-none focus:border-indigo-500"
              />
              <select
                value={color}
                onChange={(e) => setColor(e.target.value)}
                aria-label="Cor da ferramenta"
                className="px-2.5 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white focus:outline-none focus:border-indigo-500"
              >
                {Object.entries(COLUMN_COLORS).map(([k, cfg]) => (
                  <option key={k} value={k}>{cfg.label}</option>
                ))}
              </select>
              <button
                type="submit"
                disabled={saving || !name.trim()}
                className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-50 cursor-pointer"
              >
                <FiPlus size={14} /> {saving ? 'Salvando...' : 'Adicionar'}
              </button>
            </div>
          </form>

          <div className="space-y-2">
            <p className="text-xs font-bold text-slate-400">
              Ferramentas cadastradas ({tools.length})
            </p>
            {tools.length === 0 ? (
              <div className="p-4 rounded-xl bg-slate-800/40 border border-dashed border-slate-700 text-center text-xs text-slate-400">
                Nenhuma ferramenta cadastrada ainda. Adicione acima as ferramentas que sua equipe utiliza.
              </div>
            ) : (
              <div className="space-y-2">
                {tools.map((tool) => {
                  const cfg = COLUMN_COLORS[tool.color] || COLUMN_COLORS.indigo;
                  const isEditing = editingId === tool.id;
                  return (
                    <div
                      key={tool.id}
                      className="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-slate-800/70 border border-slate-700/80"
                    >
                      {isEditing ? (
                        <div className="flex flex-1 items-center gap-2">
                          <input
                            type="text"
                            value={editName}
                            onChange={(e) => setEditName(e.target.value)}
                            maxLength={80}
                            className="flex-1 px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-600 text-xs text-white focus:outline-none focus:border-indigo-500"
                          />
                          <select
                            value={editColor}
                            onChange={(e) => setEditColor(e.target.value)}
                            className="px-2 py-1.5 rounded-lg bg-slate-900 border border-slate-600 text-xs text-white"
                          >
                            {Object.entries(COLUMN_COLORS).map(([k, c]) => (
                              <option key={k} value={k}>{c.label}</option>
                            ))}
                          </select>
                          <button
                            type="button"
                            onClick={() => handleSaveEdit(tool.id)}
                            disabled={saving || !editName.trim()}
                            title="Salvar"
                            className="p-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white cursor-pointer disabled:opacity-50"
                          >
                            <FiCheck size={13} />
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingId(null)}
                            title="Cancelar edição"
                            className="p-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 text-slate-300 cursor-pointer"
                          >
                            <FiX size={13} />
                          </button>
                        </div>
                      ) : (
                        <>
                          <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-bold border ${cfg.badge}`}>
                            <FiTool size={11} /> {tool.name}
                          </span>
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => handleStartEdit(tool)}
                              title="Editar ferramenta"
                              className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-700 cursor-pointer"
                            >
                              <FiEdit2 size={13} />
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmDeleteTool(tool)}
                              title="Excluir ferramenta"
                              className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-700 cursor-pointer"
                            >
                              <FiTrash2 size={13} />
                            </button>
                          </div>
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        <div className="px-5 py-3.5 border-t border-slate-800 flex justify-end shrink-0">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-slate-200 cursor-pointer"
          >
            Fechar
          </button>
        </div>
      </div>

      {confirmDeleteTool && (
        <div className="fixed inset-0 z-[1100] flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-sm rounded-2xl bg-slate-900 border border-slate-700 p-5 space-y-4 shadow-2xl">
            <h4 className="text-sm font-bold text-white">Excluir Ferramenta</h4>
            <p className="text-xs text-slate-300">
              Tem certeza que deseja excluir a ferramenta <strong>{confirmDeleteTool.name}</strong>? As tarefas vinculadas ficarão sem ferramenta definida.
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmDeleteTool(null)}
                disabled={saving}
                className="px-3.5 py-2 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={saving}
                className="px-3.5 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white disabled:opacity-50 cursor-pointer"
              >
                {saving ? 'Excluindo...' : 'Excluir'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
