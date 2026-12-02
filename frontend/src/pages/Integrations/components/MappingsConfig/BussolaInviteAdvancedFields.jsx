import React from 'react';
import { FiCpu, FiUsers } from 'react-icons/fi';

function parseOptionalPositiveInt(rawValue) {
  if (rawValue === '' || rawValue === null || rawValue === undefined) {
    return null;
  }
  const parsed = parseInt(rawValue, 10);
  return Number.isNaN(parsed) || parsed < 1 ? null : parsed;
}

export default function BussolaInviteAdvancedFields({ mapping, mIndex, updateMapping, compact = false }) {
  const allowMultipleProfiles = Boolean(mapping.bussola_allow_multiple_profiles);
  const maxExtraProfiles = mapping.bussola_max_extra_profiles ?? '';
  const limitMode = mapping.bussola_request_limit_mode === 'quota_then_daily' ? 'quota_then_daily' : 'strict';
  const accessDays = mapping.bussola_access_days ?? '';
  const maxTotalRequests = mapping.bussola_max_total_requests ?? '';
  const dailyRequestLimit = mapping.bussola_daily_request_limit ?? '';

  return (
    <div className="space-y-4 pt-3 border-t border-amber-500/10">
      {/* Bloco 1 — Múltiplas Pessoas (Perfis Extras) */}
      <div className="p-3.5 rounded-xl bg-white/60 dark:bg-[#0b1120]/70 border border-gray-100 dark:border-white/5 space-y-3">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-7 h-7 rounded-lg bg-amber-500/10 text-amber-500 flex items-center justify-center shrink-0">
              <FiUsers size={14} />
            </div>
            <div className="min-w-0">
              <p className="text-[11px] font-bold text-gray-800 dark:text-gray-100">
                Permitir cadastrar múltiplas pessoas
              </p>
              <p className="text-[9px] text-gray-500 dark:text-gray-400">
                Libera o aluno a cadastrar perfis extras na conta do App Bússola.
              </p>
            </div>
          </div>
          <label className="relative inline-flex items-center cursor-pointer shrink-0">
            <input
              type="checkbox"
              aria-label="Permitir cadastrar múltiplas pessoas"
              className="sr-only peer"
              checked={allowMultipleProfiles}
              onChange={(e) => updateMapping(mIndex, 'bussola_allow_multiple_profiles', e.target.checked)}
            />
            <div className="w-9 h-5 bg-gray-200 peer-focus:outline-none rounded-full peer dark:bg-slate-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all dark:border-slate-600 peer-checked:bg-amber-500"></div>
          </label>
        </div>

        {allowMultipleProfiles && (
          <div className="space-y-1.5 pt-2 border-t border-gray-100 dark:border-white/5 animate-in fade-in duration-200">
            <label
              htmlFor={`bussola-max-extra-profiles-${mIndex}`}
              className="text-[9px] font-black text-gray-400 uppercase tracking-widest px-1 block"
            >
              Máximo de perfis extras
            </label>
            <input
              id={`bussola-max-extra-profiles-${mIndex}`}
              type="number"
              min={1}
              value={maxExtraProfiles}
              placeholder="Ilimitado (deixe vazio)"
              onChange={(e) =>
                updateMapping(mIndex, 'bussola_max_extra_profiles', parseOptionalPositiveInt(e.target.value))
              }
              className="w-full bg-white dark:bg-[#0b1120] border border-gray-100 dark:border-white/10 rounded-xl px-3 py-2 text-[11px] font-bold text-gray-700 dark:text-gray-200 outline-none focus:ring-1 focus:ring-amber-500/30 shadow-inner"
            />
            <p className="text-[8px] text-gray-400 px-1">
              Deixe em branco para permitir perfis extras ilimitados.
            </p>
          </div>
        )}
      </div>

      {/* Bloco 2 — Limites de Uso da IA & Prazo de Acesso */}
      <div className="p-3.5 rounded-xl bg-white/60 dark:bg-[#0b1120]/70 border border-gray-100 dark:border-white/5 space-y-3">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-amber-500/10 text-amber-500 flex items-center justify-center shrink-0">
            <FiCpu size={14} />
          </div>
          <div>
            <p className="text-[11px] font-bold text-gray-800 dark:text-gray-100">
              Limites de Uso da IA & Prazo de Acesso
            </p>
            <p className="text-[9px] text-gray-500 dark:text-gray-400">
              Defina o tempo de acesso à IA, franquia de Leituras do Dia e limite diário.
            </p>
          </div>
        </div>

        {/* Modo de Limite da IA */}
        <div className="space-y-1.5">
          <label className="text-[9px] font-black text-gray-400 uppercase tracking-widest px-1 block">
            Modo de Limite da IA
          </label>
          <div className="flex flex-wrap gap-1.5 p-1 bg-white dark:bg-[#0b1120] border border-gray-100 dark:border-white/5 rounded-xl">
            <button
              type="button"
              onClick={() => updateMapping(mIndex, 'bussola_request_limit_mode', 'strict')}
              className={`flex-1 min-w-[140px] py-1.5 px-2.5 rounded-lg text-[11px] leading-tight font-bold transition-all text-center cursor-pointer ${
                limitMode === 'strict'
                  ? 'bg-amber-500 text-white shadow-sm'
                  : 'text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'
              }`}
            >
              Bloqueio Rígido (strict)
            </button>
            <button
              type="button"
              onClick={() => updateMapping(mIndex, 'bussola_request_limit_mode', 'quota_then_daily')}
              className={`flex-1 min-w-[160px] py-1.5 px-2.5 rounded-lg text-[11px] leading-tight font-bold transition-all text-center cursor-pointer ${
                limitMode === 'quota_then_daily'
                  ? 'bg-amber-500 text-white shadow-sm'
                  : 'text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'
              }`}
            >
              Franquia + Diário (quota_then_daily)
            </button>
          </div>
          <p className="text-[8px] text-gray-400 px-1">
            {limitMode === 'quota_then_daily'
              ? 'Libera uso livre até atingir a franquia inicial e depois aplica o limite diário.'
              : 'Bloqueia novas leituras com IA ao atingir o limite máximo total configurado.'}
          </p>
        </div>

        {/* Campos numéricos: Dias de Acesso, Limite Total / Franquia e Limite Diário */}
        <div className={`grid grid-cols-1 ${compact ? '' : 'md:grid-cols-3'} gap-3`}>
          <div className="space-y-1.5">
            <label
              htmlFor={`bussola-access-days-${mIndex}`}
              className="text-[9px] font-black text-gray-400 uppercase tracking-widest px-1 block"
            >
              Dias de Acesso à IA
            </label>
            <input
              id={`bussola-access-days-${mIndex}`}
              type="number"
              min={1}
              value={accessDays}
              placeholder="Vitalício (vazio)"
              onChange={(e) =>
                updateMapping(mIndex, 'bussola_access_days', parseOptionalPositiveInt(e.target.value))
              }
              className="w-full bg-white dark:bg-[#0b1120] border border-gray-100 dark:border-white/10 rounded-xl px-3 py-2 text-[11px] font-bold text-gray-700 dark:text-gray-200 outline-none focus:ring-1 focus:ring-amber-500/30 shadow-inner"
            />
            <p className="text-[8px] text-gray-400 px-1">
              Após o cadastro (vazio = vitalício).
            </p>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor={`bussola-max-total-requests-${mIndex}`}
              className="text-[9px] font-black text-gray-400 uppercase tracking-widest px-1 block"
            >
              {limitMode === 'quota_then_daily' ? 'Franquia Inicial Livre (IA)' : 'Limite Máximo Total (IA)'}
            </label>
            <input
              id={`bussola-max-total-requests-${mIndex}`}
              type="number"
              min={1}
              value={maxTotalRequests}
              placeholder="Ilimitado (vazio)"
              onChange={(e) =>
                updateMapping(mIndex, 'bussola_max_total_requests', parseOptionalPositiveInt(e.target.value))
              }
              className="w-full bg-white dark:bg-[#0b1120] border border-gray-100 dark:border-white/10 rounded-xl px-3 py-2 text-[11px] font-bold text-gray-700 dark:text-gray-200 outline-none focus:ring-1 focus:ring-amber-500/30 shadow-inner"
            />
            <p className="text-[8px] text-gray-400 px-1">
              {limitMode === 'quota_then_daily'
                ? 'Leituras livres antes da trava diária.'
                : 'Total de leituras permitidas (vazio = ilimitado).'}
            </p>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor={`bussola-daily-request-limit-${mIndex}`}
              className="text-[9px] font-black text-gray-400 uppercase tracking-widest px-1 block"
            >
              Limite Diário (IA)
            </label>
            <input
              id={`bussola-daily-request-limit-${mIndex}`}
              type="number"
              min={1}
              value={dailyRequestLimit}
              placeholder="Ilimitado (vazio)"
              onChange={(e) =>
                updateMapping(mIndex, 'bussola_daily_request_limit', parseOptionalPositiveInt(e.target.value))
              }
              className="w-full bg-white dark:bg-[#0b1120] border border-gray-100 dark:border-white/10 rounded-xl px-3 py-2 text-[11px] font-bold text-gray-700 dark:text-gray-200 outline-none focus:ring-1 focus:ring-amber-500/30 shadow-inner"
            />
            <p className="text-[8px] text-gray-400 px-1">
              Reset à meia-noite (Brasília).
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
