import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import FolderDropdown from './FolderDropdown';

const TriggerFilters = ({
    filterName, setFilterName, dateRange, setDateRange, filterStatus, setFilterStatus,
    triggerType, setTriggerType, customStart, setCustomStart, customEnd, setCustomEnd,
    itemsPerPage, setItemsPerPage, fetchHistory, onNavigateToBulk, onNavigateToFunnels, onNavigateToChat, setPage,
    showOnlyPinned, setShowOnlyPinned,
    showOnlyAbTest, setShowOnlyAbTest,
    showOnlyTemplateAborted, setShowOnlyTemplateAborted,
    folders, loadingFolders, selectedFolderId, onSelectFolder, createFolder, updateFolder, deleteFolder,
    sortBy, setSortBy
}) => {
    const [filtersOpen, setFiltersOpen] = useState(false);
    const [moreOpen, setMoreOpen] = useState(false);
    const [filtersCoords, setFiltersCoords] = useState({ bottom: 0, left: 0 });
    const [moreCoords, setMoreCoords] = useState({ bottom: 0, right: 0 });
    const filtersBtnRef = useRef(null);
    const moreBtnRef = useRef(null);

    useEffect(() => {
        if (!filtersOpen && !moreOpen) return undefined;
        const onKey = (e) => {
            if (e.key === 'Escape') {
                setFiltersOpen(false);
                setMoreOpen(false);
            }
        };
        window.addEventListener('keydown', onKey);
        return () => window.removeEventListener('keydown', onKey);
    }, [filtersOpen, moreOpen]);

    const hasExtraFilterOptions = Boolean(setShowOnlyPinned || setShowOnlyAbTest || setShowOnlyTemplateAborted);
    const activeExtraFiltersCount =
        (showOnlyPinned ? 1 : 0) +
        (showOnlyAbTest ? 1 : 0) +
        (showOnlyTemplateAborted ? 1 : 0);

    const hasNavOptions = Boolean(onNavigateToBulk || onNavigateToFunnels || onNavigateToChat);

    const toggleFiltersMenu = () => {
        if (!filtersOpen && filtersBtnRef.current) {
            const rect = filtersBtnRef.current.getBoundingClientRect();
            setFiltersCoords({ bottom: rect.bottom, left: rect.left });
        }
        setMoreOpen(false);
        setFiltersOpen((prev) => !prev);
    };

    const toggleMoreMenu = () => {
        if (!moreOpen && moreBtnRef.current) {
            const rect = moreBtnRef.current.getBoundingClientRect();
            setMoreCoords({ bottom: rect.bottom, right: rect.right });
        }
        setFiltersOpen(false);
        setMoreOpen((prev) => !prev);
    };

    return (
        <div className="p-6 border-b border-gray-100 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/50 flex flex-col gap-4">
            <div className="flex gap-2 items-center">
                <div className="flex items-center gap-2">
                    <select
                        value={itemsPerPage}
                        onChange={(e) => { setItemsPerPage(Number(e.target.value)); setPage(1); }}
                        className="px-2 py-1 border border-gray-300 dark:border-gray-600 rounded-lg text-xs text-gray-600 dark:text-gray-300 focus:ring-2 focus:ring-blue-500 outline-none bg-white dark:bg-gray-700"
                    >
                        <option value={10}>10 itens</option>
                        <option value={25}>25 itens</option>
                        <option value={50}>50 itens</option>
                        <option value={100}>100 itens</option>
                    </select>
                    <button
                        onClick={fetchHistory}
                        className="p-2 text-gray-400 hover:text-blue-600 transition"
                        title="Atualizar"
                    >
                        <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                        </svg>
                    </button>
                </div>
            </div>

            <div className="flex flex-wrap gap-3 items-center">
                <input
                    type="text"
                    placeholder="Buscar por funil..."
                    value={filterName}
                    onChange={(e) => { setFilterName(e.target.value); setPage(1); }}
                    className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg text-sm w-48 focus:ring-2 focus:ring-blue-500 outline-none bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
                <select
                    value={dateRange}
                    onChange={(e) => { setDateRange(e.target.value); setPage(1); }}
                    className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 outline-none bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                >
                    <option value="all">Todo o período</option>
                    <option value="today">Hoje</option>
                    <option value="7days">Últimos 7 dias</option>
                    <option value="14days">Últimos 14 dias</option>
                    <option value="month">Este mês</option>
                    <option value="custom">Personalizado</option>
                </select>
                <select
                    value={filterStatus}
                    onChange={(e) => { setFilterStatus(e.target.value); setPage(1); }}
                    className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 outline-none bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                >
                    <option value="all">Todos os status</option>
                    <option value="pending">Agendado</option>
                    <option value="processing">Enviando</option>
                    <option value="completed">Enviado</option>
                    <option value="failed">Falha</option>
                    <option value="aborted">Abortado</option>
                    <option value="cancelled">Cancelado</option>
                </select>
                <select
                    value={sortBy || 'recent'}
                    onChange={(e) => { setSortBy(e.target.value); setPage(1); }}
                    className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 outline-none bg-white dark:bg-gray-700 text-gray-900 dark:text-white font-semibold"
                >
                    <option value="recent">🕒 Mais Recentes</option>
                    <option value="largest">🚀 Maiores Disparos</option>
                </select>

                {/* Dropdown de Filtros Extras (Fixados, Teste A/B, Template Abortado) */}
                {hasExtraFilterOptions && (
                    <>
                        <button
                            ref={filtersBtnRef}
                            type="button"
                            data-testid="history-extra-filters-btn"
                            onClick={toggleFiltersMenu}
                            aria-haspopup="menu"
                            aria-expanded={filtersOpen}
                            className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium border transition-all cursor-pointer ${
                                activeExtraFiltersCount > 0 || filtersOpen
                                    ? 'bg-indigo-600/20 border-indigo-500/60 text-indigo-300 shadow-sm'
                                    : 'bg-white dark:bg-gray-700 border-gray-300 dark:border-gray-600 text-gray-600 dark:text-gray-300 hover:border-indigo-400 hover:text-indigo-400'
                            }`}
                        >
                            <span>🎛️</span>
                            <span>Filtros{activeExtraFiltersCount > 0 ? ` (${activeExtraFiltersCount})` : ''}</span>
                            <svg xmlns="http://www.w3.org/2000/svg" className={`h-3.5 w-3.5 transition-transform ${filtersOpen ? 'rotate-180' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                            </svg>
                        </button>

                        {filtersOpen && createPortal(
                            <>
                                <div className="fixed inset-0 z-[99999]" onClick={() => setFiltersOpen(false)} />
                                <div
                                    role="menu"
                                    data-testid="history-extra-filters-menu"
                                    className="fixed bg-white dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 rounded-xl shadow-2xl z-[100000] p-1.5 space-y-1"
                                    style={{
                                        left: Math.min(filtersCoords.left, window.innerWidth - 240),
                                        top: filtersCoords.bottom + 6,
                                        minWidth: 225,
                                    }}
                                >
                                    {setShowOnlyPinned && (
                                        <button
                                            type="button"
                                            role="menuitemcheckbox"
                                            aria-checked={Boolean(showOnlyPinned)}
                                            data-testid="filter-pinned-only-btn"
                                            onClick={() => setShowOnlyPinned(v => !v)}
                                            className={`w-full px-3 py-2 text-xs font-semibold rounded-lg flex items-center justify-between gap-2 text-left transition-colors cursor-pointer ${
                                                showOnlyPinned
                                                    ? 'bg-amber-500/15 text-amber-300'
                                                    : 'text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-white/5'
                                            }`}
                                        >
                                            <span className="flex items-center gap-2">
                                                <span>🔖</span>
                                                Apenas Fixados
                                            </span>
                                            {showOnlyPinned && <span className="text-amber-400 font-black">✓</span>}
                                        </button>
                                    )}

                                    {setShowOnlyAbTest && (
                                        <button
                                            type="button"
                                            role="menuitemcheckbox"
                                            aria-checked={Boolean(showOnlyAbTest)}
                                            data-testid="filter-ab-test-only-btn"
                                            onClick={() => setShowOnlyAbTest(v => !v)}
                                            className={`w-full px-3 py-2 text-xs font-semibold rounded-lg flex items-center justify-between gap-2 text-left transition-colors cursor-pointer ${
                                                showOnlyAbTest
                                                    ? 'bg-indigo-500/20 text-indigo-300'
                                                    : 'text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-white/5'
                                            }`}
                                        >
                                            <span className="flex items-center gap-2">
                                                <span>🧪</span>
                                                Teste A/B
                                            </span>
                                            {showOnlyAbTest && <span className="text-indigo-400 font-black">✓</span>}
                                        </button>
                                    )}

                                    {setShowOnlyTemplateAborted && (
                                        <button
                                            type="button"
                                            role="menuitemcheckbox"
                                            aria-checked={Boolean(showOnlyTemplateAborted)}
                                            data-testid="filter-template-aborted-only-btn"
                                            onClick={() => setShowOnlyTemplateAborted(v => !v)}
                                            className={`w-full px-3 py-2 text-xs font-semibold rounded-lg flex items-center justify-between gap-2 text-left transition-colors cursor-pointer ${
                                                showOnlyTemplateAborted
                                                    ? 'bg-red-500/20 text-red-300'
                                                    : 'text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-white/5'
                                            }`}
                                        >
                                            <span className="flex items-center gap-2">
                                                <span>🛑</span>
                                                Template Abortado
                                            </span>
                                            {showOnlyTemplateAborted && <span className="text-red-400 font-black">✓</span>}
                                        </button>
                                    )}

                                    {activeExtraFiltersCount > 0 && (
                                        <div className="border-t border-gray-100 dark:border-white/10 pt-1 mt-1">
                                            <button
                                                type="button"
                                                onClick={() => {
                                                    setShowOnlyPinned?.(false);
                                                    setShowOnlyAbTest?.(false);
                                                    setShowOnlyTemplateAborted?.(false);
                                                }}
                                                className="w-full px-3 py-1.5 text-[11px] font-bold text-slate-400 hover:text-white rounded-lg hover:bg-white/5 text-center transition-colors cursor-pointer"
                                            >
                                                Limpar filtros
                                            </button>
                                        </div>
                                    )}
                                </div>
                            </>,
                            document.body
                        )}
                    </>
                )}

                {folders && onSelectFolder && (
                    <FolderDropdown
                        folders={folders}
                        loadingFolders={loadingFolders}
                        selectedFolderId={selectedFolderId}
                        onSelectFolder={onSelectFolder}
                        createFolder={createFolder}
                        updateFolder={updateFolder}
                        deleteFolder={deleteFolder}
                    />
                )}

                {/* Dropdown Mais Opções (Disparo em Massa, Funis, Chat) */}
                {hasNavOptions && (
                    <>
                        <button
                            ref={moreBtnRef}
                            type="button"
                            data-testid="history-more-options-btn"
                            onClick={toggleMoreMenu}
                            aria-haspopup="menu"
                            aria-expanded={moreOpen}
                            className={`flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium border transition-all cursor-pointer ${
                                moreOpen
                                    ? 'bg-blue-600/20 border-blue-500/50 text-blue-300'
                                    : 'bg-white dark:bg-gray-700 border-gray-300 dark:border-gray-600 text-gray-600 dark:text-gray-300 hover:border-blue-400 hover:text-blue-400'
                            }`}
                        >
                            <span>⋯</span>
                            <span>Mais opções</span>
                        </button>

                        {moreOpen && createPortal(
                            <>
                                <div className="fixed inset-0 z-[99999]" onClick={() => setMoreOpen(false)} />
                                <div
                                    role="menu"
                                    data-testid="history-more-options-menu"
                                    className="fixed bg-white dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 rounded-xl shadow-2xl z-[100000] p-1.5 space-y-1"
                                    style={{
                                        right: Math.max(8, window.innerWidth - moreCoords.right),
                                        top: moreCoords.bottom + 6,
                                        minWidth: 205,
                                    }}
                                >
                                    {onNavigateToBulk && (
                                        <button
                                            type="button"
                                            role="menuitem"
                                            onClick={() => { setMoreOpen(false); onNavigateToBulk(); }}
                                            className="w-full px-3 py-2 text-xs font-semibold rounded-lg flex items-center gap-2.5 text-left text-gray-700 dark:text-gray-200 hover:bg-indigo-500/15 hover:text-indigo-300 transition-colors cursor-pointer"
                                        >
                                            <span>🚀</span>
                                            Disparo em Massa
                                        </button>
                                    )}

                                    {onNavigateToFunnels && (
                                        <button
                                            type="button"
                                            role="menuitem"
                                            onClick={() => { setMoreOpen(false); onNavigateToFunnels(); }}
                                            className="w-full px-3 py-2 text-xs font-semibold rounded-lg flex items-center gap-2.5 text-left text-gray-700 dark:text-gray-200 hover:bg-blue-500/15 hover:text-blue-300 transition-colors cursor-pointer"
                                        >
                                            <span>📚</span>
                                            Funis
                                        </button>
                                    )}

                                    {onNavigateToChat && (
                                        <button
                                            type="button"
                                            role="menuitem"
                                            onClick={() => { setMoreOpen(false); onNavigateToChat(); }}
                                            className="w-full px-3 py-2 text-xs font-semibold rounded-lg flex items-center gap-2.5 text-left text-gray-700 dark:text-gray-200 hover:bg-cyan-500/15 hover:text-cyan-300 transition-colors cursor-pointer"
                                        >
                                            <span>💬</span>
                                            Chat
                                        </button>
                                    )}
                                </div>
                            </>,
                            document.body
                        )}
                    </>
                )}

                {dateRange === 'custom' && (
                    <div className="flex gap-2 items-center">
                        <input type="date" value={customStart} onChange={(e) => { setCustomStart(e.target.value); setPage(1); }} className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg text-sm bg-white dark:bg-gray-700 text-gray-900 dark:text-white" />
                        <span className="text-gray-400">-</span>
                        <input type="date" value={customEnd} onChange={(e) => { setCustomEnd(e.target.value); setPage(1); }} className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg text-sm bg-white dark:bg-gray-700 text-gray-900 dark:text-white" />
                    </div>
                )}
            </div>
        </div>
    );
};

export const Pagination = ({ page, totalPages, totalItems, setPage }) => {
    return (
        <div className="p-4 border-t border-gray-100 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/30 flex justify-between items-center">
            <div className="flex flex-col">
                <div className="text-sm text-gray-500 dark:text-gray-400">
                    Página <strong>{page}</strong> de <strong>{totalPages}</strong>
                </div>
                <div className="text-[10px] text-gray-400 uppercase font-bold tracking-tight">
                    Total de {totalItems} registros
                </div>
            </div>
            <div className="flex gap-2">
                <button
                    onClick={() => setPage(p => Math.max(1, p - 1))}
                    disabled={page === 1}
                    className="px-4 py-2 bg-white dark:bg-gray-800 border border-gray-300 dark:border-gray-600 rounded-lg text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50 transition shadow-sm font-medium"
                >
                    Anterior
                </button>
                <button
                    onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                    disabled={page === totalPages || totalPages === 0}
                    className="px-4 py-2 bg-white dark:bg-gray-800 border border-gray-300 dark:border-gray-600 rounded-lg text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50 transition shadow-sm font-medium"
                >
                    Próxima
                </button>
            </div>
        </div>
    );
};

export default TriggerFilters;
