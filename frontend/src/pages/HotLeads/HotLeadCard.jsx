import React from 'react';
import { FiTrash2, FiClock, FiMessageSquare, FiExternalLink } from 'react-icons/fi';
import { toast } from 'react-hot-toast';

export default function HotLeadCard({
    lead,
    user,
    sellers,
    onAssignSeller,
    onRequestDelete,
}) {
    const isHigh = lead.priority === 'Alta';
    const isLow = lead.priority === 'Baixa';
    const badgeColor = isHigh
        ? 'bg-red-50 text-red-600 dark:bg-red-900/20 dark:text-red-400 border-red-100 dark:border-red-900/30'
        : isLow
            ? 'bg-slate-50 text-slate-600 dark:bg-slate-900/20 dark:text-slate-400 border-slate-100 dark:border-slate-900/30'
            : 'bg-orange-50 text-orange-600 dark:bg-orange-900/20 dark:text-orange-400 border-orange-100 dark:border-orange-900/30';

    return (
        <div className="bg-white dark:bg-gray-800 border border-gray-100 dark:border-gray-700/80 rounded-2xl p-6 shadow-sm hover:shadow-md transition-all flex flex-col justify-between group relative overflow-hidden">
            <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-orange-500 to-amber-500" />
            <div>
                <div className="flex justify-between items-start mb-4">
                    <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-xl bg-orange-50 dark:bg-orange-950/20 flex items-center justify-center text-orange-600 dark:text-orange-400 font-extrabold border border-orange-100 dark:border-orange-900/30">
                            {lead.contact_name ? lead.contact_name[0].toUpperCase() : '?'}
                        </div>
                        <div>
                            <h3 className="font-bold text-gray-900 dark:text-white leading-tight">
                                {lead.contact_name || 'Sem Nome'}
                            </h3>
                            <p className="text-xs text-gray-400 font-mono mt-0.5">{lead.contact_phone}</p>
                        </div>
                    </div>
                    <span className={`px-2 py-0.5 text-[10px] font-black border rounded-md uppercase tracking-wider ${badgeColor}`}>
                        {lead.priority}
                    </span>
                </div>

                <div className="mb-4">
                    <span className="text-[10px] font-black text-orange-500 dark:text-orange-400 uppercase tracking-widest block mb-1">
                        {lead.alert_name || 'Gatilho Desconhecido'}
                    </span>
                    {lead.context_message && (
                        <p className="text-xs text-gray-600 dark:text-gray-400 bg-gray-50 dark:bg-gray-900/50 p-3 rounded-xl border border-gray-100 dark:border-gray-800/40 italic leading-relaxed">
                            "{lead.context_message}"
                        </p>
                    )}
                </div>
            </div>

            <div className="mt-4 pt-4 border-t border-gray-100 dark:border-gray-700/50 flex flex-col gap-3">
                {user && user.role !== 'vendedor' && (
                    <div className="flex items-center justify-between gap-2">
                        <span className="text-[10px] font-black text-gray-400 uppercase tracking-wider">Atribuir:</span>
                        <select
                            value={lead.assigned_user_id || ''}
                            onChange={(e) => onAssignSeller(lead.id, e.target.value)}
                            className="text-xs font-bold px-2 py-1 rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 focus:outline-none focus:ring-1 focus:ring-orange-500 cursor-pointer max-w-[160px] truncate"
                        >
                            <option value="">👤 Fila / Sem Vendedor</option>
                            {sellers.map(s => (
                                <option key={s.id} value={s.id}>👤 {s.full_name}</option>
                            ))}
                        </select>
                    </div>
                )}

                {user && user.role === 'vendedor' && (
                    <div className="flex items-center gap-1.5 text-xs text-gray-500">
                        <FiClock size={12} />
                        <span>Atribuído a você</span>
                    </div>
                )}

                <div className="flex items-center justify-between mt-1">
                    <div className="flex gap-2">
                        <a
                            href={`https://wa.me/${lead.contact_phone}`}
                            target="_blank"
                            rel="noreferrer"
                            className="p-2 text-gray-400 hover:text-green-500 hover:bg-green-50 dark:hover:bg-green-950/20 rounded-lg transition-colors"
                            title="Chamar no WhatsApp"
                        >
                            <FiExternalLink size={16} />
                        </a>
                        <button
                            onClick={() => {
                                toast.success("Abrindo conversa...");
                                window.open(`https://wa.me/${lead.contact_phone}`, "_blank");
                            }}
                            className="p-2 text-gray-400 hover:text-blue-500 hover:bg-blue-50 dark:hover:bg-blue-950/20 rounded-lg transition-colors"
                            title="Ver Conversa"
                        >
                            <FiMessageSquare size={16} />
                        </button>
                    </div>

                    {user && user.role !== 'vendedor' && (
                        <button
                            onClick={() => onRequestDelete(lead)}
                            className="p-2 text-gray-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-950/20 rounded-lg transition"
                            title="Remover da Fila"
                        >
                            <FiTrash2 size={16} />
                        </button>
                    )}
                </div>
            </div>
        </div>
    );
}
