import React from 'react';
import { FiChevronDown, FiRefreshCw } from 'react-icons/fi';

export function KanbanColumnLoadMore({ hasMore, isLoading, onLoadMore }) {
    if (!hasMore) return null;

    return (
        <div className="pt-1 flex justify-center">
            <button
                type="button"
                onClick={onLoadMore}
                disabled={isLoading}
                className="w-full py-2 px-3 rounded-xl border border-white/10 bg-white/5 hover:bg-white/10 text-slate-300 text-xs font-bold flex items-center justify-center gap-1.5 transition-all disabled:opacity-50 cursor-pointer"
            >
                {isLoading ? (
                    <>
                        <FiRefreshCw size={12} className="animate-spin" />
                        Carregando...
                    </>
                ) : (
                    <>
                        <FiChevronDown size={13} />
                        Carregar mais leads
                    </>
                )}
            </button>
        </div>
    );
}
