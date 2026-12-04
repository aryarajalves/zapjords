import React, { useState } from 'react';
import { FiCheck, FiX, FiRefreshCw, FiSend, FiAlertTriangle } from 'react-icons/fi';
import { formatDateTime } from './mcpAccessUtils';

const EXCLUSION_LABELS = {
    invalido: 'inválidos',
    duplicado: 'duplicados',
    bloqueado: 'bloqueados',
    repouso: 'em repouso',
    etiqueta_excluida: 'etiqueta excluída',
};

const formatBRL = (value) => Number(value || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

const describeAudience = (publico) => {
    if (!publico) return null;
    if (publico.tipo === 'etiquetas') {
        const modo = publico.modo === 'AND' ? 'todas' : 'qualquer uma';
        const extra = publico.excluir_etiquetas?.length ? `, exceto ${publico.excluir_etiquetas.join(', ')}` : '';
        return `Etiquetas (${modo}): ${(publico.etiquetas || []).join(', ')}${extra}`;
    }
    return `Lista enviada pela IA (${publico.quantidade_informada || 0} números)`;
};

// Cartão de um rascunho: prévia + aprovar (com confirmação) / rejeitar (com motivo opcional)
const DraftCard = ({ draft, busy, onApprove, onReject }) => {
    const [mode, setMode] = useState(null); // null | 'approve' | 'reject'
    const [reason, setReason] = useState('');
    const exclusions = Object.entries(draft.excluidos || {}).filter(([, n]) => n > 0);

    return (
        <div data-testid={`mcp-draft-${draft.rascunho_id}`} className="border border-gray-100 dark:border-white/5 bg-white/60 dark:bg-white/[0.02] rounded-2xl p-4 space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                    <div className="text-sm font-bold text-gray-900 dark:text-white flex items-center gap-2">
                        <FiSend className="text-indigo-500" /> {draft.template}
                        {draft.categoria && <span className="text-[10px] font-bold uppercase px-1.5 rounded bg-gray-500/15 text-gray-500">{draft.categoria}</span>}
                    </div>
                    <div className="text-[11px] text-gray-500 dark:text-gray-400">
                        Rascunho #{draft.rascunho_id} · chave <strong>{draft.chave?.nome || 'removida'}</strong> · criado {formatDateTime(draft.criado_em)}
                    </div>
                </div>
                <div className="text-right">
                    <div className="text-lg font-black text-gray-900 dark:text-white">{draft.total_contatos} contatos</div>
                    <div className="text-xs text-amber-600 dark:text-amber-400 font-semibold">≈ {formatBRL(draft.custo_estimado_brl)}</div>
                </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1 text-[11px] text-gray-500 dark:text-gray-400">
                {describeAudience(draft.publico) && <span>Público: {describeAudience(draft.publico)}</span>}
                <span>Envio: {draft.agendar_para ? formatDateTime(draft.agendar_para) : 'assim que aprovado'}</span>
                <span>Excluídos: {exclusions.length ? exclusions.map(([k, n]) => `${n} ${EXCLUSION_LABELS[k] || k}`).join(', ') : 'nenhum'}</span>
                <span>Expira: {formatDateTime(draft.expira_em)}</span>
            </div>

            {draft.amostras?.length > 0 && (
                <div className="space-y-1.5">
                    <div className="text-[10px] font-bold uppercase tracking-wide text-gray-400">Amostras</div>
                    {draft.amostras.map((a, i) => (
                        <div key={i} className="text-xs bg-emerald-500/5 border border-emerald-500/15 rounded-lg p-2">
                            <div className="text-[10px] text-gray-400 mb-0.5">{a.nome || 'Sem nome'} · {a.telefone}</div>
                            <div className="whitespace-pre-wrap text-gray-700 dark:text-gray-200">{a.mensagem}</div>
                        </div>
                    ))}
                </div>
            )}

            {mode === 'approve' && (
                <div role="alert" className="flex gap-2 bg-amber-500/10 border border-amber-500/30 text-amber-700 dark:text-amber-300 rounded-xl p-3 text-xs">
                    <FiAlertTriangle className="flex-shrink-0 mt-0.5" />
                    <span>
                        Confirmar o envio para <strong>{draft.total_contatos} contatos</strong> com custo estimado de{' '}
                        <strong>{formatBRL(draft.custo_estimado_brl)}</strong> na Meta? Depois de enviado não dá para desfazer.
                    </span>
                </div>
            )}
            {mode === 'reject' && (
                <input
                    type="text"
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); onReject(draft, reason.trim()); } }}
                    maxLength={500}
                    placeholder="Motivo (opcional) — a IA verá esta resposta"
                    aria-label="Motivo da rejeição"
                    className="w-full p-2 border border-gray-200 dark:border-white/10 rounded-lg bg-white dark:bg-[#1f2937]/50 text-gray-900 dark:text-white text-xs outline-none focus:ring-2 focus:ring-red-500"
                />
            )}

            <div className="flex flex-wrap justify-end gap-2">
                {mode === null ? (
                    <>
                        <button type="button" onClick={() => setMode('reject')} disabled={busy}
                            className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-red-500/30 text-red-500 hover:bg-red-500/10 disabled:opacity-50 flex items-center gap-1">
                            <FiX /> Rejeitar
                        </button>
                        <button type="button" onClick={() => setMode('approve')} disabled={busy}
                            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50 flex items-center gap-1">
                            <FiCheck /> Aprovar
                        </button>
                    </>
                ) : (
                    <>
                        <button type="button" onClick={() => setMode(null)} disabled={busy}
                            className="px-3 py-1.5 rounded-lg text-xs font-semibold text-gray-500 hover:bg-gray-500/10 disabled:opacity-50">
                            Voltar
                        </button>
                        {mode === 'approve' ? (
                            <button type="button" onClick={() => onApprove(draft)} disabled={busy}
                                className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50">
                                {busy ? 'Aprovando...' : 'Confirmar envio'}
                            </button>
                        ) : (
                            <button type="button" onClick={() => onReject(draft, reason.trim())} disabled={busy}
                                className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-red-600 hover:bg-red-700 text-white disabled:opacity-50">
                                {busy ? 'Rejeitando...' : 'Confirmar rejeição'}
                            </button>
                        )}
                    </>
                )}
            </div>
        </div>
    );
};

// Lista dos disparos preparados por IAs via MCP aguardando aprovação humana
const McpDispatchApprovals = ({ drafts, loading, busyId, onReload, onApprove, onReject }) => (
    <div className="space-y-3">
        <div className="flex items-center justify-between gap-3">
            <p className="text-xs text-gray-500 dark:text-gray-400">
                Disparos preparados por IAs com o escopo <span className="font-mono">disparos:criar</span>. Nada é enviado sem a sua aprovação
                (exceto chaves com confirmação automática, dentro do teto).
            </p>
            <button type="button" onClick={onReload} disabled={loading} aria-label="Atualizar aprovações"
                className="p-2 rounded-lg text-gray-500 hover:bg-gray-500/10 disabled:opacity-50">
                <FiRefreshCw className={loading ? 'animate-spin' : ''} />
            </button>
        </div>
        {loading && drafts.length === 0 && <div className="text-xs text-gray-400">Carregando...</div>}
        {!loading && drafts.length === 0 && (
            <div className="text-xs text-gray-400 border border-dashed border-gray-200 dark:border-white/10 rounded-2xl p-6 text-center">
                Nenhum disparo aguardando aprovação.
            </div>
        )}
        {drafts.map((draft) => (
            <DraftCard key={draft.rascunho_id} draft={draft} busy={busyId === draft.rascunho_id} onApprove={onApprove} onReject={onReject} />
        ))}
    </div>
);

export default McpDispatchApprovals;
