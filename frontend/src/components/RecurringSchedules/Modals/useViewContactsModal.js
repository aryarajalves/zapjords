import { useState, useEffect, useRef } from 'react';
import { toast } from 'react-hot-toast';

export function useViewContactsModal({ viewingContacts, onSaveExclusions, onRefreshContacts }) {
    const [localExclusions, setLocalExclusions] = useState([]);
    const [filterType, setFilterType] = useState('all'); // 'all' | 'active' | 'excluded'
    const [isRefreshing, setIsRefreshing] = useState(false);

    // Filtros de Público Alvo Dinâmicos (Interação e Data de Criação)
    const [interactionFilter, setInteractionFilter] = useState(null); // null | 7 | 14 | 30 | 60 | 90
    const [createdFilter, setCreatedFilter] = useState(null); // null | 7 | 14 | 30 | 60 | 90

    // Estados de Paginação (0-indexed no footer)
    const [currentPage, setCurrentPage] = useState(0);
    const [pageSize, setPageSize] = useState(50);
    const lastIdRef = useRef(null);

    useEffect(() => {
        if (!viewingContacts) {
            lastIdRef.current = null;
            return;
        }
        if (lastIdRef.current !== viewingContacts.id) {
            lastIdRef.current = viewingContacts.id;
            setLocalExclusions(viewingContacts.exclusion_list || []);
            setInteractionFilter(viewingContacts.interaction_filter_days || null);
            setCreatedFilter(viewingContacts.created_filter_days || null);
            setFilterType('all');
            setCurrentPage(0);
        }
    }, [viewingContacts]);

    // Resetar página quando filtrar ou alterar limite
    useEffect(() => {
        setCurrentPage(0);
    }, [filterType, pageSize, interactionFilter, createdFilter]);

    // Buscar página atual no servidor quando parâmetros mudarem
    useEffect(() => {
        if (!viewingContacts?.id || !onRefreshContacts) return;
        const targetKey = `${viewingContacts.id}|${currentPage + 1}|${pageSize}|${filterType}|${interactionFilter || ''}|${createdFilter || ''}`;
        if (viewingContacts._queryKey === targetKey) return;
        onRefreshContacts(viewingContacts.id, {
            page: currentPage + 1,
            limit: pageSize,
            filter_type: filterType,
            interaction_filter_days: interactionFilter,
            created_filter_days: createdFilter,
        });
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [viewingContacts?.id, currentPage, pageSize, filterType, interactionFilter, createdFilter]);

    const contacts = viewingContacts?.contacts || [];

    const handleToggleExclusion = (phone) => {
        setLocalExclusions(prev => {
            if (prev.includes(phone)) {
                return prev.filter(p => p !== phone);
            } else {
                return [...prev, phone];
            }
        });
    };

    const hasChanges = viewingContacts
        ? JSON.stringify([...localExclusions].sort()) !== JSON.stringify([...(viewingContacts.exclusion_list || [])].sort())
          || (interactionFilter || null) !== (viewingContacts.interaction_filter_days || null)
          || (createdFilter || null) !== (viewingContacts.created_filter_days || null)
        : false;

    const totalGeneral = typeof viewingContacts?.count === 'number' ? viewingContacts.count : contacts.length;
    const activeCount = typeof viewingContacts?.active_count === 'number'
        ? viewingContacts.active_count
        : contacts.filter(c => !localExclusions.includes(c.phone)).length;
    const excludedCount = typeof viewingContacts?.excluded_count === 'number'
        ? viewingContacts.excluded_count
        : contacts.filter(c => localExclusions.includes(c.phone)).length;

    const totalFiltered = typeof viewingContacts?.total === 'number' ? viewingContacts.total : contacts.length;
    const totalPages = viewingContacts?.total_pages || Math.max(1, Math.ceil(totalFiltered / pageSize));
    const displayedContacts = contacts;

    const handleSave = async () => {
        if (onSaveExclusions && viewingContacts) {
            await onSaveExclusions(viewingContacts.id, {
                exclusion_list: localExclusions,
                interaction_filter_days: interactionFilter ? Number(interactionFilter) : null,
                created_filter_days: createdFilter ? Number(createdFilter) : null
            });
        }
    };

    const handleRefresh = async () => {
        if (onRefreshContacts && viewingContacts) {
            setIsRefreshing(true);
            try {
                await onRefreshContacts(viewingContacts.id, {
                    page: currentPage + 1,
                    limit: pageSize,
                    filter_type: filterType,
                    interaction_filter_days: interactionFilter,
                    created_filter_days: createdFilter,
                });
                toast.success("Contatos atualizados com sucesso!");
            } catch (err) {
                toast.error("Erro ao atualizar contatos.");
            } finally {
                setIsRefreshing(false);
            }
        }
    };

    return {
        localExclusions,
        filterType,
        setFilterType,
        isRefreshing,
        currentPage,
        setCurrentPage,
        pageSize,
        setPageSize,
        contacts,
        totalGeneral,
        activeCount,
        excludedCount,
        activeContacts: contacts.filter(c => !localExclusions.includes(c.phone)),
        excludedContacts: contacts.filter(c => localExclusions.includes(c.phone)),
        totalFiltered,
        totalPages,
        displayedContacts,
        hasChanges,
        interactionFilter,
        setInteractionFilter,
        createdFilter,
        setCreatedFilter,
        handleToggleExclusion,
        handleSave,
        handleRefresh
    };
}
