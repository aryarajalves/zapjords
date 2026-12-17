import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { FiMaximize2, FiMinimize2 } from 'react-icons/fi';
import ContactTableRow from './ContactTableRow';
import ContactTablePagination from './ContactTablePagination';
import ContactBulkDeleteModal from './ContactBulkDeleteModal';
import VariableActionModal from './VariableActionModal';
import { isPhoneExcluded } from '../../../../utils/phoneFilters';
import {
    ContactBulkActionBar,
    ContactTableToolbar,
    ContactTableHeader,
    useContactTableLogic
} from './ContactTable/index';

const ContactTable = ({
    displayedContacts = [],
    filteredContacts = [],
    activeVarColumns = [],
    showValidation,
    removeContact,
    unblockContact,
    displayLimit,
    setDisplayLimit,
    filteredContactsCount = 0,
    variableFilters = {},
    setVariableFilters,
    exclusionList = [],
    setContacts,
    filterExcludedOnly = false,
    setFilterExcludedOnly,
    excludedCount = 0
}) => {
    const {
        currentPage,
        setCurrentPage,
        itemsPerPage,
        selectedPhones,
        setSelectedPhones,
        showBulkDeleteModal,
        setShowBulkDeleteModal,
        varContentFilters,
        quickVarFilter,
        toggleQuickVarFilter,
        quickFilterStats,
        activeVarModal,
        setActiveVarModal,
        isDragging,
        dragProps,
        baseContacts,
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
    } = useContactTableLogic({
        displayedContacts,
        filteredContacts,
        activeVarColumns,
        removeContact,
        setDisplayLimit,
        setVariableFilters,
        setContacts
    });

    // Modo expandido: tabela em tela cheia, com todas as colunas visíveis
    const [isExpanded, setIsExpanded] = useState(false);
    // Número aguardando confirmação de remoção individual (lixeira da linha)
    const [pendingRemovePhone, setPendingRemovePhone] = useState(null);
    const handleConfirmSingleRemove = () => {
        if (pendingRemovePhone && removeContact) removeContact(pendingRemovePhone);
        setPendingRemovePhone(null);
    };
    useEffect(() => {
        if (!isExpanded) return undefined;
        const onKey = (e) => { if (e.key === 'Escape') setIsExpanded(false); };
        window.addEventListener('keydown', onKey);
        const prevOverflow = document.body.style.overflow;
        document.body.style.overflow = 'hidden';
        return () => {
            window.removeEventListener('keydown', onKey);
            document.body.style.overflow = prevOverflow;
        };
    }, [isExpanded]);

    const table = (
        <div className={`bg-slate-900/60 rounded-[2rem] border border-white/10 overflow-hidden shadow-2xl flex flex-col ${isExpanded ? 'h-full w-full bg-slate-900' : ''}`}>
            <div className="flex justify-end px-6 pt-3 -mb-1">
                <button
                    type="button"
                    onClick={() => setIsExpanded(prev => !prev)}
                    className="px-3 py-1.5 rounded-xl text-[10px] font-black uppercase tracking-wider border border-white/10 bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white transition-all flex items-center gap-1.5 cursor-pointer active:scale-95"
                    title={isExpanded ? 'Voltar ao tamanho normal (Esc)' : 'Abrir a tabela em tela cheia, com todas as colunas visíveis'}
                >
                    {isExpanded ? <FiMinimize2 size={12} /> : <FiMaximize2 size={12} />}
                    <span>{isExpanded ? 'Recolher tabela' : 'Expandir tabela'}</span>
                </button>
            </div>

            {/* Barra de Ações em Lote quando houver itens selecionados */}
            <ContactBulkActionBar
                selectedPhonesCount={selectedPhones.length}
                totalItems={totalItems}
                onSelectAllFiltered={handleSelectAllFiltered}
                onClearSelection={() => setSelectedPhones([])}
                onOpenBulkDeleteModal={() => setShowBulkDeleteModal(true)}
            />

            {/* Barra de Ferramentas: Navegação e Opção de Etiquetas da Aba Contatos */}
            <ContactTableToolbar
                excludedCount={excludedCount}
                filterExcludedOnly={filterExcludedOnly}
                setFilterExcludedOnly={setFilterExcludedOnly}
                showContactTags={showContactTags}
                isLoadingTags={isLoadingTags}
                toggleShowContactTags={toggleShowContactTags}
                hasVariables={activeVarColumns.length > 0}
                quickVarFilter={quickVarFilter}
                toggleQuickVarFilter={toggleQuickVarFilter}
                quickFilterStats={quickFilterStats}
                showWaNames={showWaNames}
                isLoadingWaNames={isLoadingWaNames}
                toggleShowWaNames={toggleShowWaNames}
            />

            {/* Tabela de Contatos */}
            <div 
                ref={dragProps.ref}
                onMouseDown={dragProps.onMouseDown}
                className={`${isExpanded ? 'flex-1 min-h-0' : 'max-h-[450px]'} overflow-auto premium-scrollbar ${
                    isDragging ? 'cursor-grabbing select-none' : 'cursor-grab'
                }`}
                title="Segure o botão esquerdo do mouse para rolar na horizontal e vertical"
            >
                <table className="w-full text-left border-collapse">
                    <ContactTableHeader
                        isAllPageSelected={isAllPageSelected}
                        onToggleSelectPage={handleToggleSelectPage}
                        activeVarColumns={activeVarColumns}
                        variableFilters={variableFilters}
                        varContentFilters={varContentFilters}
                        showValidation={showValidation}
                        showContactTags={showContactTags}
                        showWaNames={showWaNames}
                        onOpenVarModal={setActiveVarModal}
                        onToggleVarFilter={toggleVarFilter}
                        onSetVarContentFilter={handleSetVarContentFilter}
                    />

                    <tbody className="divide-y divide-white/5">
                        {pageContacts.length === 0 ? (
                            <tr>
                                <td colSpan={3 + activeVarColumns.length + (showValidation ? 1 : 0) + (showContactTags ? 1 : 0) + (showWaNames ? 1 : 0)} className="px-8 py-12 text-center text-slate-500 italic text-xs">
                                    Nenhum contato encontrado nesta página.
                                </td>
                            </tr>
                        ) : (
                            pageContacts.map((c, i) => {
                                const globalIndex = startIndex + i + 1;
                                const isExcluded = isPhoneExcluded(c.phone, exclusionList);
                                const isSelected = selectedPhones.includes(c.phone);

                                return (
                                    <ContactTableRow
                                        key={c.phone}
                                        contact={c}
                                        globalIndex={globalIndex}
                                        isSelected={isSelected}
                                        isExcluded={isExcluded}
                                        showValidation={showValidation}
                                        showContactTags={showContactTags}
                                        showWaNames={showWaNames}
                                        waNameInfo={waNamesMap[c.phone]}
                                        isLoadingWaNames={isLoadingWaNames}
                                        activeVarColumns={activeVarColumns}
                                        variableFilters={variableFilters}
                                        contactsTagsMap={contactsTagsMap}
                                        isLoadingTags={isLoadingTags}
                                        onToggleSelect={handleToggleSelectPhone}
                                        onCopyPhone={handleCopyPhone}
                                        onVarChange={handleVarChange}
                                        onVarEditStart={handleVarEditStart}
                                        onVarEditEnd={handleVarEditEnd}
                                        onUnblock={unblockContact}
                                        onRemove={setPendingRemovePhone}
                                    />
                                );
                            })
                        )}
                    </tbody>
                </table>
            </div>

            {/* Rodapé de Paginação Otimizado */}
            <ContactTablePagination
                itemsPerPage={itemsPerPage}
                handleItemsPerPageChange={handleItemsPerPageChange}
                totalItems={totalItems}
                startIndex={startIndex}
                endIndex={endIndex}
                currentPage={currentPage}
                totalPages={totalPages}
                setCurrentPage={setCurrentPage}
            />

            {/* Modal de Confirmação para Exclusão em Lote */}
            <ContactBulkDeleteModal
                isOpen={showBulkDeleteModal}
                selectedCount={selectedPhones.length}
                onClose={() => setShowBulkDeleteModal(false)}
                onConfirm={handleConfirmBulkDelete}
            />

            {/* Confirmação de remoção individual */}
            <ContactBulkDeleteModal
                isOpen={Boolean(pendingRemovePhone)}
                singlePhone={pendingRemovePhone}
                onClose={() => setPendingRemovePhone(null)}
                onConfirm={handleConfirmSingleRemove}
            />

            {/* Modal de Ações e Filtros de Conteúdo da Variável */}
            <VariableActionModal
                isOpen={activeVarModal.isOpen}
                onClose={() => setActiveVarModal({ isOpen: false, varKey: '', varLabel: '' })}
                varKey={activeVarModal.varKey}
                varLabel={activeVarModal.varLabel}
                contacts={baseContacts}
                setContacts={setContacts}
                currentFilter={varContentFilters[activeVarModal.varKey] || 'all'}
                onSetFilter={(filterMode) => handleSetVarContentFilter(activeVarModal.varKey, filterMode)}
                waNamesMap={waNamesMap}
            />
        </div>
    );

    if (!isExpanded) return table;

    // Portal no body: escapa de ancestrais com transform/backdrop-filter que prendem o position: fixed
    return createPortal(
        <div className="fixed inset-0 z-[9999] bg-[#020617] p-4 md:p-8 flex flex-col">
            {table}
        </div>,
        document.body
    );
};

export default ContactTable;
