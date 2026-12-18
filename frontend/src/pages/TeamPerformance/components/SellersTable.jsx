import React from 'react';
import { FiUsers, FiMessageSquare, FiTrendingUp, FiFilter, FiCpu, FiUser } from 'react-icons/fi';
import { formatResponseTime } from '../utils/formatDuration';

export default function SellersTable({
  sellersBreakdown = [],
  onSelectSeller,
  onSelectActorType,
  selectedSellerId,
  actorType = 'all',
}) {
  if (!sellersBreakdown || sellersBreakdown.length === 0) {
    return (
      <div className="rounded-2xl border border-gray-200/80 dark:border-white/10 bg-white/60 dark:bg-[#131b2e]/60 backdrop-blur-md p-8 text-center">
        <FiUsers size={36} className="mx-auto text-gray-400 mb-2" />
        <p className="text-sm font-semibold text-gray-700 dark:text-gray-300">
          Nenhuma atividade de atendimento registrada no período selecionado.
        </p>
        <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
          Quando os vendedores ou o Agente de IA enviarem mensagens pelo Chat, os dados aparecerão aqui automaticamente.
        </p>
      </div>
    );
  }

  const maxContacts = Math.max(...sellersBreakdown.map((s) => s.unique_contacts || 0), 1);

  return (
    <div className="overflow-hidden rounded-2xl border border-gray-200/80 dark:border-white/10 bg-white/60 dark:bg-[#131b2e]/60 backdrop-blur-md shadow-sm">
      <div className="p-4 border-b border-gray-100 dark:border-white/5 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FiTrendingUp className="text-blue-500" size={18} />
          <h2 className="text-sm font-bold text-gray-900 dark:text-white uppercase tracking-wider">
            Ranking de Atendimento
          </h2>
        </div>
        <span className="text-xs text-gray-500 dark:text-gray-400">
          {sellersBreakdown.length} atendente(s) com envios
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-gray-50/50 dark:bg-white/[0.02] text-xs font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400 border-b border-gray-100 dark:border-white/5">
            <tr>
              <th className="px-5 py-3">Atendente</th>
              <th className="px-5 py-3">Contatos</th>
              <th className="px-5 py-3">Mensagens</th>
              <th className="px-5 py-3">Tempo Médio</th>
              <th className="px-5 py-3">1ª Resposta</th>
              <th className="px-5 py-3">Pior Tempo</th>
              <th className="px-5 py-3">Última Msg</th>
              <th className="px-5 py-3 text-right">Ação</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100 dark:divide-white/5">
            {sellersBreakdown.map((item, idx) => {
              const isAi = Boolean(item.is_ai || item.actor_type === 'ai');
              const isSelected = isAi
                ? actorType === 'ai'
                : selectedSellerId === item.seller_id;
              const contactRatio = Math.round(((item.unique_contacts || 0) / maxContacts) * 100);

              return (
                <tr
                  key={item.actor_key || item.seller_id || idx}
                  className={`transition-colors hover:bg-gray-50/70 dark:hover:bg-white/[0.03] ${
                    isSelected ? (isAi ? 'bg-purple-50/50 dark:bg-purple-500/10' : 'bg-blue-50/50 dark:bg-blue-500/10') : ''
                  }`}
                >
                  {/* Atendente */}
                  <td className="px-5 py-3.5">
                    <div className="flex items-center gap-3">
                      <div
                        className={`w-9 h-9 rounded-xl text-white font-bold flex items-center justify-center text-xs shadow-sm ${
                          isAi
                            ? 'bg-gradient-to-tr from-purple-600 to-fuchsia-600'
                            : 'bg-gradient-to-tr from-blue-600 to-indigo-600'
                        }`}
                      >
                        {isAi ? <FiCpu size={16} /> : (item.name || 'V')[0]?.toUpperCase()}
                      </div>
                      <div>
                        <div className="flex items-center gap-2 font-semibold text-gray-900 dark:text-white">
                          <span>{item.name}</span>
                          <span
                            className={`inline-flex items-center gap-1 text-[10px] font-bold uppercase px-1.5 py-0.5 rounded border ${
                              isAi
                                ? 'bg-purple-500/10 text-purple-400 border-purple-500/20'
                                : 'bg-blue-500/10 text-blue-400 border-blue-500/20'
                            }`}
                          >
                            {isAi ? <FiCpu size={10} /> : <FiUser size={10} />}
                            {isAi ? 'IA' : 'Humano'}
                          </span>
                        </div>
                        <div className="text-xs text-gray-500 dark:text-gray-400">
                          {item.email || item.role}
                        </div>
                      </div>
                    </div>
                  </td>

                  {/* Contatos Únicos */}
                  <td className="px-5 py-3.5">
                    <div className="flex items-center gap-3">
                      <span className="font-bold text-gray-900 dark:text-white text-base">
                        {item.unique_contacts}
                      </span>
                      <div className="w-16 bg-gray-200 dark:bg-white/10 h-1.5 rounded-full overflow-hidden">
                        <div
                          className={`${isAi ? 'bg-purple-500' : 'bg-blue-500'} h-full rounded-full transition-all duration-500`}
                          style={{ width: `${contactRatio}%` }}
                        />
                      </div>
                    </div>
                  </td>

                  {/* Total de Mensagens */}
                  <td className="px-5 py-3.5">
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-lg bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border border-indigo-500/20 whitespace-nowrap">
                      <FiMessageSquare size={12} />
                      {item.total_messages} msgs
                    </span>
                  </td>

                  {/* Tempo Médio */}
                  <td className="px-5 py-3.5 font-semibold text-emerald-600 dark:text-emerald-400 whitespace-nowrap">
                    {formatResponseTime(item.avg_response_seconds)}
                  </td>

                  {/* 1ª Resposta */}
                  <td className="px-5 py-3.5 font-semibold text-blue-600 dark:text-blue-400 whitespace-nowrap">
                    {formatResponseTime(item.first_response_seconds)}
                  </td>

                  {/* Pior Tempo */}
                  <td className="px-5 py-3.5 font-semibold text-amber-600 dark:text-amber-400 whitespace-nowrap">
                    {formatResponseTime(item.max_response_seconds)}
                  </td>

                  {/* Última Mensagem */}
                  <td className="px-5 py-3.5 text-xs text-gray-500 dark:text-gray-400 whitespace-nowrap">
                    {item.last_message_at
                      ? new Date(item.last_message_at).toLocaleString('pt-BR', {
                          day: '2-digit',
                          month: '2-digit',
                          hour: '2-digit',
                          minute: '2-digit',
                        })
                      : '—'}
                  </td>

                  {/* Ação */}
                  <td className="px-5 py-3.5 text-right">
                    <button
                      type="button"
                      onClick={() => {
                        if (isAi) {
                          onSelectActorType && onSelectActorType(isSelected ? 'all' : 'ai');
                        } else {
                          onSelectSeller(isSelected ? null : item.seller_id);
                        }
                      }}
                      data-testid={isAi ? 'filter-ai-btn' : `filter-seller-btn-${item.seller_id}`}
                      className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer whitespace-nowrap ${
                        isSelected
                          ? isAi
                            ? 'bg-purple-600 text-white'
                            : 'bg-blue-600 text-white'
                          : 'bg-gray-100 hover:bg-gray-200 dark:bg-white/5 dark:hover:bg-white/10 text-gray-700 dark:text-gray-300'
                      }`}
                    >
                      <FiFilter size={12} />
                      {isSelected ? 'Filtro Ativo' : 'Ver Contatos'}
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
