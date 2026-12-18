import React, { useState, useMemo, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import {
    FiTrello, FiPlus, FiDollarSign, FiCheckCircle, FiSearch, FiEdit2,
    FiTag, FiColumns, FiPackage, FiTrendingUp, FiMinimize2, FiMaximize2,
    FiTrash2, FiMessageSquare, FiMoreHorizontal, FiSliders
} from 'react-icons/fi';
import { computeBoardWindowAndUnreadStats } from '../utils/kanbanApiActions';
import { KanbanSortSelect } from './KanbanSortSelect';

const STAGE_BAR_COLORS = {
    blue: 'bg-blue-500', rose: 'bg-rose-500', amber: 'bg-amber-500', purple: 'bg-purple-500',
    emerald: 'bg-emerald-500', slate: 'bg-slate-500', indigo: 'bg-indigo-500', cyan: 'bg-cyan-500'
};

export function KanbanHeader({
    pipelines, selectedPipelineId, onSelectPipeline, boardData, searchTerm, onSearchChange,
    filterWindowOpenOnly = false, onToggleFilterWindowOpen, filterUnreadOnly = false, onToggleFilterUnread,
    filterProduct = 'all', onFilterProductChange, products = [], sortBy = 'recent', onSortChange,
    onOpenNewPipeline, onOpenEditPipeline, onDeletePipeline, onOpenNewDeal, onOpenNewStage,
    onOpenProducts, productsCount = 0
}) {
    const selectedPipeline = pipelines.find(p => p.id === selectedPipelineId);
    // Métricas recolhidas por padrão para priorizar a altura das colunas do Kanban
    const [showMetrics, setShowMetrics] = useState(() => localStorage.getItem('kanban_show_metrics') === 'true');
    const [moreOpen, setMoreOpen] = useState(false);
    const [filtersOpen, setFiltersOpen] = useState(false);
    const [moreCoords, setMoreCoords] = useState({ bottom: 0, right: 0 });
    const [filtersCoords, setFiltersCoords] = useState({ bottom: 0, right: 0 });
    const moreBtnRef = useRef(null);
    const filtersBtnRef = useRef(null);

    useEffect(() => {
        if (!moreOpen && !filtersOpen) return undefined;
        const onKey = (e) => {
            if (e.key === 'Escape') {
                setMoreOpen(false);
                setFiltersOpen(false);
            }
        };
        window.addEventListener('keydown', onKey);
        return () => window.removeEventListener('keydown', onKey);
    }, [moreOpen, filtersOpen]);

    const toggleMetrics = () => {
        setShowMetrics(prev => {
            const next = !prev;
            localStorage.setItem('kanban_show_metrics', String(next));
            return next;
        });
    };

    const formatCurrency = (val) => Number(val || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

    const liveWindowAndUnread = useMemo(() => {
        const computed = computeBoardWindowAndUnreadStats(boardData);
        return {
            total: boardData?.total_deals ?? computed.totalDeals,
            windowOpenCount: boardData?.total_window_open_deals !== undefined ? boardData.total_window_open_deals : computed.windowOpenCount,
            windowOpenPercentage: boardData?.window_open_percentage !== undefined ? boardData.window_open_percentage : computed.windowOpenPercentage,
            unreadDealsCount: boardData?.total_unread_deals !== undefined ? boardData.total_unread_deals : computed.unreadDealsCount,
            countWithProduct: computed.countWithProduct,
            countWithoutProduct: computed.countWithoutProduct
        };
    }, [boardData]);

    const activeFiltersCount =
        (filterWindowOpenOnly ? 1 : 0) +
        (filterUnreadOnly ? 1 : 0) +
        (filterProduct && filterProduct !== 'all' ? 1 : 0);

    const openMoreMenu = () => {
        if (!moreOpen && moreBtnRef.current) {
            const rect = moreBtnRef.current.getBoundingClientRect();
            setMoreCoords({ bottom: rect.bottom, right: rect.right });
        }
        setFiltersOpen(false);
        setMoreOpen(p => !p);
    };

    const openFiltersMenu = () => {
        if (!filtersOpen && filtersBtnRef.current) {
            const rect = filtersBtnRef.current.getBoundingClientRect();
            setFiltersCoords({ bottom: rect.bottom, right: rect.right });
        }
        setMoreOpen(false);
        setFiltersOpen(p => !p);
    };

    return (
        <div className="space-y-2 mb-2">
            {/* Linha 1: Título + Seletor de Pipeline + Nova Oportunidade + Mais opções */}
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-2.5">
                <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-xl bg-blue-600/10 border border-blue-500/20 text-blue-400 shadow-inner">
                        <FiTrello size={20} />
                    </div>
                    <div>
                        <h1 className="text-lg md:text-xl font-black text-white tracking-tight flex items-center gap-2">
                            Kanban de Vendas
                            {selectedPipeline?.product_name && (
                                <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-blue-500/10 border border-blue-500/30 text-blue-400 font-bold flex items-center gap-1">
                                    <FiTag size={10} />
                                    {selectedPipeline.product_name}
                                </span>
                            )}
                        </h1>
                        <p className="text-[11px] text-slate-400 hidden sm:block">
                            Gestão visual de oportunidades, fechamento e automação por estágios de produto.
                        </p>
                    </div>
                </div>

                <div className="flex items-center gap-2 flex-wrap">
                    <div className="relative">
                        <select
                            data-testid="kanban-pipeline-select"
                            value={selectedPipelineId || ''}
                            onChange={(e) => onSelectPipeline(Number(e.target.value))}
                            className="bg-slate-900 border border-white/10 text-white font-bold text-xs rounded-xl px-3 py-2 outline-none cursor-pointer focus:border-blue-500 transition-all pr-8 appearance-none"
                        >
                            {pipelines.map(pipe => (
                                <option key={pipe.id} value={pipe.id} className="bg-slate-900 text-white">
                                    {pipe.name} {pipe.product_name ? `(${pipe.product_name})` : ''}
                                </option>
                            ))}
                        </select>
                        <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-slate-400">▼</div>
                    </div>

                    <button
                        type="button"
                        onClick={() => onOpenNewDeal(null)}
                        className="flex items-center gap-1.5 px-3.5 py-2 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white rounded-xl text-xs font-black shadow-lg shadow-blue-500/20 transition-all cursor-pointer"
                    >
                        <FiPlus size={14} />
                        <span>Nova Oportunidade</span>
                    </button>

                    <button
                        ref={moreBtnRef}
                        type="button"
                        data-testid="kanban-header-more-btn"
                        onClick={openMoreMenu}
                        aria-haspopup="menu"
                        aria-expanded={moreOpen}
                        className={`flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold border transition-all cursor-pointer ${
                            moreOpen
                                ? 'bg-blue-600/20 text-blue-300 border-blue-500/40'
                                : 'bg-slate-800/80 hover:bg-slate-700/80 text-slate-200 border-white/10'
                        }`}
                    >
                        <FiMoreHorizontal size={14} />
                        <span>Mais opções</span>
                    </button>

                    {moreOpen && createPortal(
                        <>
                            <div className="fixed inset-0 z-[99999]" onClick={() => setMoreOpen(false)} />
                            <div
                                role="menu"
                                data-testid="kanban-header-more-menu"
                                className="fixed bg-slate-900 border border-white/10 rounded-xl shadow-2xl z-[100000] p-1.5 space-y-1"
                                style={{
                                    right: Math.max(8, window.innerWidth - moreCoords.right),
                                    top: moreCoords.bottom + 6,
                                    minWidth: 220,
                                }}
                            >
                                <button
                                    type="button"
                                    role="menuitem"
                                    onClick={() => { setMoreOpen(false); toggleMetrics(); }}
                                    className="w-full px-3 py-2 rounded-lg text-xs font-semibold text-cyan-300 hover:bg-white/5 flex items-center gap-2 text-left cursor-pointer"
                                >
                                    {showMetrics ? <FiMinimize2 size={13} /> : <FiMaximize2 size={13} />}
                                    <span>{showMetrics ? 'Recolher Métricas' : 'Ver Métricas'}</span>
                                </button>

                                <button
                                    type="button"
                                    role="menuitem"
                                    onClick={() => { setMoreOpen(false); onOpenProducts(); }}
                                    className="w-full px-3 py-2 rounded-lg text-xs font-semibold text-amber-300 hover:bg-white/5 flex items-center justify-between gap-2 text-left cursor-pointer"
                                >
                                    <span className="flex items-center gap-2">
                                        <FiPackage size={13} />
                                        <span>Produtos</span>
                                    </span>
                                    {productsCount > 0 && (
                                        <span className="px-1.5 py-0.5 rounded-full text-[10px] bg-amber-500/20 text-amber-300 font-black">
                                            {productsCount}
                                        </span>
                                    )}
                                </button>

                                <button
                                    type="button"
                                    role="menuitem"
                                    onClick={() => { setMoreOpen(false); onOpenNewStage(); }}
                                    className="w-full px-3 py-2 rounded-lg text-xs font-semibold text-emerald-300 hover:bg-white/5 flex items-center gap-2 text-left cursor-pointer"
                                >
                                    <FiColumns size={13} />
                                    <span>+ Nova Coluna</span>
                                </button>

                                <button
                                    type="button"
                                    role="menuitem"
                                    onClick={() => { setMoreOpen(false); onOpenNewPipeline(); }}
                                    className="w-full px-3 py-2 rounded-lg text-xs font-semibold text-blue-300 hover:bg-white/5 flex items-center gap-2 text-left cursor-pointer"
                                >
                                    <FiPlus size={13} />
                                    <span>Novo Pipeline</span>
                                </button>

                                {selectedPipeline && (
                                    <div className="border-t border-white/10 pt-1 mt-1 space-y-1">
                                        <button
                                            type="button"
                                            role="menuitem"
                                            onClick={() => { setMoreOpen(false); onOpenEditPipeline(selectedPipeline); }}
                                            className="w-full px-3 py-2 rounded-lg text-xs font-semibold text-slate-200 hover:bg-white/5 flex items-center gap-2 text-left cursor-pointer"
                                        >
                                            <FiEdit2 size={13} />
                                            <span>Editar Pipeline</span>
                                        </button>
                                        {onDeletePipeline && (
                                            <button
                                                type="button"
                                                role="menuitem"
                                                onClick={() => { setMoreOpen(false); onDeletePipeline(selectedPipeline); }}
                                                className="w-full px-3 py-2 rounded-lg text-xs font-semibold text-rose-400 hover:bg-rose-500/15 flex items-center gap-2 text-left cursor-pointer"
                                            >
                                                <FiTrash2 size={13} />
                                                <span>Excluir Pipeline</span>
                                            </button>
                                        )}
                                    </div>
                                )}
                            </div>
                        </>,
                        document.body
                    )}
                </div>
            </div>

            {/* Linha 2 (Opcional / Recolhida por padrão): Resumo Financeiro & Taxa de Conversão */}
            {showMetrics && (
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5 transition-all" data-testid="kanban-metrics-grid">
                    <div className="bg-slate-900/60 border border-white/5 rounded-xl px-3 py-2 flex items-center justify-between">
                        <div>
                            <span className="text-[9px] font-black uppercase tracking-wider text-slate-400">Total em Negociação</span>
                            <div className="text-base font-black text-white">{formatCurrency(boardData?.total_value)}</div>
                        </div>
                        <div className="p-1.5 rounded-lg bg-blue-500/10 text-blue-400"><FiDollarSign size={16} /></div>
                    </div>

                    <div className="bg-slate-900/60 border border-white/5 rounded-xl px-3 py-2 flex items-center justify-between">
                        <div>
                            <span className="text-[9px] font-black uppercase tracking-wider text-slate-400">Vendas Fechadas (Ganho)</span>
                            <div className="text-base font-black text-emerald-400">{formatCurrency(boardData?.total_won_value)}</div>
                        </div>
                        <div className="p-1.5 rounded-lg bg-emerald-500/10 text-emerald-400"><FiCheckCircle size={16} /></div>
                    </div>

                    <div className="bg-slate-900/60 border border-white/5 rounded-xl px-3 py-2 flex items-center justify-between">
                        <div>
                            <span className="text-[9px] font-black uppercase tracking-wider text-slate-400">Total de Leads / Deals</span>
                            <div className="text-base font-black text-white">
                                {boardData?.total_deals || 0} <span className="text-[11px] font-medium text-slate-400">({boardData?.total_won_deals || 0} ganhos)</span>
                            </div>
                        </div>
                        <div className="p-1.5 rounded-lg bg-purple-500/10 text-purple-400"><FiTrello size={16} /></div>
                    </div>

                    <div className="bg-slate-900/60 border border-white/5 rounded-xl px-3 py-2 flex items-center justify-between">
                        <div>
                            <span className="text-[9px] font-black uppercase tracking-wider text-slate-400">Taxa de Conversão</span>
                            <div className="text-base font-black text-cyan-400">
                                {Number(boardData?.conversion_rate || 0).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 2 })}%
                            </div>
                            <span className="text-[9px] font-bold text-slate-500">
                                {boardData?.total_won_deals || 0} de {boardData?.total_deals || 0} convertidos
                            </span>
                        </div>
                        <div className="p-1.5 rounded-lg bg-cyan-500/10 text-cyan-400"><FiTrendingUp size={16} /></div>
                    </div>
                </div>
            )}

            {/* Linha 3: Barra de Distribuição + Filtros em Dropdown + Ordenação + Busca */}
            <div className="bg-slate-900/50 border border-white/5 rounded-xl p-2.5 space-y-1.5">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-[10px] font-black uppercase tracking-wider text-white">Distribuição do Funil</span>
                        <span className="text-[9px] font-bold text-slate-400 bg-white/5 px-2 py-0.5 rounded-full border border-white/5">
                            {boardData?.total_deals || 0} {boardData?.total_deals === 1 ? 'lead' : 'leads'} totais
                        </span>
                        <span
                            data-testid="board-window-24h-summary"
                            className="text-[10px] font-black text-emerald-300 bg-emerald-500/15 px-2.5 py-0.5 rounded-full border border-emerald-500/30 flex items-center gap-1.5"
                            title="Porcentagem e quantidade total de leads neste pipeline que estão com a janela de 24h aberta agora"
                        >
                            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse shrink-0" />
                            <span>
                                Janela 24h: {liveWindowAndUnread.windowOpenPercentage}% ({liveWindowAndUnread.windowOpenCount}/{liveWindowAndUnread.total})
                            </span>
                        </span>
                    </div>

                    <div className="flex items-center gap-2 flex-wrap sm:flex-nowrap">
                        <button
                            ref={filtersBtnRef}
                            type="button"
                            data-testid="kanban-filters-dropdown-btn"
                            onClick={openFiltersMenu}
                            aria-haspopup="menu"
                            aria-expanded={filtersOpen}
                            className={`px-2.5 py-1 rounded-lg text-[11px] font-black flex items-center gap-1.5 border transition-all cursor-pointer whitespace-nowrap ${
                                activeFiltersCount > 0 || filtersOpen
                                    ? 'bg-indigo-600/25 text-indigo-300 border-indigo-400/50'
                                    : 'bg-slate-950/60 text-slate-300 border-white/10 hover:border-indigo-400/40 hover:text-white'
                            }`}
                        >
                            <FiSliders size={11} />
                            <span>Filtros{activeFiltersCount > 0 ? ` (${activeFiltersCount})` : ''}</span>
                        </button>

                        {filtersOpen && createPortal(
                            <>
                                <div className="fixed inset-0 z-[99999]" onClick={() => setFiltersOpen(false)} />
                                <div
                                    role="menu"
                                    data-testid="kanban-filters-dropdown-menu"
                                    className="fixed bg-slate-900 border border-white/10 rounded-xl shadow-2xl z-[100000] p-2 space-y-2"
                                    style={{
                                        right: Math.max(8, window.innerWidth - filtersCoords.right),
                                        top: filtersCoords.bottom + 6,
                                        minWidth: 245,
                                    }}
                                >
                                    {onToggleFilterWindowOpen && (
                                        <button
                                            type="button"
                                            data-testid="kanban-filter-window-24h-btn"
                                            onClick={onToggleFilterWindowOpen}
                                            className={`w-full px-3 py-2 rounded-lg text-xs font-bold flex items-center justify-between border transition-all cursor-pointer ${
                                                filterWindowOpenOnly
                                                    ? 'bg-emerald-600/25 text-emerald-300 border-emerald-500/40'
                                                    : 'bg-slate-950/60 text-slate-300 border-white/5 hover:border-emerald-500/30'
                                            }`}
                                        >
                                            <span className="flex items-center gap-2">
                                                <span className={`w-2 h-2 rounded-full ${filterWindowOpenOnly ? 'bg-emerald-400' : 'bg-emerald-500/70'}`} />
                                                <span>Janela 24h ({liveWindowAndUnread.windowOpenCount})</span>
                                            </span>
                                            {filterWindowOpenOnly && <span className="text-emerald-400 font-black">✓</span>}
                                        </button>
                                    )}

                                    {onToggleFilterUnread && (
                                        <button
                                            type="button"
                                            data-testid="kanban-filter-unread-btn"
                                            onClick={onToggleFilterUnread}
                                            className={`w-full px-3 py-2 rounded-lg text-xs font-bold flex items-center justify-between border transition-all cursor-pointer ${
                                                filterUnreadOnly
                                                    ? 'bg-emerald-600/25 text-emerald-300 border-emerald-500/40'
                                                    : 'bg-slate-950/60 text-slate-300 border-white/5 hover:border-emerald-500/30'
                                            }`}
                                        >
                                            <span className="flex items-center gap-2">
                                                <FiMessageSquare size={12} />
                                                <span>Não lidas ({liveWindowAndUnread.unreadDealsCount})</span>
                                            </span>
                                            {filterUnreadOnly && <span className="text-emerald-400 font-black">✓</span>}
                                        </button>
                                    )}

                                    {onFilterProductChange && (
                                        <div className="space-y-1 pt-1 border-t border-white/10">
                                            <span className="block text-[9px] font-black uppercase tracking-wider text-slate-400 px-1">
                                                Produto
                                            </span>
                                            <select
                                                data-testid="kanban-filter-product-select"
                                                value={filterProduct || 'all'}
                                                onChange={(e) => onFilterProductChange(e.target.value)}
                                                className="w-full px-2.5 py-1.5 rounded-lg text-xs font-bold border border-white/10 bg-slate-950 text-white outline-none cursor-pointer"
                                            >
                                                <option value="all" className="bg-slate-900 text-white">📦 Todos os produtos</option>
                                                <option value="with_product" className="bg-slate-900 text-emerald-400">🏷️ Com produto ({liveWindowAndUnread.countWithProduct})</option>
                                                <option value="without_product" className="bg-slate-900 text-amber-400">🚫 Sem produto ({liveWindowAndUnread.countWithoutProduct})</option>
                                                {products && products.length > 0 && (
                                                    <optgroup label="Por tipo de produto" className="bg-slate-900 text-slate-400">
                                                        {products.map(p => (
                                                            <option key={p.id} value={`prod_${p.id}`} className="bg-slate-900 text-white">
                                                                {p.name}
                                                            </option>
                                                        ))}
                                                    </optgroup>
                                                )}
                                            </select>
                                        </div>
                                    )}
                                </div>
                            </>,
                            document.body
                        )}

                        <KanbanSortSelect value={sortBy} onChange={onSortChange} />

                        <div className="relative w-full sm:w-52">
                            <FiSearch className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" size={13} />
                            <input
                                type="text"
                                value={searchTerm}
                                onChange={(e) => onSearchChange(e.target.value)}
                                placeholder="Buscar por nome, telefone ou e-mail..."
                                className="w-full bg-slate-950/60 border border-white/10 rounded-lg pl-8 pr-6 py-1 text-xs text-white placeholder:text-slate-500 outline-none focus:border-blue-500/50 transition-all"
                            />
                            {searchTerm && (
                                <button
                                    type="button"
                                    onClick={() => onSearchChange('')}
                                    className="absolute right-1.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white text-xs px-1 cursor-pointer"
                                >
                                    ✕
                                </button>
                            )}
                        </div>
                    </div>
                </div>

                {/* Barra de Progresso Proporcional Fina */}
                <div className="w-full h-1.5 rounded-full bg-slate-800/80 border border-white/10 overflow-hidden flex shadow-inner">
                    {boardData?.stages?.map((st) => {
                        const pct = st.percentage || 0;
                        if (pct <= 0) return null;
                        const barBg = STAGE_BAR_COLORS[st.color] || 'bg-blue-500';
                        return (
                            <div
                                key={st.id}
                                style={{ width: `${pct}%` }}
                                className={`${barBg} h-full transition-all duration-500 relative group cursor-pointer`}
                                title={`${st.name}: ${st.total_deals || 0} leads (${pct}%)`}
                            />
                        );
                    })}
                    {(!boardData?.total_deals || boardData.total_deals === 0) && (
                        <div className="w-full h-full bg-slate-800/40 text-[9px] text-slate-500 flex items-center justify-center font-bold">
                            Nenhum lead no funil ainda
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
