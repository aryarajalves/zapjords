import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { FiZap } from 'react-icons/fi';
import {
  FiltersBar,
  BulkActionsBar,
  DispatchModalHeader,
  DispatchStatsBar,
  DispatchTable,
  DispatchPagination,
  DispatchModalFooter,
  BlockContactConfirmModal,
  EmailPreviewModal
} from './components';

const DispatchHistoryModal = ({
  isOpen,
  onClose,
  integration,
  dispatchHistory,
  loadingDispatchHistory,
  dispatchSearch,
  setDispatchSearch,
  dispatchEventFilter,
  setDispatchEventFilter,
  dispatchTypeFilter,
  setDispatchTypeFilter,
  dispatchChannelFilter = '',
  setDispatchChannelFilter = () => {},
  dispatchStatusFilter,
  setDispatchStatusFilter,
  dispatchStartDate,
  setDispatchStartDate,
  dispatchEndDate,
  setDispatchEndDate,
  dispatchPage,
  setDispatchPage,
  dispatchLimit,
  setDispatchLimit,
  dispatchTotal,
  selectedDispatchIds,
  setSelectedDispatchIds,
  handleSelectAllDispatches,
  handleToggleSelectDispatch,
  handleBulkDispatchPlay,
  handleBulkDispatchDelete,
  handlePlayDispatch,
  handleCancelDispatch,
  handleBackfillCosts,
  isBackfillingCosts,
  isBulkPlayingDispatches,
  isPlaying,
  isCancelling,
  setSelectedDispatch,
  setIsPipelineModalOpen,
  fetchDispatches,
  setConfirmDeleteDispatch,
  fetchChildren,
  dispatchStats,
  dispatchTemplateFilter,
  setDispatchTemplateFilter,
  distinctTemplates,
  onNavigateToChat,
  handleBlockDispatchContact,
  handleUnblockDispatchContact,
  isBlocking,
  handleBulkBlockDispatchContacts,
  isBulkBlocking
}) => {
  const [blockConfirmModal, setBlockConfirmModal] = useState({
    isOpen: false,
    mode: 'block', // 'block' | 'unblock' | 'bulk_block'
    item: null,
    count: 0
  });
  const [emailPreviewItem, setEmailPreviewItem] = useState(null);

  useEffect(() => {
    if (isOpen && integration?.id) {
      fetchDispatches(
        integration.id,
        dispatchPage,
        dispatchLimit,
        dispatchSearch,
        dispatchEventFilter,
        dispatchStartDate,
        dispatchEndDate,
        dispatchTypeFilter,
        dispatchTemplateFilter,
        dispatchStatusFilter,
        false,
        dispatchChannelFilter
      );
    }
  }, [
    isOpen,
    integration?.id,
    dispatchPage,
    dispatchLimit,
    dispatchSearch,
    dispatchEventFilter,
    dispatchStartDate,
    dispatchEndDate,
    dispatchTypeFilter,
    dispatchTemplateFilter,
    dispatchStatusFilter,
    dispatchChannelFilter,
    fetchDispatches
  ]);

  if (!isOpen || !integration) return null;

  const totalPages = Math.ceil(dispatchTotal / (dispatchLimit || 20)) || 1;
  const hasHistory = Array.isArray(dispatchHistory) && dispatchHistory.length > 0;

  const handleOpenBlockModal = (item) => {
    setBlockConfirmModal({ isOpen: true, mode: 'block', item, count: 1 });
  };

  const handleOpenUnblockModal = (item) => {
    setBlockConfirmModal({ isOpen: true, mode: 'unblock', item, count: 1 });
  };

  const handleOpenBulkBlockModal = (count) => {
    setBlockConfirmModal({ isOpen: true, mode: 'bulk_block', item: null, count });
  };

  const handleConfirmBlockAction = async () => {
    if (blockConfirmModal.mode === 'block' && blockConfirmModal.item) {
      await handleBlockDispatchContact(blockConfirmModal.item);
    } else if (blockConfirmModal.mode === 'unblock' && blockConfirmModal.item) {
      await handleUnblockDispatchContact(blockConfirmModal.item);
    } else if (blockConfirmModal.mode === 'bulk_block') {
      await handleBulkBlockDispatchContacts();
    }
    setBlockConfirmModal(prev => ({ ...prev, isOpen: false }));
  };

  const handleRefresh = () => {
    fetchDispatches(
      integration.id,
      dispatchPage,
      dispatchLimit,
      dispatchSearch,
      dispatchEventFilter,
      dispatchStartDate,
      dispatchEndDate,
      dispatchTypeFilter,
      dispatchTemplateFilter,
      dispatchStatusFilter,
      false,
      dispatchChannelFilter
    );
  };

  return createPortal(
    <div className="fixed inset-0 z-[10000] flex items-center justify-center p-2 sm:p-4 bg-black/60 backdrop-blur-sm animate-in fade-in duration-300">
      <div className="bg-[#1e293b] border border-white/5 rounded-2xl w-full max-w-[96vw] 2xl:max-w-[1440px] h-full max-h-[95vh] flex flex-col shadow-[0_0_100px_rgba(30,58,138,0.2)] overflow-hidden animate-in zoom-in-95 duration-300">
        
        {/* Header */}
        <DispatchModalHeader integrationName={integration.name} />

        <div className="p-0 flex-1 overflow-hidden relative flex flex-col">
          {/* Stats Bar */}
          <DispatchStatsBar dispatchStats={dispatchStats} />

          {/* Filters Bar */}
          <FiltersBar
            dispatchSearch={dispatchSearch}
            setDispatchSearch={setDispatchSearch}
            dispatchHistory={dispatchHistory}
            dispatchEventFilter={dispatchEventFilter}
            setDispatchEventFilter={setDispatchEventFilter}
            setDispatchPage={setDispatchPage}
            dispatchTypeFilter={dispatchTypeFilter}
            setDispatchTypeFilter={setDispatchTypeFilter}
            dispatchChannelFilter={dispatchChannelFilter}
            setDispatchChannelFilter={setDispatchChannelFilter}
            dispatchStatusFilter={dispatchStatusFilter}
            setDispatchStatusFilter={setDispatchStatusFilter}
            dispatchStartDate={dispatchStartDate}
            setDispatchStartDate={setDispatchStartDate}
            dispatchEndDate={dispatchEndDate}
            setDispatchEndDate={setDispatchEndDate}
            fetchDispatches={fetchDispatches}
            integrationId={integration.id}
            dispatchLimit={dispatchLimit}
            dispatchTemplateFilter={dispatchTemplateFilter}
            setDispatchTemplateFilter={setDispatchTemplateFilter}
            distinctTemplates={distinctTemplates}
          />

          {loadingDispatchHistory ? (
            <div className="flex-1 flex flex-col items-center justify-center gap-4">
              <div className="w-12 h-12 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin"></div>
              <p className="text-gray-500 font-bold tracking-widest text-xs">CARREGANDO FILA...</p>
            </div>
          ) : !hasHistory ? (
            <div className="flex-1 flex flex-col items-center justify-center text-center p-12">
              <div className="p-6 bg-white/5 rounded-full mb-6">
                <FiZap size={48} className="text-gray-700" />
              </div>
              <h4 className="text-xl font-bold text-white mb-2">Nenhum disparo encontrado</h4>
              <p className="text-gray-500 max-w-md">
                Não há disparos para os filtros aplicados. Tente limpar os filtros ou selecionar outro período.
              </p>
            </div>
          ) : (
            <>
              {/* Bulk Actions Bar */}
              <BulkActionsBar
                selectedDispatchIds={selectedDispatchIds}
                handleBulkDispatchPlay={handleBulkDispatchPlay}
                isBulkPlayingDispatches={isBulkPlayingDispatches}
                setConfirmDeleteDispatch={setConfirmDeleteDispatch}
                setSelectedDispatchIds={setSelectedDispatchIds}
                handleBulkBlockDispatchContacts={handleBulkBlockDispatchContacts}
                isBulkBlocking={isBulkBlocking}
                onOpenBulkBlockModal={handleOpenBulkBlockModal}
              />

              {/* Table List */}
              <div className="flex-1 min-h-[260px] overflow-auto px-5 pb-4 custom-scrollbar">
                <div className="pt-1">
                  <DispatchTable
                    dispatchHistory={dispatchHistory}
                    selectedDispatchIds={selectedDispatchIds}
                    handleSelectAllDispatches={handleSelectAllDispatches}
                    handleToggleSelectDispatch={handleToggleSelectDispatch}
                    setSelectedDispatch={setSelectedDispatch}
                    setIsPipelineModalOpen={setIsPipelineModalOpen}
                    handlePlayDispatch={handlePlayDispatch}
                    isPlaying={isPlaying}
                    setConfirmDeleteDispatch={setConfirmDeleteDispatch}
                    isCancelling={isCancelling}
                    fetchChildren={fetchChildren}
                    onNavigateToChat={onNavigateToChat}
                    handleBlockDispatchContact={handleBlockDispatchContact}
                    handleUnblockDispatchContact={handleUnblockDispatchContact}
                    onOpenBlockModal={handleOpenBlockModal}
                    onOpenUnblockModal={handleOpenUnblockModal}
                    onOpenEmailPreview={setEmailPreviewItem}
                    isBlocking={isBlocking}
                  />

                  {/* Pagination Controls */}
                  <DispatchPagination
                    dispatchLimit={dispatchLimit}
                    setDispatchLimit={setDispatchLimit}
                    dispatchPage={dispatchPage}
                    setDispatchPage={setDispatchPage}
                    dispatchTotal={dispatchTotal}
                    totalPages={totalPages}
                  />
                </div>
              </div>
            </>
          )}
        </div>

        {/* Footer */}
        <DispatchModalFooter onRefresh={handleRefresh} onClose={onClose} />

        {/* Modal de Confirmação de Bloqueio/Desbloqueio */}
        <BlockContactConfirmModal
          isOpen={blockConfirmModal.isOpen}
          onClose={() => setBlockConfirmModal(prev => ({ ...prev, isOpen: false }))}
          onConfirm={handleConfirmBlockAction}
          mode={blockConfirmModal.mode}
          item={blockConfirmModal.item}
          count={blockConfirmModal.count}
          isLoading={
            blockConfirmModal.mode === 'bulk_block'
              ? isBulkBlocking
              : (blockConfirmModal.item ? isBlocking[blockConfirmModal.item.id] : false)
          }
        />

        {/* Modal de Prévia de E-mail Disparado */}
        <EmailPreviewModal
          isOpen={Boolean(emailPreviewItem)}
          onClose={() => setEmailPreviewItem(null)}
          item={emailPreviewItem}
        />

      </div>
    </div>,
    document.body
  );
};

export default DispatchHistoryModal;
