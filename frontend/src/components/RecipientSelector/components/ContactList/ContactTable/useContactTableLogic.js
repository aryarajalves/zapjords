import { useState, useMemo, useEffect, useCallback } from 'react';
import { toast } from 'react-hot-toast';
import { useTableDragScroll } from '../../../hooks/useTableDragScroll';
import { useContactTagsLookup } from '../../../hooks/useContactTagsLookup';
import { useWhatsappNamesLookup } from '../../../hooks/useWhatsappNamesLookup';
import { isVariableEmpty, isVariableNumeric, isNotRealName, matchesVarFilterMode } from '../VariableActionModal';
import { contactHasMetaIssue } from '../../../../../utils/metaTemplateRules';

export function useContactTableLogic({
    displayedContacts = [],
    filteredContacts = [],
    activeVarColumns = [],
    removeContact,
    setDisplayLimit,
    setVariableFilters,
    setContacts
}) {
    // 1. Estados de Paginação
    const [currentPage, setCurrentPage] = useState(1);
    const [itemsPerPage, setItemsPerPage] = useState(50);

    // 2. Estados de Seleção em Lote e Remoção
    const [selectedPhones, setSelectedPhones] = useState([]);
    const [showBulkDeleteModal, setShowBulkDeleteModal] = useState(false);

    // 3. Estados de Filtro de Variáveis e Modal de Ações
    const [varContentFilters, setVarContentFilters] = useState({});
    const [quickVarFilter, setQuickVarFilter] = useState('all');
    const [activeVarModal, setActiveVarModal] = useState({ isOpen: false, varKey: '', varLabel: '' });
    // Linha com variável em edição: fica fixa na lista até o blur/Enter (filtro só reavalia depois)
    const [editingPhone, setEditingPhone] = useState(null);

    // 4. Arraste com o Botão Esquerdo do Mouse (Drag-to-Scroll)
    const { isDragging, dragProps } = useTableDragScroll();

    // Determinar a lista base de contatos (usar a lista filtrada completa se disponível)
    const baseContacts = useMemo(() => {
        if (filteredContacts && filteredContacts.length > 0) return filteredContacts;
        return displayedContacts;
    }, [filteredContacts, displayedContacts]);

    // Consulta do nome do WhatsApp (lista inteira, para filtros e contagens)
    const {
        showWaNames,
        isLoadingWaNames,
        waNamesMap,
        toggleShowWaNames
    } = useWhatsappNamesLookup({ contacts: baseContacts });

    const isMissingWaName = useCallback((c) => {
        const info = waNamesMap[c.phone];
        return Boolean(info) && info.status !== 'found';
    }, [waNamesMap]);

    // Estatísticas para os filtros rápidos de variáveis na toolbar
    const quickFilterStats = useMemo(() => {
        let empty = 0;
        let numeric = 0;
        let not_real_name = 0;
        const cols = activeVarColumns || [];

        if (cols.length > 0) {
            baseContacts.forEach(c => {
                const vals = cols.map(v => c.vars?.[v.key]);
                if (vals.some(isVariableEmpty)) empty++;
                if (vals.some(isVariableNumeric)) numeric++;
                if (vals.some(isNotRealName)) not_real_name++;
            });
        }

        const no_wa_name = baseContacts.filter(isMissingWaName).length;
        const meta_invalid = cols.length > 0 ? baseContacts.filter(c => contactHasMetaIssue(c, cols)).length : 0;
        return { empty, numeric, not_real_name, no_wa_name, meta_invalid };
    }, [baseContacts, activeVarColumns, isMissingWaName]);

    const toggleQuickVarFilter = (mode) => {
        setQuickVarFilter(prev => (prev === mode ? 'all' : mode));
        setCurrentPage(1);
    };

    // Filtrar contatos pelo conteúdo de variáveis (toolbar rápida + modal por coluna)
    const contactsAfterVarFilters = useMemo(() => {
        let result = baseContacts;
        const isEditing = (c) => editingPhone !== null && c.phone === editingPhone;

        if (quickVarFilter === 'no_wa_name') {
            result = result.filter(c => isEditing(c) || isMissingWaName(c));
        } else if (quickVarFilter === 'meta_invalid') {
            result = result.filter(c => isEditing(c) || contactHasMetaIssue(c, activeVarColumns));
        } else if (quickVarFilter !== 'all' && activeVarColumns.length > 0) {
            result = result.filter(c =>
                isEditing(c) || activeVarColumns.some(v => matchesVarFilterMode(c.vars?.[v.key], quickVarFilter))
            );
        }

        const activeFilters = Object.entries(varContentFilters).filter(([_, mode]) => mode && mode !== 'all');
        if (activeFilters.length === 0) return result;

        return result.filter(c =>
            isEditing(c) || activeFilters.every(([varKey, mode]) => matchesVarFilterMode(c.vars?.[varKey], mode))
        );
    }, [baseContacts, varContentFilters, quickVarFilter, activeVarColumns, isMissingWaName, editingPhone]);

    // 5. Consulta de Etiquetas da Aba Contatos
    const {
        showContactTags,
        isLoadingTags,
        contactsTagsMap,
        toggleShowContactTags
    } = useContactTagsLookup({ contacts: contactsAfterVarFilters });

    const totalItems = contactsAfterVarFilters.length;
    const totalPages = Math.max(1, Math.ceil(totalItems / itemsPerPage));

    // Garantir que a página atual seja válida caso os filtros ou limite mudem
    useEffect(() => {
        if (currentPage > totalPages) {
            setCurrentPage(1);
        }
    }, [totalPages, currentPage]);

    // Reseta a página para 1 quando o limite de itens por página muda
    const handleItemsPerPageChange = (e) => {
        const newLimit = Number(e.target.value);
        setItemsPerPage(newLimit);
        setCurrentPage(1);
        if (setDisplayLimit) {
            setDisplayLimit(newLimit);
        }
    };

    // Calcular os contatos visíveis na página atual
    const pageContacts = useMemo(() => {
        const start = (currentPage - 1) * itemsPerPage;
        return contactsAfterVarFilters.slice(start, start + itemsPerPage);
    }, [contactsAfterVarFilters, currentPage, itemsPerPage]);

    // Handlers de Seleção em Lote
    const isAllPageSelected = useMemo(() => {
        if (pageContacts.length === 0) return false;
        return pageContacts.every(c => selectedPhones.includes(c.phone));
    }, [pageContacts, selectedPhones]);

    const handleToggleSelectPage = (checked) => {
        if (checked) {
            const pagePhones = pageContacts.map(c => c.phone);
            setSelectedPhones(prev => Array.from(new Set([...prev, ...pagePhones])));
        } else {
            const pagePhonesSet = new Set(pageContacts.map(c => c.phone));
            setSelectedPhones(prev => prev.filter(phone => !pagePhonesSet.has(phone)));
        }
    };

    const handleToggleSelectPhone = (phone) => {
        setSelectedPhones(prev => prev.includes(phone) ? prev.filter(p => p !== phone) : [...prev, phone]);
    };

    const handleSelectAllFiltered = () => {
        if (selectedPhones.length === totalItems) {
            setSelectedPhones([]);
        } else {
            const allPhones = contactsAfterVarFilters.map(c => c.phone);
            setSelectedPhones(allPhones);
        }
    };

    const handleConfirmBulkDelete = () => {
        if (selectedPhones.length === 0) return;
        const count = selectedPhones.length;
        const selectedSet = new Set(selectedPhones);

        if (setContacts) {
            setContacts(prev => prev.filter(c => !selectedSet.has(c.phone)));
        } else if (removeContact) {
            selectedPhones.forEach(phone => removeContact(phone));
        }

        setSelectedPhones([]);
        setShowBulkDeleteModal(false);
        toast.success(`${count} contato${count > 1 ? 's' : ''} removido${count > 1 ? 's' : ''} da lista com sucesso!`);
    };

    const handleCopyPhone = (phone) => {
        if (navigator?.clipboard?.writeText) {
            navigator.clipboard.writeText(phone);
            toast.success(`Número ${phone} copiado!`, { id: `copy-${phone}`, duration: 2000 });
        }
    };

    const handleVarChange = (phone, varKey, value) => {
        if (!setContacts) return;
        setContacts(prev => prev.map(c => {
            if (c.phone === phone) {
                const newVars = { ...c.vars, [varKey]: value };
                return { ...c, vars: newVars };
            }
            return c;
        }));
    };

    const handleVarEditStart = (phone) => setEditingPhone(phone);
    const handleVarEditEnd = () => setEditingPhone(null);

    const toggleVarFilter = (varKey) => {
        if (!setVariableFilters) return;
        setVariableFilters(prev => {
            const current = prev[varKey] || 'full';
            const next = current === 'full' ? 'first_name' : 'full';
            return { ...prev, [varKey]: next };
        });
    };

    const handleSetVarContentFilter = (varKey, filterMode) => {
        setVarContentFilters(prev => ({
            ...prev,
            [varKey]: filterMode
        }));
        setCurrentPage(1);
    };

    const startIndex = (currentPage - 1) * itemsPerPage;
    const endIndex = Math.min(startIndex + itemsPerPage, totalItems);

    return {
        currentPage,
        setCurrentPage,
        itemsPerPage,
        setItemsPerPage,
        selectedPhones,
        setSelectedPhones,
        showBulkDeleteModal,
        setShowBulkDeleteModal,
        varContentFilters,
        setVarContentFilters,
        quickVarFilter,
        toggleQuickVarFilter,
        quickFilterStats,
        activeVarModal,
        setActiveVarModal,
        isDragging,
        dragProps,
        baseContacts,
        contactsAfterVarFilters,
        showContactTags,
        isLoadingTags,
        contactsTagsMap,
        toggleShowContactTags,
        showWaNames,
        isLoadingWaNames,
        waNamesMap,
        toggleShowWaNames,
        totalItems,
        totalPages,
        pageContacts,
        isAllPageSelected,
        startIndex,
        endIndex,
        handleItemsPerPageChange,
        handleToggleSelectPage,
        handleToggleSelectPhone,
        handleSelectAllFiltered,
        handleConfirmBulkDelete,
        handleCopyPhone,
        handleVarChange,
        handleVarEditStart,
        handleVarEditEnd,
        toggleVarFilter,
        handleSetVarContentFilter
    };
}
