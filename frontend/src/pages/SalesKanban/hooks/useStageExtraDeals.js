import { useState, useEffect, useMemo, useCallback } from 'react';
import { apiRequestJson, buildStageDealsPath, KANBAN_PAGE_SIZE } from '../utils/kanbanApiActions';

export function useStageExtraDeals(stage, listQuery = {}) {
    const search = listQuery?.search || '';
    const sort = listQuery?.sort || 'recent';
    const [extraDeals, setExtraDeals] = useState([]);
    const [page, setPage] = useState(1);
    const [hasMoreDeals, setHasMoreDeals] = useState(Boolean(stage?.has_more));
    const [isLoadingMore, setIsLoadingMore] = useState(false);

    useEffect(() => {
        setExtraDeals([]);
        setPage(1);
        setHasMoreDeals(Boolean(stage?.has_more));
    }, [stage?.id, stage?.deals, stage?.has_more]);

    const displayedDeals = useMemo(() => {
        const base = Array.isArray(stage?.deals) ? stage.deals : [];
        if (extraDeals.length === 0) return base;
        const seenIds = new Set(base.map(d => d.id));
        const uniqueExtra = extraDeals.filter(d => !seenIds.has(d.id));
        return [...base, ...uniqueExtra];
    }, [stage?.deals, extraDeals]);

    const loadMoreDeals = useCallback(async () => {
        if (!stage?.id || isLoadingMore || !hasMoreDeals) return;
        const nextPage = page + 1;
        setIsLoadingMore(true);
        try {
            const token = localStorage.getItem('token');
            const clientId = stage?.client_id || localStorage.getItem('activeClientId');
            const headers = {
                'Content-Type': 'application/json',
                'Authorization': token ? `Bearer ${token}` : '',
                ...(clientId ? { 'X-Client-ID': String(clientId) } : {})
            };
            const data = await apiRequestJson(
                buildStageDealsPath(stage.id, { page: nextPage, limit: KANBAN_PAGE_SIZE, search, sort }),
                'GET',
                headers,
                undefined,
                'Não foi possível carregar mais leads da coluna.'
            );
            const newItems = Array.isArray(data?.items) ? data.items : [];
            setExtraDeals(prev => [...prev, ...newItems]);
            setPage(nextPage);
            setHasMoreDeals(Boolean(data?.has_more));
        } catch (err) {
            console.error('Erro ao carregar mais deals da coluna:', err);
        } finally {
            setIsLoadingMore(false);
        }
    }, [stage?.id, stage?.client_id, page, isLoadingMore, hasMoreDeals, search, sort]);

    return {
        displayedDeals,
        hasMoreDeals,
        isLoadingMore,
        loadMoreDeals
    };
}
