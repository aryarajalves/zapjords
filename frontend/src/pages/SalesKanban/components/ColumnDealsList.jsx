import React from 'react';
import { KanbanCard } from './KanbanCard';
import { useStageExtraDeals } from '../hooks/useStageExtraDeals';
import { KanbanColumnLoadMore } from './KanbanColumnLoadMore';

export function ColumnDealsList({
    stage,
    listQuery,
    currentTime,
    onEditDeal,
    onDeleteDeal,
    onOpenChat,
    onOpenHistory,
    onSendTemplate,
    selectedDealIds,
    onToggleSelectDeal
}) {
    const { displayedDeals, hasMoreDeals, isLoadingMore, loadMoreDeals } = useStageExtraDeals(stage, listQuery);

    return (
        <div className="p-2.5 pb-4 overflow-y-auto space-y-2.5 flex-1 min-h-0 custom-scrollbar">
            {displayedDeals && displayedDeals.length > 0 ? (
                <>
                    {displayedDeals.map(deal => (
                        <KanbanCard
                            key={deal.id}
                            deal={deal}
                            stage={stage}
                            currentTime={currentTime}
                            onEdit={onEditDeal}
                            onDelete={onDeleteDeal}
                            onOpenChat={onOpenChat}
                            onOpenHistory={onOpenHistory}
                            onSendTemplate={onSendTemplate}
                            isSelected={selectedDealIds.includes(deal.id)}
                            onToggleSelect={onToggleSelectDeal}
                        />
                    ))}
                    <KanbanColumnLoadMore
                        hasMore={hasMoreDeals}
                        isLoading={isLoadingMore}
                        onLoadMore={loadMoreDeals}
                    />
                    <div className="h-2 shrink-0" aria-hidden="true" />
                </>
            ) : (
                <div className="h-32 flex flex-col items-center justify-center border-2 border-dashed border-white/5 rounded-2xl text-slate-500 text-xs text-center p-3">
                    <span className="text-sm mb-1">📭</span>
                    <span>Nenhum lead nesta etapa</span>
                    <span className="text-[10px] text-slate-600 mt-0.5">Arraste um card para cá</span>
                </div>
            )}
        </div>
    );
}
