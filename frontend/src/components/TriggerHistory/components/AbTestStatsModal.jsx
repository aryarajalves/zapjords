import React, { useEffect, useState, useCallback } from 'react';
import { FiX, FiRefreshCw, FiAward, FiAlertTriangle, FiCheckCircle, FiShield } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { fetchWithAuth } from '../../../AuthContext';
import { API_URL } from '../../../config';
import { useClient } from '../../../contexts/ClientContext';

const VARIANT_BADGE = {
    A: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
    B: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
    C: 'bg-purple-500/15 text-purple-400 border-purple-500/30',
    D: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
};

export default function AbTestStatsModal({ isOpen, onClose, triggerId }) {
    const { activeClient } = useClient();
    const [loading, setLoading] = useState(false);
    const [stats, setStats] = useState(null);

    const loadStats = useCallback(async ({ silent = false } = {}) => {
        if (!triggerId || !activeClient?.id) return;
        if (!silent) setLoading(true);
        try {
            const res = await fetchWithAuth(`${API_URL}/triggers/${triggerId}/ab-stats`, {}, activeClient.id);
            if (!res.ok) {
                throw new Error('Não foi possível carregar o placar do Teste A/B.');
            }
            const data = await res.json();
            setStats(data);
        } catch (err) {
            if (!silent) {
                toast.error(err?.message || 'Erro ao carregar placar do Teste A/B');
            }
        } finally {
            if (!silent) setLoading(false);
        }
    }, [triggerId, activeClient?.id]);

    useEffect(() => {
        if (!isOpen) return;
        loadStats({ silent: false });
        const intervalId = setInterval(() => {
            loadStats({ silent: true });
        }, 3000);
        return () => clearInterval(intervalId);
    }, [isOpen, loadStats]);

    // Fechamento via tecla ESC (nunca fechar ao clicar fora)
    useEffect(() => {
        if (!isOpen) return;
        const handleKeyDown = (e) => {
            if (e.key === 'Escape') onClose();
        };
        window.addEventListener('keydown', handleKeyDown);
        return () => window.removeEventListener('keydown', handleKeyDown);
    }, [isOpen, onClose]);

    if (!isOpen) return null;

    const variants = stats?.variants || [];
    const totalRescued = stats?.total_rescued_contacts || 0;
    const failoverEvents = stats?.failover_events || [];

    return (
        <div
            className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4"
            data-testid="ab-test-stats-modal"
            role="dialog"
            aria-modal="true"
        >
            <div className="w-full max-w-4xl bg-slate-900 border border-white/10 rounded-3xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh]">
                {/* Header */}
                <div className="flex items-center justify-between px-6 py-5 border-b border-white/10 bg-slate-950/60">
                    <div>
                        <h3 className="text-lg font-black text-white flex items-center gap-2">
                            <span>🧪</span> Placar do Teste A/B — Disparo #{triggerId}
                            <span
                                data-testid="ab-live-indicator"
                                className="ml-1 px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 text-[10px] font-bold flex items-center gap-1.5"
                            >
                                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                                Ao vivo
                            </span>
                        </h3>
                        <p className="text-xs text-slate-400 mt-0.5">
                            Comparativo por template e monitoramento de failover automático
                        </p>
                    </div>
                    <div className="flex items-center gap-2">
                        <button
                            type="button"
                            onClick={() => loadStats({ silent: false })}
                            disabled={loading}
                            className="px-3 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-slate-200 border border-white/10 text-xs font-bold flex items-center gap-1.5 transition-all disabled:opacity-50"
                        >
                            <FiRefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
                            Atualizar
                        </button>
                        <button
                            type="button"
                            onClick={onClose}
                            aria-label="Fechar modal"
                            className="p-2 rounded-xl bg-white/5 hover:bg-red-500/20 text-slate-300 hover:text-red-300 border border-white/10 transition-all"
                        >
                            <FiX className="w-4 h-4" />
                        </button>
                    </div>
                </div>

                {/* Body */}
                <div className="p-6 overflow-y-auto space-y-5">
                    {loading && !stats ? (
                        <div className="py-12 text-center text-slate-400 text-sm font-medium">
                            Carregando métricas do Teste A/B...
                        </div>
                    ) : (
                        <>
                            {(totalRescued > 0 || failoverEvents.length > 0) && (
                                <div className="p-4 rounded-2xl bg-indigo-500/10 border border-indigo-500/30 flex items-start gap-3">
                                    <FiShield className="w-5 h-5 text-indigo-400 flex-shrink-0 mt-0.5" />
                                    <div className="text-xs text-indigo-200 space-y-1">
                                        <p className="font-black text-indigo-300">
                                            ♻️ Failover Automático Acionado — {totalRescued} contato(s) resgatado(s) sem perda!
                                        </p>
                                        {failoverEvents.map((ev, idx) => (
                                            <p key={idx} className="text-slate-300">
                                                • Variante <strong>{ev.variant}</strong> pausada/bloqueada pela Meta ({ev.reason}). Restantes ativas:{' '}
                                                <strong>{ev.remaining_active?.length ? ev.remaining_active.join(', ') : 'Nenhuma'}</strong>
                                            </p>
                                        ))}
                                    </div>
                                </div>
                            )}

                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                {variants.map((v) => {
                                    const isBlocked = v.status === 'blocked';
                                    const isWinner = !isBlocked && stats?.winner_variant && stats.winner_variant === v.key;
                                    return (
                                        <div
                                            key={v.key}
                                            className={`p-5 rounded-2xl border transition-all ${
                                                isBlocked
                                                    ? 'bg-red-950/20 border-red-500/30'
                                                    : isWinner
                                                    ? 'bg-emerald-950/30 border-emerald-500/40 shadow-lg shadow-emerald-900/20'
                                                    : 'bg-slate-950/50 border-white/10'
                                            }`}
                                        >
                                            <div className="flex items-start justify-between gap-2 mb-3">
                                                <div className="space-y-1 min-w-0">
                                                    <div className="flex items-center gap-2 flex-wrap">
                                                        <span className={`px-2.5 py-0.5 rounded-lg border text-xs font-black ${VARIANT_BADGE[v.key] || VARIANT_BADGE.A}`}>
                                                            Variante {v.key} ({v.weight}%)
                                                        </span>
                                                        {isWinner && (
                                                            <span className="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/30 text-[10px] font-black flex items-center gap-1">
                                                                <FiAward className="w-3 h-3" /> Melhor Interação
                                                            </span>
                                                        )}
                                                    </div>
                                                    <p className="text-sm font-bold text-white truncate" title={v.template_name}>
                                                        {v.template_name}
                                                    </p>
                                                </div>

                                                {isBlocked ? (
                                                    <span className="px-2 py-1 rounded-full bg-red-500/15 text-red-400 border border-red-500/30 text-[10px] font-black flex items-center gap-1 flex-shrink-0">
                                                        <FiAlertTriangle className="w-3 h-3" /> Bloqueado
                                                    </span>
                                                ) : (
                                                    <span className="px-2 py-1 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 text-[10px] font-black flex items-center gap-1 flex-shrink-0">
                                                        <FiCheckCircle className="w-3 h-3" /> Ativo
                                                    </span>
                                                )}
                                            </div>

                                            {isBlocked && v.blocked_reason && (
                                                <p className="text-[11px] text-red-300/90 bg-red-500/10 rounded-xl p-2.5 mb-3 border border-red-500/20">
                                                    {v.blocked_reason}
                                                </p>
                                            )}

                                            <div className="grid grid-cols-3 gap-2 text-center">
                                                <div className="p-2.5 rounded-xl bg-white/5">
                                                    <div className="text-[10px] text-slate-400 uppercase font-bold">Enviados</div>
                                                    <div className="text-base font-black text-white">{v.sent}</div>
                                                </div>
                                                <div className="p-2.5 rounded-xl bg-white/5">
                                                    <div className="text-[10px] text-slate-400 uppercase font-bold">Entregues</div>
                                                    <div className="text-base font-black text-sky-400">
                                                        {v.delivered} <span className="text-[10px] text-slate-400">({v.delivery_rate}%)</span>
                                                    </div>
                                                </div>
                                                <div className="p-2.5 rounded-xl bg-white/5">
                                                    <div className="text-[10px] text-slate-400 uppercase font-bold">Lidos</div>
                                                    <div className="text-base font-black text-emerald-400">
                                                        {v.read} <span className="text-[10px] text-slate-400">({v.read_rate}%)</span>
                                                    </div>
                                                </div>
                                                <div className="p-2.5 rounded-xl bg-white/5">
                                                    <div className="text-[10px] text-slate-400 uppercase font-bold">Interações</div>
                                                    <div className="text-base font-black text-amber-400">
                                                        {v.interactions} <span className="text-[10px] text-slate-400">({v.interaction_rate}%)</span>
                                                    </div>
                                                </div>
                                                <div className="p-2.5 rounded-xl bg-white/5">
                                                    <div className="text-[10px] text-slate-400 uppercase font-bold">Falhas</div>
                                                    <div className="text-base font-black text-red-400">{v.failed}</div>
                                                </div>
                                                <div className="p-2.5 rounded-xl bg-white/5">
                                                    <div className="text-[10px] text-slate-400 uppercase font-bold">Custo</div>
                                                    <div className="text-base font-black text-slate-200">
                                                        R$ {Number(v.cost_brl || 0).toFixed(2)}
                                                    </div>
                                                </div>
                                            </div>

                                            {(v.rescued_from > 0 || v.rescued_to > 0) && (
                                                <div className="mt-3 pt-2.5 border-t border-white/10 flex items-center justify-between text-[11px] text-indigo-300 font-semibold">
                                                    {v.rescued_from > 0 && <span>↩️ {v.rescued_from} migrados para outras variantes</span>}
                                                    {v.rescued_to > 0 && <span>♻️ {v.rescued_to} resgatados nesta variante</span>}
                                                </div>
                                            )}
                                        </div>
                                    );
                                })}
                            </div>
                        </>
                    )}
                </div>

                {/* Footer */}
                <div className="px-6 py-4 border-t border-white/10 bg-slate-950/60 flex justify-end">
                    <button
                        type="button"
                        onClick={onClose}
                        className="px-5 py-2.5 rounded-xl bg-white/10 hover:bg-white/15 text-white text-xs font-black uppercase tracking-wider transition-all"
                    >
                        Fechar
                    </button>
                </div>
            </div>
        </div>
    );
}
