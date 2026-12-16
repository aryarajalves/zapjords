import React from 'react';
import { FiEdit2, FiPlay, FiPower, FiTrash2 } from 'react-icons/fi';

export default function AutoTagRuleCard({
  rule,
  applyingId,
  onApplyRetroactive,
  onToggle,
  onEdit,
  onDeleteRequest,
}) {
  return (
    <div
      data-testid={`auto-tag-rule-card-${rule.id}`}
      className={`p-3.5 rounded-xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3 transition-opacity ${
        rule.is_active
          ? 'bg-slate-800/60 border-slate-700'
          : 'bg-slate-800/30 border-slate-700/60 opacity-65'
      }`}
    >
      <div className="space-y-1.5 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <span className={`w-2 h-2 rounded-full ${rule.is_active ? 'bg-emerald-400' : 'bg-slate-500'}`} />
          <span className={`text-sm font-bold ${rule.is_active ? 'text-white' : 'line-through text-slate-400'}`}>
            {rule.name}
          </span>
          {!rule.is_active && (
            <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-slate-700/80 text-slate-300 border border-slate-600/60">
              Desativada
            </span>
          )}
          <span className="text-[10px] px-2 py-0.5 rounded bg-slate-900 text-slate-300 border border-slate-700">
            {rule.triggered_count || 0} disparo(s)
          </span>
        </div>

        <div className="flex flex-wrap gap-1">
          {(rule.keywords || []).map((kw, i) => (
            <span key={i} className="text-[11px] px-2 py-0.5 rounded-full bg-blue-500/15 text-blue-300 border border-blue-500/25">
              “{kw}”
            </span>
          ))}
        </div>

        <div className="flex flex-wrap gap-1.5 text-[11px] text-slate-300">
          {/* Cadastro único: etiquetas antigas "do contato" aparecem junto */}
          {[...(rule.conversation_labels || []), ...(rule.contact_tags || [])]
            .filter((l, i, arr) => arr.findIndex((x) => x.toLowerCase() === l.toLowerCase()) === i)
            .map((l, i) => (
              <span key={i} className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300">Etiqueta: {l}</span>
            ))}
          {rule.assign_user_name && (
            <span className="px-2 py-0.5 rounded bg-purple-500/15 text-purple-300">Atendente: {rule.assign_user_name}</span>
          )}
        </div>
      </div>

      <div className="flex items-center gap-1.5 shrink-0">
        <button
          type="button"
          disabled={applyingId === rule.id}
          onClick={() => onApplyRetroactive(rule)}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30 cursor-pointer disabled:opacity-50"
        >
          <FiPlay size={11} /> {applyingId === rule.id ? 'Aplicando...' : 'Aplicar nas abertas'}
        </button>
        <button
          type="button"
          onClick={() => onToggle(rule)}
          title={rule.is_active ? 'Pausar' : 'Ativar'}
          className={`p-2 rounded-lg bg-slate-900 hover:bg-slate-700 cursor-pointer ${rule.is_active ? 'text-emerald-400' : 'text-slate-500'}`}
        >
          <FiPower size={13} />
        </button>
        <button
          type="button"
          onClick={() => onEdit(rule)}
          title="Editar"
          className="p-2 rounded-lg bg-slate-900 hover:bg-slate-700 text-blue-400 cursor-pointer"
        >
          <FiEdit2 size={13} />
        </button>
        <button
          type="button"
          onClick={() => onDeleteRequest(rule)}
          title="Excluir"
          aria-label={`Excluir regra ${rule.name}`}
          className="p-2 rounded-lg bg-slate-900 hover:bg-slate-700 text-rose-400 cursor-pointer"
        >
          <FiTrash2 size={13} />
        </button>
      </div>
    </div>
  );
}
