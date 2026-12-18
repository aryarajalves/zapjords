import { useCallback, useEffect } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';
import { appendTagParams, getContactPhone, tagFiltersKey } from './contactUtils';
import { useContactsModalPagination } from './useContactsModalPagination';
import { useContactsSelection } from './useContactsSelection';
import { useContactsActions } from './useContactsActions';

export {
    getContactPhone,
    useContactsModalPagination,
    useContactsSelection,
    useContactsActions
};

export const useContactsModalLogic = ({
    contactsModal,
    setContactsModal,
    contactsFilter,
    setContactsFilter,
    contactsTypeFilter,
    setContactsTypeFilter,
    contactsErrorFilter,
    setContactsErrorFilter,
    contactsPage,
    setContactsPage,
    contactsPerPage,
    setContactsPerPage,
    contactsTotal,
    activeClient,
    onRefresh,
    contactsSearchPhone,
    setContactsSearchPhone,
    contactsFilterDdi,
    setContactsFilterDdi,
    contactsFilterDdd,
    setContactsFilterDdd,
    contactsTagFilters
}) => {
    const tagKey = tagFiltersKey(contactsTagFilters);

    // 1. Paginação e contagem
    const pagination = useContactsModalPagination({
        contactsModal,
        contactsTotal,
        contactsPage,
        setContactsPage,
        contactsPerPage,
        setContactsPerPage,
        contactsFilter,
        contactsTypeFilter,
        contactsErrorFilter,
        tagKey,
        setContactsSearchPhone,
        setContactsFilterDdi,
        setContactsFilterDdd,
        setContactsErrorFilter
    });

    const {
        currentPage,
        perPage,
        setPage,
        setPerPage,
        totalCount,
        totalPages,
        displayContacts,
        safeModalContacts,
        isClientSidePaging
    } = pagination;

    // Busca remota de todos os contatos do filtro atual
    const getAllTargetContacts = useCallback(async () => {
        if (!contactsModal.triggerId) return [];
        selection.setLoadingAllTarget(true);
        try {
            const allContacts = [];
            let url = `${API_URL}/triggers/${contactsModal.triggerId}/messages`;
            const params = new URLSearchParams();
            if (contactsFilter !== 'all') params.append('status_filter', contactsFilter);
            if (contactsTypeFilter !== 'all') params.append('message_type', contactsTypeFilter);
            if (['failed', 'blocked', 'retrying', 'remaining'].includes(contactsFilter) && contactsErrorFilter !== 'all') {
                params.append('failure_reason', contactsErrorFilter);
            }
            if (contactsSearchPhone) params.append('search_phone', contactsSearchPhone);
            if (contactsFilterDdi) params.append('filter_ddi', contactsFilterDdi);
            if (contactsFilterDdd) params.append('filter_ddd', contactsFilterDdd);
            appendTagParams(params, contactsTagFilters);

            const pageSize = 500;
            const maxPages = 200;
            for (let p = 0; p < maxPages; p++) {
                params.set('limit', pageSize);
                params.set('skip', p * pageSize);
                const res = await fetchWithAuth(`${url}?${params.toString()}`, {}, activeClient?.id);
                if (!res.ok) break;
                const data = await res.json();
                const batch = data.items || [];
                allContacts.push(...batch);
                if (batch.length < pageSize || allContacts.length >= (data.total || 0)) {
                    break;
                }
            }
            return allContacts;
        } catch (err) {
            console.error("Erro ao buscar contatos para ação em massa:", err);
            toast.error("Erro ao buscar contatos para a ação.");
            return [];
        } finally {
            selection.setLoadingAllTarget(false);
        }
    }, [
        contactsModal.triggerId,
        contactsFilter,
        contactsTypeFilter,
        contactsErrorFilter,
        contactsSearchPhone,
        contactsFilterDdi,
        contactsFilterDdd,
        tagKey,
        activeClient?.id
    ]);

    // 2. Seleção de contatos
    const selection = useContactsSelection({
        safeModalContacts,
        displayContacts,
        totalCount,
        isClientSidePaging,
        getAllTargetContacts
    });

    const {
        selectedPhones,
        setSelectedPhones,
        explainError,
        setExplainError,
        loadingAllTarget,
        isSelected,
        toggleSelectOne,
        toggleSelectAll,
        handleSelectAllTarget
    } = selection;

    // Garante que o popup sempre abra sem nada selecionado e limpa seleções ao fechar/trocar de disparo ou filtro
    useEffect(() => {
        setSelectedPhones([]);
    }, [
        contactsModal.isOpen,
        contactsModal.triggerId,
        contactsFilter,
        contactsTypeFilter,
        contactsErrorFilter,
        contactsFilterDdi,
        contactsFilterDdd,
        tagKey,
        setSelectedPhones
    ]);

    // 3. Ações sobre contatos
    const actions = useContactsActions({
        contactsModal,
        setContactsModal,
        selectedPhones,
        setSelectedPhones,
        activeClient,
        onRefresh,
        getAllTargetContacts
    });

    const {
        isTagModalOpen, setIsTagModalOpen,
        isConfirmBlockOpen, setIsConfirmBlockOpen,
        isBulkSendModalOpen, setIsBulkSendModalOpen,
        isChatwootLabelModalOpen, setIsChatwootLabelModalOpen,
        isConfirmRestOpen, setIsConfirmRestOpen,
        isConfirmCancelQueueOpen, setIsConfirmCancelQueueOpen,
        cancelQueueTargets,
        loadingBlock,
        loadingRest,
        loadingCancelQueue,
        taggingAll,
        sendingAll,
        chatwootLabeling,
        restingHours, setRestingHours,
        markContactsResolved,
        handleOpenTagModal,
        handleOpenBulkSendModal,
        handleBlockSelectedContacts,
        handleRestSelectedContacts,
        handleApplyChatwootLabel,
        handleOpenCancelQueueConfirm,
        handleCancelQueueContacts
    } = actions;

    return {
        selectedPhones,
        setSelectedPhones,
        markContactsResolved,
        explainError,
        setExplainError,
        isTagModalOpen,
        setIsTagModalOpen,
        isConfirmBlockOpen,
        setIsConfirmBlockOpen,
        isBulkSendModalOpen,
        setIsBulkSendModalOpen,
        isChatwootLabelModalOpen,
        setIsChatwootLabelModalOpen,
        loadingBlock,
        loadingAllTarget,
        taggingAll,
        sendingAll,
        chatwootLabeling,
        currentPage,
        perPage,
        setPage,
        setPerPage,
        totalCount,
        totalPages,
        displayContacts,
        isConfirmRestOpen,
        setIsConfirmRestOpen,
        isConfirmCancelQueueOpen,
        setIsConfirmCancelQueueOpen,
        cancelQueueTargets,
        restingHours,
        setRestingHours,
        loadingRest,
        loadingCancelQueue,
        handleOpenTagModal,
        handleOpenBulkSendModal,
        handleBlockSelectedContacts,
        handleRestSelectedContacts,
        handleApplyChatwootLabel,
        handleOpenCancelQueueConfirm,
        handleCancelQueueContacts,
        isSelected,
        toggleSelectOne,
        toggleSelectAll,
        handleSelectAllTarget,
        getAllTargetContacts,
        getContactPhone,
        safeModalContacts,
        isClientSidePaging
    };
};

export default useContactsModalLogic;
