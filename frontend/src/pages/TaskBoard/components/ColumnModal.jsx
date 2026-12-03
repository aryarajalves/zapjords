import React, { useState, useEffect } from 'react';
import { FiAlertTriangle, FiX } from 'react-icons/fi';
import { COLUMN_COLORS } from '../constants';

export function ColumnModal({ isOpen, column, saving, onClose, onSave }) {
  const [name, setName] = useState('');
  const [color, setColor] = useState('blue');

  useEffect(() => {
    if (isOpen) {
      setName(column?.name || '');
      setColor(column?.color || 'blue');
    }
  }, [isOpen, column]);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) return;
    await onSave({ name: name.trim(), color });
  };

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800">
          <h3 className="text-base font-bold text-white">
            {column ? 'Editar Coluna' : 'Nova Coluna'}
          </h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Cancelar"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
          >
            <FiX size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-300 mb-1.5">Nome da Coluna</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={100}
              required
              placeholder="Ex: Em Revisão, Deploy, Ideias..."
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-800 border border-slate-700 text-sm text-white focus:outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-300 mb-2">Cor de Destaque</label>
            <div className="grid grid-cols-4 gap-2">
              {Object.entries(COLUMN_COLORS).map(([key, cfg]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setColor(key)}
                  className={`flex items-center gap-2 px-2.5 py-2 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
                    color === key
                      ? 'bg-slate-800 border-blue-500 text-white'
                      : 'bg-slate-800/40 border-slate-700 text-slate-400 hover:text-white'
                  }`}
                >
                  <span className={`w-2.5 h-2.5 rounded-full ${cfg.dot}`} />
                  <span className="truncate">{cfg.label}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={saving || !name.trim()}
              className="px-4 py-2 rounded-xl text-xs font-bold bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50 cursor-pointer"
            >
              {saving ? 'Salvando...' : column ? 'Salvar Coluna' : 'Criar Coluna'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function ConfirmDeleteModal({
  isOpen,
  title,
  message,
  confirmLabel = 'Excluir',
  saving,
  otherColumns = [],
  showTargetColumnSelect = false,
  onClose,
  onConfirm,
}) {
  const [targetColumnId, setTargetColumnId] = useState('');

  useEffect(() => {
    if (isOpen && otherColumns.length > 0) {
      setTargetColumnId(String(otherColumns[0].id));
    }
  }, [isOpen, otherColumns]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[1100] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl p-5 space-y-4">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-xl bg-rose-500/15 border border-rose-500/30 flex items-center justify-center text-rose-400 shrink-0">
            <FiAlertTriangle size={20} />
          </div>
          <div>
            <h3 className="text-base font-bold text-white">{title}</h3>
            <p className="text-xs text-slate-300 mt-1">{message}</p>
          </div>
        </div>

        {showTargetColumnSelect && otherColumns.length > 0 && (
          <div>
            <label className="block text-xs font-bold text-slate-300 mb-1.5">
              Mover tarefas desta coluna para:
            </label>
            <select
              value={targetColumnId}
              onChange={(e) => setTargetColumnId(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white focus:outline-none focus:border-blue-500"
            >
              {otherColumns.map((c) => (
                <option key={c.id} value={String(c.id)}>{c.name}</option>
              ))}
            </select>
          </div>
        )}

        <div className="flex items-center justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer"
          >
            Cancelar
          </button>
          <button
            type="button"
            disabled={saving}
            onClick={() => onConfirm(targetColumnId ? Number(targetColumnId) : null)}
            className="px-4 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white disabled:opacity-50 cursor-pointer"
          >
            {saving ? 'Excluindo...' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
