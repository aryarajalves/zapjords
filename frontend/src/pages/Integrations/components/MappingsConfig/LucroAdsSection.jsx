import React from 'react';
import { FiTrendingUp, FiInfo } from 'react-icons/fi';

const LucroAdsSection = ({ mapping, mIndex, updateMapping }) => {
  const isActive = Boolean(mapping.lucroads_active);

  return (
    <div className="pt-6 border-t border-gray-50 dark:border-slate-800">
      <div className="bg-emerald-500/5 dark:bg-emerald-500/[0.03] border border-emerald-500/15 rounded-2xl p-5 space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-8 h-8 bg-emerald-500/10 rounded-lg flex items-center justify-center text-emerald-500 shrink-0">
              <FiTrendingUp size={16} />
            </div>
            <div className="min-w-0">
              <h5 className="text-[11px] font-black text-emerald-600 dark:text-emerald-400 uppercase tracking-tight">
                Encaminhar para LucroAds
              </h5>
              <p className="text-[9px] text-gray-500 dark:text-gray-400">
                Envie o JSON bruto da venda (com UTMs, sck e src) para o LucroAds em tempo real
              </p>
            </div>
          </div>
          <label className="relative inline-flex items-center cursor-pointer shrink-0">
            <input
              type="checkbox"
              aria-label="Ativar encaminhamento para LucroAds"
              className="sr-only peer"
              checked={isActive}
              onChange={(e) => updateMapping(mIndex, 'lucroads_active', e.target.checked)}
            />
            <div className="w-9 h-5 bg-gray-200 peer-focus:outline-none rounded-full peer dark:bg-slate-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all dark:border-slate-600 peer-checked:bg-emerald-600"></div>
          </label>
        </div>

        {isActive && (
          <div className="flex items-start gap-2.5 bg-white/70 dark:bg-[#0b1120]/70 border border-emerald-500/15 rounded-xl px-3.5 py-2.5 text-[10px] text-gray-600 dark:text-gray-300">
            <FiInfo size={14} className="text-emerald-500 shrink-0 mt-0.5" />
            <p className="leading-relaxed">
              Quando este gatilho receber um webhook, o ZapJords encaminhará automaticamente o{' '}
              <span className="font-bold text-gray-800 dark:text-gray-100">JSON bruto original</span>{' '}
              de forma assíncrona (sem atrasar os disparos do WhatsApp) usando a URL Base e o Segredo configurados em{' '}
              <span className="font-bold text-emerald-700 dark:text-emerald-300">
                Configurações → Avançado → LucroAds
              </span>{' '}
              deste cliente.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

export default LucroAdsSection;
