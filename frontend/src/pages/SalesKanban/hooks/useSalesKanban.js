import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { toast } from 'react-hot-toast';
import { resolveUrl } from '../../../config';
import { useClient } from '../../../contexts/ClientContext';
import { filterKanbanStages, apiRequestJson, buildBoardPath } from '../utils/kanbanApiActions';

const SEARCH_DEBOUNCE_MS = 400;
const SORT_STORAGE_KEY = 'kanban_sort_by';

function readSavedSort() {
    try {
        return localStorage.getItem(SORT_STORAGE_KEY) || 'recent';
    } catch {
        return 'recent';
    }
}

// Com busca ativa, o contador de cada coluna mostra só os cards encontrados no servidor
function applySearchCounts(data, search) {
    if (!data?.stages || !search) return data;
    return {
        ...data,
        stages: data.stages.map(stage => (
            typeof stage.matching_deals === 'number' ? { ...stage, total_deals: stage.matching_deals } : stage
        ))
    };
}

export function useSalesKanban({ onViewChange, products = [] }) {
    const { activeClient } = useClient();
    const clientId = activeClient?.id;

    const [pipelines, setPipelines] = useState([]);

    const [selectedPipelineId, setSelectedPipelineId] = useState(() => {
        if (typeof window === 'undefined' || !clientId) return null;
        try {
            const saved = localStorage.getItem('kanban_selected_pipeline_' + clientId);
            return saved ? Number(saved) : null;
        } catch {
            return null;
        }
    });
    const [boardData, setBoardData] = useState(null);
    const [isLoading, setIsLoading] = useState(true);
    const [isBoardLoading, setIsBoardLoading] = useState(false);
    const [isSyncing, setIsSyncing] = useState(false);
    const [searchTerm, setSearchTerm] = useState('');
    const [debouncedSearch, setDebouncedSearch] = useState('');
    const [sortBy, setSortByState] = useState(readSavedSort);
    const queryRef = useRef({ search: '', sort: sortBy });
    const boardRequestRef = useRef(0);
    const selectedPipelineIdRef = useRef(selectedPipelineId);
    selectedPipelineIdRef.current = selectedPipelineId;
    queryRef.current = { search: debouncedSearch, sort: sortBy };

    const setSortBy = useCallback((value) => {
        setSortByState(value || 'recent');
        try {
            localStorage.setItem(SORT_STORAGE_KEY, value || 'recent');
        } catch {
            // ignore
        }
    }, []);

    useEffect(() => {
        const handle = setTimeout(() => setDebouncedSearch((searchTerm || '').trim()), SEARCH_DEBOUNCE_MS);
        return () => clearTimeout(handle);
    }, [searchTerm]);
    const [filterWindowOpenOnly, setFilterWindowOpenOnly] = useState(false);
    const [filterUnreadOnly, setFilterUnreadOnly] = useState(false);
    const [filterProduct, setFilterProduct] = useState('all');

    // Modais
    const [isPipelineModalOpen, setIsPipelineModalOpen] = useState(false);
    const [pipelineToEdit, setPipelineToEdit] = useState(null);
    const [isDealModalOpen, setIsDealModalOpen] = useState(false);
    const [dealToEdit, setDealToEdit] = useState(null);
    const [initialStageForNewDeal, setInitialStageForNewDeal] = useState(null);
    const [isStageModalOpen, setIsStageModalOpen] = useState(false);
    const [stageToEdit, setStageToEdit] = useState(null);
    const [lostReasonModal, setLostReasonModal] = useState({ isOpen: false, deal: null, targetStageId: null });
    const [deleteModal, setDeleteModal] = useState({ isOpen: false, type: null, id: null, title: '', message: '' });

    const getAuthHeaders = useCallback(() => {
        const token = localStorage.getItem('token');
        return {
            'Content-Type': 'application/json',
            'Authorization': token ? `Bearer ${token}` : '',
            'X-Client-ID': clientId ? String(clientId) : ''
        };
    }, [clientId]);

    const fetchPipelines = useCallback(async () => {
        if (!clientId) return;
        try {
            setIsLoading(true);
            const data = await apiRequestJson('/api/crm/pipelines', 'GET', getAuthHeaders(), undefined, 'Falha ao carregar pipelines');
            setPipelines(data);

            if (data.length > 0) {
                const currentId = selectedPipelineIdRef.current;
                let resolvedId = currentId && data.some(p => p.id === currentId)
                    ? currentId
                    : null;
                if (!resolvedId) {
                    try {
                        const saved = localStorage.getItem('kanban_selected_pipeline_' + clientId);
                        const savedId = saved ? Number(saved) : null;
                        if (savedId && data.some(p => p.id === savedId)) resolvedId = savedId;
                    } catch {
                        // ignore
                    }
                }
                if (!resolvedId) {
                    const defaultPipe = data.find(p => p.is_default) || data[0];
                    resolvedId = defaultPipe.id;
                }
                // Só ativa isBoardLoading se o pipeline realmente mudou (evita gap sem travar quando já carregado)
                if (resolvedId && resolvedId !== currentId) {
                    setIsBoardLoading(true);
                    setSelectedPipelineId(resolvedId);
                }
            }
        } catch (err) {
            console.error('Erro ao buscar pipelines:', err);
            toast.error('Não foi possível carregar os pipelines de vendas.');
        } finally {
            setIsLoading(false);
        }
    }, [clientId, getAuthHeaders]);

    const fetchBoard = useCallback(async (pipelineId, { silent = false } = {}) => {
        if (!clientId || !pipelineId) return;
        const requestId = ++boardRequestRef.current;
        const { search, sort } = queryRef.current;
        try {
            if (!silent) setIsBoardLoading(true);
            const data = await apiRequestJson(buildBoardPath(pipelineId, { search, sort }), 'GET', getAuthHeaders(), undefined, 'Falha ao carregar quadro');
            // Descarta respostas antigas (ex.: usuário digitou de novo antes da busca anterior voltar)
            if (requestId !== boardRequestRef.current) return;
            setBoardData(applySearchCounts(data, search));
        } catch (err) {
            console.error('Erro ao carregar quadro do CRM:', err);
            toast.error('Erro ao carregar colunas do Kanban.');
        } finally {
            if (!silent) setIsBoardLoading(false);
        }
    }, [clientId, getAuthHeaders]);

    useEffect(() => {
        fetchPipelines();
    }, [fetchPipelines]);

    useEffect(() => {
        if (selectedPipelineId) {
            fetchBoard(selectedPipelineId);
            try {
                if (clientId) {
                    localStorage.setItem('kanban_selected_pipeline_' + clientId, String(selectedPipelineId));
                }
            } catch {
                // ignore
            }
        }
    }, [selectedPipelineId, fetchBoard, clientId]);

    // Busca e ordenação são feitas no servidor: recarrega o quadro sem o modal de carregamento
    const isFirstQueryRun = useRef(true);
    useEffect(() => {
        if (isFirstQueryRun.current) {
            isFirstQueryRun.current = false;
            return;
        }
        if (selectedPipelineId) fetchBoard(selectedPipelineId, { silent: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [debouncedSearch, sortBy]);

    const listQuery = useMemo(() => ({ search: debouncedSearch, sort: sortBy }), [debouncedSearch, sortBy]);

    const handleMoveDeal = async (dealId, targetStageId, optionalLostReason = null) => {
        if (!boardData) return;

        // Se o card já está na mesma coluna (mesmo estágio), não atualiza nada
        let currentStageId = null;
        let foundDeal = null;
        for (const stg of boardData.stages || []) {
            const d = stg.deals?.find(item => item.id === dealId);
            if (d) {
                foundDeal = d;
                currentStageId = stg.id;
                break;
            }
        }

        if (currentStageId !== null && Number(currentStageId) === Number(targetStageId)) {
            return;
        }

        const targetStage = boardData.stages?.find(s => s.id === targetStageId);
        const isLostStage = targetStage && (
            targetStage.stage_type === 'lost' ||
            targetStage.name.toLowerCase().includes('desistencia') ||
            targetStage.name.toLowerCase().includes('desistência') ||
            targetStage.name.toLowerCase().includes('perdido')
        );

        if (isLostStage && optionalLostReason === null) {
            if (foundDeal) {
                setLostReasonModal({ isOpen: true, deal: foundDeal, targetStageId });
                return;
            }
        }

        setLostReasonModal({ isOpen: false, deal: null, targetStageId: null });

        setBoardData(prev => {
            if (!prev) return prev;
            let movedDeal = null;
            const updatedStages = prev.stages.map(stage => {
                const filtered = stage.deals.filter(d => {
                    if (d.id === dealId) {
                        movedDeal = {
                            ...d,
                            stage_id: targetStageId,
                            lost_reason: optionalLostReason !== null ? optionalLostReason : d.lost_reason,
                            status: isLostStage ? 'lost' : d.status
                        };
                        return false;
                    }
                    return true;
                });
                return { ...stage, deals: filtered };
            });

            if (movedDeal) {
                const finalStages = updatedStages.map(stage => (
                    stage.id === targetStageId ? { ...stage, deals: [movedDeal, ...stage.deals] } : stage
                ));
                return { ...prev, stages: finalStages };
            }
            return prev;
        });

        try {
            const bodyPayload = { stage_id: targetStageId };
            if (optionalLostReason !== null && optionalLostReason !== undefined) {
                bodyPayload.lost_reason = optionalLostReason;
            }
            const res = await fetch(resolveUrl(`/api/crm/deals/${dealId}/move`), {
                method: 'PATCH',
                headers: getAuthHeaders(),
                body: JSON.stringify(bodyPayload)
            });
            if (!res.ok) throw new Error('Falha ao mover card');
            await res.json();
            toast.success('Oportunidade atualizada!');
            if (selectedPipelineId) fetchBoard(selectedPipelineId);
        } catch (err) {
            console.error('Erro ao mover deal:', err);
            toast.error('Erro ao salvar movimentação da oportunidade.');
            if (selectedPipelineId) fetchBoard(selectedPipelineId);
        }
    };

    const handleConfirmLostReason = (lostReasonText) => {
        if (lostReasonModal.deal && lostReasonModal.targetStageId) {
            handleMoveDeal(lostReasonModal.deal.id, lostReasonModal.targetStageId, lostReasonText || 'Desistência informada');
        }
    };

    const handleSyncHistory = async () => {
        if (!selectedPipelineId) return;
        setIsSyncing(true);
        try {
            const result = await apiRequestJson(`/api/crm/pipelines/${selectedPipelineId}/sync-history`, 'POST', getAuthHeaders(), undefined, 'Falha ao sincronizar');
            toast.success(result.message || 'Histórico sincronizado com sucesso!');
            fetchBoard(selectedPipelineId);
            fetchPipelines();
        } catch (err) {
            console.error('Erro na sincronização:', err);
            toast.error('Erro ao puxar histórico retroativo de leads.');
        } finally {
            setIsSyncing(false);
        }
    };

    const handleSavePipeline = async (payload) => {
        try {
            const isEditing = Boolean(pipelineToEdit?.id);
            const path = isEditing ? `/api/crm/pipelines/${pipelineToEdit.id}` : '/api/crm/pipelines';
            const saved = await apiRequestJson(path, isEditing ? 'PUT' : 'POST', getAuthHeaders(), payload, isEditing ? 'Falha ao atualizar pipeline' : 'Falha ao criar pipeline');
            toast.success(isEditing ? 'Pipeline atualizado!' : 'Novo Pipeline de Vendas criado com sucesso!');
            setIsPipelineModalOpen(false);
            setPipelineToEdit(null);
            await fetchPipelines();
            setSelectedPipelineId(saved.id);
        } catch (err) {
            console.error('Erro ao salvar pipeline:', err);
            toast.error(err.message || 'Não foi possível salvar o pipeline de produto.');
        }
    };

    const handleDeletePipeline = async (pipelineId) => {
        try {
            await apiRequestJson(`/api/crm/pipelines/${pipelineId}`, 'DELETE', getAuthHeaders(), undefined, 'Falha ao excluir pipeline');
            toast.success('Pipeline excluído com sucesso.');
            setDeleteModal({ isOpen: false, type: null, id: null, title: '', message: '' });
            await fetchPipelines();
        } catch (err) {
            console.error('Erro ao excluir pipeline:', err);
            toast.error(err.message || 'Erro ao excluir pipeline.');
        }
    };

    const handleSaveDeal = async (payload) => {
        try {
            const isEditing = Boolean(dealToEdit?.id);
            const path = isEditing ? `/api/crm/deals/${dealToEdit.id}` : '/api/crm/deals';
            await apiRequestJson(path, isEditing ? 'PUT' : 'POST', getAuthHeaders(), payload, 'Falha ao salvar oportunidade');
            toast.success(isEditing ? 'Oportunidade atualizada!' : 'Oportunidade criada com sucesso!');
            setIsDealModalOpen(false);
            setDealToEdit(null);
            if (selectedPipelineId) fetchBoard(selectedPipelineId);
        } catch (err) {
            console.error('Erro ao salvar deal:', err);
            toast.error(err.message || 'Não foi possível salvar a oportunidade.');
        }
    };

    const handleDeleteDeal = async (dealId) => {
        try {
            await apiRequestJson(`/api/crm/deals/${dealId}`, 'DELETE', getAuthHeaders(), undefined, 'Falha ao excluir deal');
            toast.success('Oportunidade removida.');
            setDeleteModal({ isOpen: false, type: null, id: null, title: '', message: '' });
            if (selectedPipelineId) fetchBoard(selectedPipelineId);
        } catch (err) {
            console.error('Erro ao excluir deal:', err);
            toast.error('Erro ao excluir oportunidade.');
        }
    };

    const handleSaveStage = async (payload, stageId = null) => {
        try {
            const isEditing = Boolean(stageId);
            const path = isEditing ? `/api/crm/stages/${stageId}` : '/api/crm/stages';
            await apiRequestJson(path, isEditing ? 'PUT' : 'POST', getAuthHeaders(), payload, 'Falha ao salvar coluna');
            toast.success(isEditing ? 'Coluna atualizada!' : 'Nova coluna criada com sucesso!');
            setIsStageModalOpen(false);
            setStageToEdit(null);
            if (selectedPipelineId) fetchBoard(selectedPipelineId);
        } catch (err) {
            console.error('Erro ao salvar coluna:', err);
            toast.error(err.message || 'Não foi possível salvar a coluna.');
        }
    };

    const handleDeleteStage = async (stageId) => {
        try {
            await apiRequestJson(`/api/crm/stages/${stageId}`, 'DELETE', getAuthHeaders(), undefined, 'Falha ao excluir coluna');
            toast.success('Coluna excluída com sucesso.');
            setDeleteModal({ isOpen: false, type: null, id: null, title: '', message: '' });
            setIsStageModalOpen(false);
            setStageToEdit(null);
            if (selectedPipelineId) fetchBoard(selectedPipelineId);
        } catch (err) {
            console.error('Erro ao excluir coluna:', err);
            toast.error('Erro ao excluir coluna.');
        }
    };

    const handleOpenChat = (phone, contactName = '') => {
        if (!phone) return;
        localStorage.setItem('crm_target_chat_phone', phone);
        if (contactName) {
            localStorage.setItem('crm_target_chat_name', contactName);
        }
        if (onViewChange) {
            onViewChange('chat_conversations');
        } else {
            window.dispatchEvent(new CustomEvent('navigate-view', { detail: 'chat_conversations' }));
        }
    };

    const filteredStages = useMemo(() => {
        // A busca por texto já vem filtrada do servidor; aqui só os filtros rápidos locais
        return filterKanbanStages(boardData, '', filterWindowOpenOnly, filterUnreadOnly, null, filterProduct, products);
    }, [boardData, filterWindowOpenOnly, filterUnreadOnly, filterProduct, products]);

    return {
        pipelines,
        selectedPipelineId,
        setSelectedPipelineId,
        boardData,
        setBoardData,
        filteredStages,
        isLoading,
        isBoardLoading,
        isSyncing,
        searchTerm,
        setSearchTerm,
        sortBy,
        setSortBy,
        listQuery,
        filterWindowOpenOnly,
        setFilterWindowOpenOnly,
        filterUnreadOnly,
        setFilterUnreadOnly,
        filterProduct,
        setFilterProduct,
        isPipelineModalOpen,
        setIsPipelineModalOpen,
        pipelineToEdit,
        setPipelineToEdit,
        isDealModalOpen,
        setIsDealModalOpen,
        dealToEdit,
        setDealToEdit,
        initialStageForNewDeal,
        setInitialStageForNewDeal,
        isStageModalOpen,
        setIsStageModalOpen,
        stageToEdit,
        setStageToEdit,
        deleteModal,
        setDeleteModal,
        lostReasonModal,
        setLostReasonModal,
        handleConfirmLostReason,
        handleMoveDeal,
        handleSyncHistory,
        handleSavePipeline,
        handleDeletePipeline,
        handleSaveDeal,
        handleDeleteDeal,
        handleSaveStage,
        handleDeleteStage,
        handleOpenChat,
        fetchBoard
    };
}
