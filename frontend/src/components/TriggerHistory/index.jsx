import React, { useState } from 'react';
import ConfirmModal from '../ConfirmModal';
import { useTriggerHistory } from './hooks/useTriggerHistory';
import TriggerFilters, { Pagination } from './components/TriggerFilters';
import TriggerTable from './components/TriggerTable';
import AutomationPipelineModal from './components/AutomationPipelineModal';
import ContactsModal from './components/ContactsModal';
import EditParamsModal from './components/EditParamsModal';
import ErrorReportModal from './components/ErrorReportModal';
import ChildrenFunnelsModal from './components/ChildrenFunnelsModal';
import BulkSummaryBar from './components/BulkSummaryBar';
import ManualInteractionModal from './components/ManualInteractionModal';
import TriggerButtonActionsModal from './components/TriggerButtonActionsModal';

import ErrorBoundary from '../ErrorBoundary';

const TriggerHistoryOrchestrator = ({ refreshKey, onNavigateToBulk, onNavigateToFunnels, onNavigateToChat, triggerType: initialTriggerTypeProp = 'bulk' }) => {
    const {
        user, activeClient, triggers, loading, monitoringTrigger, setMonitoringTrigger,
        modalConfig, setModalConfig, contactsModal, setContactsModal, contactsFilter, setContactsFilter,
        contactsTypeFilter, setContactsTypeFilter, contactsErrorFilter, setContactsErrorFilter, loadingContacts, editParamsModal, setEditParamsModal,
        errorModal, setErrorModal, childrenModal, setChildrenModal, selectedIds, setSelectedIds,
        filterName, setFilterName, dateRange, setDateRange, filterStatus, setFilterStatus,
        triggerType: currentTriggerType, setTriggerType, customStart, setCustomStart, customEnd, setCustomEnd,
        itemsPerPage, setItemsPerPage, page, setPage, totalPages, totalItems, fetchHistory,
        handleDelete, handleCancel, handleAction, handleBulkDeleteAction, handleStartNow,
        handleRetry, handleSyncStats, handleTogglePin, fetchErrors, fetchChildren, handleViewPipeline, handleSelectAll, handleSelectOne,
        handleViewContacts, handleEditParams,
        showOnlyPinned, setShowOnlyPinned,
        showOnlyAbTest, setShowOnlyAbTest,
        showOnlyTemplateAborted, setShowOnlyTemplateAborted,
        selectedFolderId, setSelectedFolderId,
        folders, loadingFolders, createFolder, updateFolder, deleteFolder,
        moveTriggerToFolder, bulkMoveToFolder,
        contactsPage, setContactsPage, contactsPerPage, setContactsPerPage, contactsTotal,
        contactsSearchPhone, setContactsSearchPhone,
        contactsFilterDdi, setContactsFilterDdi,
        contactsFilterDdd, setContactsFilterDdd,
        contactsDdiOptions, contactsDddOptions,
        contactsTagFilters,
        sortBy, setSortBy
    } = useTriggerHistory(refreshKey, initialTriggerTypeProp);

    const [manualInteractionTriggerId, setManualInteractionTriggerId] = useState(null);
    const [buttonActionsModalTrigger, setButtonActionsModalTrigger] = useState(null);

    const handleToggleShowOnlyPinned = () => {
        setShowOnlyPinned(v => !v);
        setPage(1);
    };

    const handleToggleShowOnlyAbTest = () => {
        setShowOnlyAbTest(v => !v);
        setPage(1);
    };

    const handleToggleShowOnlyTemplateAborted = () => {
        setShowOnlyTemplateAborted(v => !v);
        setPage(1);
    };

    const handleSelectFolder = (folderId) => {
        setSelectedFolderId(folderId);
        setPage(1);
    };

    const handleActionWrapper = () => {
        if (modalConfig.type === 'bulk_delete') {
            handleBulkDeleteAction();
        } else {
            handleAction(modalConfig);
        }
    };

    const confirmBulkDelete = () => {
        setModalConfig({
            isOpen: true,
            type: 'bulk_delete',
            id: 'bulk',
            title: 'Excluir em Massa',
            message: `Tem certeza que deseja excluir os ${selectedIds.length} registros selecionados?`,
            confirmText: 'Sim, Excluir Todos',
            isDangerous: true
        });
    };

    return (
        <div className="bg-white dark:bg-gray-800 rounded-2xl shadow-sm border border-gray-200 dark:border-gray-700 overflow-hidden mt-8 transition-colors duration-200">
            <div className="p-4 border-b border-gray-100 dark:border-gray-700 bg-gray-50/50 dark:bg-gray-900/30 flex items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                    <label className="text-xs font-bold text-gray-500 dark:text-gray-400 uppercase tracking-widest ml-2">Filtrar por:</label>
                    <div className="relative group">
                        <select
                            value={currentTriggerType}
                            onChange={(e) => setTriggerType(e.target.value)}
                            className="appearance-none pl-10 pr-10 py-2.5 bg-white dark:bg-[#111827] border border-gray-200 dark:border-white/10 rounded-xl text-sm font-bold text-gray-700 dark:text-white focus:ring-2 focus:ring-blue-500 outline-none transition-all cursor-pointer hover:border-blue-500/50 min-w-[220px]"
                        >
                            <option value="all">📋 Tudo</option>
                            <option value="single">🚀 Disparo de Funil</option>
                            <option value="bulk">📤 Disparos em Massa</option>
                            <option value="recurring">🔄 Disparos Recorrentes</option>
                            <option value="scale_test">⚡ Testes de Escala</option>
                        </select>
                        <div className="absolute left-3.5 top-1/2 -translate-y-1/2 text-blue-500 pointer-events-none">
                            {currentTriggerType === 'all' && <svg size={16} width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/></svg>}
                            {currentTriggerType === 'single' && <svg size={16} width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>}
                            {currentTriggerType === 'bulk' && <svg size={16} width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z"/></svg>}
                            {currentTriggerType === 'recurring' && <svg size={16} width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="17 1 21 5 17 9"></polyline><path d="M3 11V9a4 4 0 0 1 4-4h14"></path><polyline points="7 23 3 19 7 15"></polyline><path d="M21 13v2a4 4 0 0 1-4 4H3"></path></svg>}
                            {currentTriggerType === 'scale_test' && <svg size={16} width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon></svg>}
                        </div>
                        <div className="absolute right-3.5 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none group-hover:text-blue-500 transition-colors">
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3"><path d="M6 9l6 6 6-6"/></svg>
                        </div>
                    </div>
                </div>
            </div>

            <ConfirmModal
                isOpen={modalConfig.isOpen}
                onClose={() => setModalConfig(prev => ({ ...prev, isOpen: false }))}
                onConfirm={handleActionWrapper}
                title={modalConfig.title}
                message={modalConfig.message}
                confirmText={modalConfig.confirmText}
                isDangerous={modalConfig.isDangerous}
            />

            <EditParamsModal 
                editParamsModal={editParamsModal} 
                setEditParamsModal={setEditParamsModal} 
                activeClient={activeClient} 
                fetchHistory={fetchHistory} 
            />

            <ErrorBoundary onReset={() => setContactsModal(prev => ({ ...prev, isOpen: false }))}>
                <ContactsModal 
                    contactsModal={contactsModal} 
                    setContactsModal={setContactsModal} 
                    contactsFilter={contactsFilter} 
                    setContactsFilter={setContactsFilter}
                    contactsTypeFilter={contactsTypeFilter}
                    setContactsTypeFilter={setContactsTypeFilter}
                    contactsErrorFilter={contactsErrorFilter}
                    setContactsErrorFilter={setContactsErrorFilter}
                    loadingContacts={loadingContacts}
                    contactsPage={contactsPage}
                    setContactsPage={setContactsPage}
                    contactsPerPage={contactsPerPage}
                    setContactsPerPage={setContactsPerPage}
                    contactsTotal={contactsTotal}
                    activeClient={activeClient}
                    onRefresh={fetchHistory}
                    contactsSearchPhone={contactsSearchPhone}
                    setContactsSearchPhone={setContactsSearchPhone}
                    contactsFilterDdi={contactsFilterDdi}
                    setContactsFilterDdi={setContactsFilterDdi}
                    contactsFilterDdd={contactsFilterDdd}
                    setContactsFilterDdd={setContactsFilterDdd}
                    contactsDdiOptions={contactsDdiOptions}
                    contactsDddOptions={contactsDddOptions}
                    contactsTagFilters={contactsTagFilters}
                />
            </ErrorBoundary>

            <ErrorReportModal 
                errorModal={errorModal} 
                setErrorModal={setErrorModal} 
                fetchErrors={fetchErrors}
            />

            <ErrorBoundary onReset={() => setChildrenModal(prev => ({ ...prev, isOpen: false }))}>
                <ChildrenFunnelsModal 
                    childrenModal={childrenModal} 
                    setChildrenModal={setChildrenModal} 
                    setMonitoringTrigger={setMonitoringTrigger} 
                    fetchChildren={fetchChildren}
                />
            </ErrorBoundary>

            <TriggerFilters
                filterName={filterName} setFilterName={setFilterName}
                dateRange={dateRange} setDateRange={setDateRange}
                filterStatus={filterStatus} setFilterStatus={setFilterStatus}
                triggerType={currentTriggerType} setTriggerType={setTriggerType}
                customStart={customStart} setCustomStart={setCustomStart}
                customEnd={customEnd} setCustomEnd={setCustomEnd}
                itemsPerPage={itemsPerPage} setItemsPerPage={setItemsPerPage}
                fetchHistory={fetchHistory} onNavigateToBulk={onNavigateToBulk}
                onNavigateToFunnels={onNavigateToFunnels}
                onNavigateToChat={onNavigateToChat}
                setPage={setPage}
                showOnlyPinned={showOnlyPinned} setShowOnlyPinned={handleToggleShowOnlyPinned}
                showOnlyAbTest={showOnlyAbTest} setShowOnlyAbTest={handleToggleShowOnlyAbTest}
                showOnlyTemplateAborted={showOnlyTemplateAborted} setShowOnlyTemplateAborted={handleToggleShowOnlyTemplateAborted}
                folders={folders} loadingFolders={loadingFolders}
                selectedFolderId={selectedFolderId} onSelectFolder={handleSelectFolder}
                createFolder={createFolder} updateFolder={updateFolder} deleteFolder={deleteFolder}
                sortBy={sortBy} setSortBy={setSortBy}
            />

            <TriggerTable
                triggers={triggers} loading={loading} triggerType={currentTriggerType}
                selectedIds={selectedIds} handleSelectAll={handleSelectAll}
                handleSelectOne={handleSelectOne} handleViewContacts={handleViewContacts}
                fetchChildren={fetchChildren} fetchErrors={fetchErrors}
                handleViewPipeline={handleViewPipeline} handleEditParams={handleEditParams}
                handleStartNow={handleStartNow} handleCancel={handleCancel}
                handleRetry={handleRetry} handleDelete={handleDelete}
                handleSyncStats={handleSyncStats}
                user={user} confirmBulkDelete={confirmBulkDelete}
                onManualInteraction={(id) => setManualInteractionTriggerId(id)}
                handleTogglePin={handleTogglePin}
                showOnlyPinned={showOnlyPinned}
                folders={folders}
                moveTriggerToFolder={moveTriggerToFolder}
                onConfigureButtonActions={(trigger) => setButtonActionsModalTrigger(trigger)}
            />

            <Pagination 
                page={page} totalPages={totalPages} 
                totalItems={totalItems} setPage={setPage} 
            />

            <BulkSummaryBar
                selectedIds={selectedIds}
                setSelectedIds={setSelectedIds}
                triggers={triggers}
                folders={folders}
                bulkMoveToFolder={bulkMoveToFolder}
            />

            {monitoringTrigger && (
                <AutomationPipelineModal 
                    trigger={monitoringTrigger} 
                    onClose={() => setMonitoringTrigger(null)} 
                    onStop={handleCancel}
                    onDelete={handleDelete}
                    hideTabs={true}
                />
            )}

            <ManualInteractionModal
                isOpen={!!manualInteractionTriggerId}
                onClose={() => setManualInteractionTriggerId(null)}
                triggerId={manualInteractionTriggerId}
                onRefresh={fetchHistory}
            />

            {buttonActionsModalTrigger && (
                <TriggerButtonActionsModal
                    trigger={buttonActionsModalTrigger}
                    onClose={() => setButtonActionsModalTrigger(null)}
                    onSaved={() => {
                        fetchHistory();
                    }}
                />
            )}

        </div>
    );
};

export default TriggerHistoryOrchestrator;
