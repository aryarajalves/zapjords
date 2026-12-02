import React, { useState } from 'react';
import { useEmailHistory } from './useEmailHistory';
import EmailHistoryHeader from './EmailHistoryHeader';
import EmailHistoryFilters from './EmailHistoryFilters';
import EmailHistoryTable, { StatusBadge, formatDate } from './EmailHistoryTable';
import DeleteDispatchModal from './DeleteDispatchModal';
import EmailDispatchContactsModal from './EmailDispatchContactsModal';
import EmailDispatchAnalyticsModal from '../components/EmailDispatchAnalyticsModal';

export {
  useEmailHistory,
  EmailHistoryHeader,
  EmailHistoryFilters,
  EmailHistoryTable,
  DeleteDispatchModal,
  EmailDispatchContactsModal,
  EmailDispatchAnalyticsModal,
  StatusBadge,
  formatDate
};

export default function EmailHistoryTab() {
  const [viewingContactsDispatch, setViewingContactsDispatch] = useState(null);
  const [viewingAnalyticsDispatch, setViewingAnalyticsDispatch] = useState(null);

  const {
    history,
    total,
    totalUnfiltered,
    loading,
    fetchHistory,
    pageSize,
    setPageSize,
    currentPage,
    setCurrentPage,
    deleteTarget,
    setDeleteTarget,
    deleting,
    handleDeleteDispatch,
    filterSearch,
    setFilterSearch,
    filterStatus,
    setFilterStatus,
    filterDateFrom,
    setFilterDateFrom,
    filterDateTo,
    setFilterDateTo,
    filteredHistory,
    hasFilters,
    clearFilters,
    totalPages,
    startIndex,
    endIndex,
    currentHistory
  } = useEmailHistory();

  return (
    <div className="space-y-5">
      <EmailHistoryHeader
        pageSize={pageSize}
        setPageSize={setPageSize}
        setCurrentPage={setCurrentPage}
        fetchHistory={fetchHistory}
        loading={loading}
      />

      <EmailHistoryFilters
        filterSearch={filterSearch}
        setFilterSearch={setFilterSearch}
        filterStatus={filterStatus}
        setFilterStatus={setFilterStatus}
        filterDateFrom={filterDateFrom}
        setFilterDateFrom={setFilterDateFrom}
        filterDateTo={filterDateTo}
        setFilterDateTo={setFilterDateTo}
        hasFilters={hasFilters}
        clearFilters={clearFilters}
        filteredCount={total}
        totalCount={totalUnfiltered}
      />

      <EmailHistoryTable
        loading={loading}
        history={history}
        filteredHistory={filteredHistory}
        currentHistory={currentHistory}
        clearFilters={clearFilters}
        setDeleteTarget={setDeleteTarget}
        onViewContacts={setViewingContactsDispatch}
        onViewAnalytics={setViewingAnalyticsDispatch}
        currentPage={currentPage}
        setCurrentPage={setCurrentPage}
        totalPages={totalPages}
        startIndex={startIndex}
        endIndex={endIndex}
        total={total}
        totalUnfiltered={totalUnfiltered}
      />

      <DeleteDispatchModal
        deleteTarget={deleteTarget}
        setDeleteTarget={setDeleteTarget}
        deleting={deleting}
        handleDeleteDispatch={handleDeleteDispatch}
      />

      <EmailDispatchContactsModal
        dispatch={viewingContactsDispatch}
        onClose={() => setViewingContactsDispatch(null)}
      />

      <EmailDispatchAnalyticsModal
        dispatch={viewingAnalyticsDispatch}
        onClose={() => setViewingAnalyticsDispatch(null)}
      />
    </div>
  );
}
