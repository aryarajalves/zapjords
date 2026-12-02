import React from 'react';

export default function HotLeadsPagination({
    page,
    totalPages,
    total,
    limit,
    visibleCount,
    onPageChange,
}) {
    if (total === 0) return null;

    const start = (page - 1) * limit + 1;
    const end = Math.min(total, start + Math.max(0, visibleCount - 1));

    return (
        <div className="mt-6 flex flex-col sm:flex-row items-center justify-between gap-4 px-5 py-4 rounded-2xl bg-white/70 dark:bg-gray-900/60 backdrop-blur-md border border-gray-200 dark:border-gray-800">
            <span className="text-xs text-gray-500 dark:text-gray-400">
                Mostrando <strong className="text-gray-800 dark:text-white">{start}</strong>–<strong className="text-gray-800 dark:text-white">{end}</strong> de{' '}
                <strong className="text-gray-800 dark:text-white">{total}</strong> leads quentes
            </span>

            <div className="flex items-center gap-2">
                <button
                    type="button"
                    onClick={() => onPageChange(Math.max(1, page - 1))}
                    disabled={page <= 1}
                    className="px-3 py-1.5 text-xs font-bold rounded-xl border border-gray-200 dark:border-gray-700 bg-white/60 dark:bg-gray-800/60 text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700 disabled:opacity-40 disabled:cursor-not-allowed transition"
                >
                    Anterior
                </button>
                <span className="text-xs font-semibold text-gray-600 dark:text-gray-300 px-2">
                    Página <strong className="text-orange-500">{page}</strong> de {totalPages}
                </span>
                <button
                    type="button"
                    onClick={() => onPageChange(Math.min(totalPages, page + 1))}
                    disabled={page >= totalPages}
                    className="px-3 py-1.5 text-xs font-bold rounded-xl border border-gray-200 dark:border-gray-700 bg-white/60 dark:bg-gray-800/60 text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700 disabled:opacity-40 disabled:cursor-not-allowed transition"
                >
                    Próxima
                </button>
            </div>
        </div>
    );
}
