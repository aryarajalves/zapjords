import React, { useMemo, useRef, useState } from 'react';
import { FiPlus } from 'react-icons/fi';
import { getCardLiveSeconds } from './constants';
import { useTaskBoard } from './hooks/useTaskBoard';
import TaskBoardHeader from './components/TaskBoardHeader';
import TaskColumn from './components/TaskColumn';
import TaskCardModal from './components/TaskCardModal';
import ToolsModal from './components/ToolsModal';
import { ColumnModal, ConfirmDeleteModal } from './components/ColumnModal';

export default function TaskBoard() {
  const {
    columns,
    teamMembers,
    tools,
    loading,
    saving,
    filters,
    setFilters,
    nowMs,
    fetchBoard,
    createColumn,
    updateColumn,
    deleteColumn,
    createTool,
    updateTool,
    deleteTool,
    createCard,
    updateCard,
    deleteCard,
    moveCard,
    controlTimer,
    fetchComments,
    addComment,
    deleteComment,
    uploadAttachmentImage,
  } = useTaskBoard();

  const [draggedCard, setDraggedCard] = useState(null);
  const [dragOverColId, setDragOverColId] = useState(null);
  const [dragOverCardTarget, setDragOverCardTarget] = useState(null); // { columnId, cardId, position: 'before'|'after' }
  const [isPanning, setIsPanning] = useState(false);
  const boardScrollRef = useRef(null);
  const panStateRef = useRef({ active: false, startX: 0, scrollLeft: 0 });

  const [cardModalOpen, setCardModalOpen] = useState(false);
  const [editingCard, setEditingCard] = useState(null);
  const [defaultColumnId, setDefaultColumnId] = useState(null);

  const [columnModalOpen, setColumnModalOpen] = useState(false);
  const [editingColumn, setEditingColumn] = useState(null);
  const [toolsModalOpen, setToolsModalOpen] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState(null); // { type: 'card'|'column', item }

  const totals = useMemo(() => {
    let cardsCount = 0;
    let estMinutes = 0;
    let trackedSec = 0;
    for (const col of columns) {
      for (const c of col.cards || []) {
        cardsCount += 1;
        estMinutes += Number(c.estimated_minutes || 0);
        trackedSec += getCardLiveSeconds(c, nowMs);
      }
    }
    return { cardsCount, estMinutes, trackedSec };
  }, [columns, nowMs]);

  const syncedEditingCard = useMemo(() => {
    if (!editingCard) return null;
    for (const col of columns) {
      const found = (col.cards || []).find((c) => c.id === editingCard.id);
      if (found) return found;
    }
    return editingCard;
  }, [columns, editingCard]);

  const handleOpenNewCard = (columnId = null) => {
    setEditingCard(null);
    setDefaultColumnId(columnId || columns[0]?.id || null);
    setCardModalOpen(true);
  };

  const handleOpenEditCard = (card) => {
    setEditingCard(card);
    setDefaultColumnId(card.column_id);
    setCardModalOpen(true);
  };

  const handleSaveCard = async (payload) => {
    const ok = editingCard
      ? await updateCard(editingCard.id, payload)
      : await createCard(payload);
    if (ok) setCardModalOpen(false);
  };

  const handleSaveColumn = async (payload) => {
    const ok = editingColumn
      ? await updateColumn(editingColumn.id, payload)
      : await createColumn(payload);
    if (ok) setColumnModalOpen(false);
  };

  const handleConfirmDelete = async (targetColumnId) => {
    if (!deleteTarget) return;
    if (deleteTarget.type === 'column') {
      const ok = await deleteColumn(deleteTarget.item.id, targetColumnId);
      if (ok) setDeleteTarget(null);
    } else if (deleteTarget.type === 'card') {
      const ok = await deleteCard(deleteTarget.item.id);
      if (ok) {
        setDeleteTarget(null);
        setCardModalOpen(false);
      }
    }
  };

  const clearDragState = () => {
    setDraggedCard(null);
    setDragOverColId(null);
    setDragOverCardTarget(null);
  };

  const handleDragOverCard = (targetCard, position) => {
    if (!draggedCard || draggedCard.id === targetCard.id) return;
    setDragOverColId(targetCard.column_id);
    setDragOverCardTarget((prev) =>
      prev &&
      prev.columnId === targetCard.column_id &&
      prev.cardId === targetCard.id &&
      prev.position === position
        ? prev
        : { columnId: targetCard.column_id, cardId: targetCard.id, position }
    );
  };

  const handleDropOnCard = async (e, targetCard) => {
    e.preventDefault();
    const card = draggedCard;
    const dropPos =
      dragOverCardTarget && dragOverCardTarget.cardId === targetCard.id
        ? dragOverCardTarget.position
        : 'before';
    clearDragState();
    if (!card || card.id === targetCard.id) return;

    const targetColumnId = targetCard.column_id;
    const targetCol = columns.find((c) => c.id === targetColumnId);
    const colCards = targetCol?.cards || [];
    const remaining = colCards.filter((c) => c.id !== card.id);
    const targetIdx = remaining.findIndex((c) => c.id === targetCard.id);
    const targetPos =
      targetIdx === -1 ? remaining.length : dropPos === 'after' ? targetIdx + 1 : targetIdx;

    const isSameColumn = card.column_id === targetColumnId;
    if (isSameColumn) {
      const currentIdx = colCards.findIndex((c) => c.id === card.id);
      if (currentIdx === targetPos) return;
    }

    await moveCard(card.id, targetColumnId, targetPos, { isSameColumn });
  };

  const handleDropOnColumn = async (e, targetColumnId) => {
    e.preventDefault();
    const card = draggedCard;
    clearDragState();
    if (!card) return;
    const targetCol = columns.find((c) => c.id === targetColumnId);
    const colCards = targetCol?.cards || [];
    const remaining = colCards.filter((c) => c.id !== card.id);
    const targetPos = remaining.length;

    const isSameColumn = card.column_id === targetColumnId;
    if (isSameColumn) {
      const currentIdx = colCards.findIndex((c) => c.id === card.id);
      if (currentIdx === targetPos) return;
    }

    await moveCard(card.id, targetColumnId, targetPos, { isSameColumn });
  };

  const handleBoardMouseDown = (e) => {
    if (e.button !== 0 || !boardScrollRef.current) return;
    if (e.target.closest('button, input, select, textarea, a, [draggable="true"]')) return;
    panStateRef.current = {
      active: true,
      startX: e.clientX,
      scrollLeft: boardScrollRef.current.scrollLeft,
    };
    setIsPanning(true);
  };

  const handleBoardMouseMove = (e) => {
    if (!panStateRef.current.active || !boardScrollRef.current) return;
    e.preventDefault();
    const delta = e.clientX - panStateRef.current.startX;
    boardScrollRef.current.scrollLeft = panStateRef.current.scrollLeft - delta;
  };

  const handleBoardMouseUpOrLeave = () => {
    if (!panStateRef.current.active) return;
    panStateRef.current.active = false;
    setIsPanning(false);
  };

  return (
    <div className="flex-1 flex flex-col min-h-0 h-full overflow-hidden">
      <TaskBoardHeader
        filters={filters}
        setFilters={setFilters}
        onApplyFilters={(next) => fetchBoard(next)}
        teamMembers={teamMembers}
        tools={tools}
        totalCards={totals.cardsCount}
        totalEstimatedMinutes={totals.estMinutes}
        totalTrackedSeconds={totals.trackedSec}
        loading={loading}
        onNewCard={() => handleOpenNewCard(null)}
        onNewColumn={() => {
          setEditingColumn(null);
          setColumnModalOpen(true);
        }}
        onOpenTools={() => setToolsModalOpen(true)}
        onRefresh={() => fetchBoard()}
      />

      <div
        ref={boardScrollRef}
        data-testid="task-board-scroll-container"
        onMouseDown={handleBoardMouseDown}
        onMouseMove={handleBoardMouseMove}
        onMouseUp={handleBoardMouseUpOrLeave}
        onMouseLeave={handleBoardMouseUpOrLeave}
        className={`flex-1 overflow-x-auto overflow-y-hidden p-4 sm:p-6 ${isPanning ? 'cursor-grabbing select-none' : 'cursor-grab'}`}
      >
        {loading && columns.length === 0 ? (
          <div className="h-full flex items-center justify-center text-sm text-slate-400">
            Carregando Quadro de Tarefas...
          </div>
        ) : (
          <div className="flex items-start gap-4 h-full min-w-max">
            {columns.map((col) => (
              <TaskColumn
                key={col.id}
                column={col}
                totalColumns={columns.length}
                nowMs={nowMs}
                isDragOver={dragOverColId === col.id}
                draggedCardId={draggedCard?.id ?? null}
                dragOverCardTarget={dragOverCardTarget?.columnId === col.id ? dragOverCardTarget : null}
                onDragOver={(id) => {
                  setDragOverColId(id);
                  setDragOverCardTarget((prev) => (prev && prev.columnId === id ? null : prev));
                }}
                onDragLeave={(id) => {
                  if (dragOverColId === id) setDragOverColId(null);
                  setDragOverCardTarget((prev) => (prev && prev.columnId === id ? null : prev));
                }}
                onDrop={handleDropOnColumn}
                onDragStartCard={(_e, card) => setDraggedCard(card)}
                onDragEndCard={clearDragState}
                onDragOverCard={handleDragOverCard}
                onDropOnCard={handleDropOnCard}
                onAddCard={(colId) => handleOpenNewCard(colId)}
                onOpenCard={handleOpenEditCard}
                onToggleTimer={controlTimer}
                onEditColumn={(column) => {
                  setEditingColumn(column);
                  setColumnModalOpen(true);
                }}
                onDeleteColumn={(column) => setDeleteTarget({ type: 'column', item: column })}
              />
            ))}

            <button
              type="button"
              onClick={() => {
                setEditingColumn(null);
                setColumnModalOpen(true);
              }}
              className="w-72 shrink-0 py-4 px-4 rounded-2xl border-2 border-dashed border-gray-300 dark:border-slate-700 hover:border-blue-500/60 bg-gray-50/50 dark:bg-slate-900/40 hover:bg-blue-500/5 text-xs font-bold text-gray-500 dark:text-slate-400 hover:text-blue-400 flex items-center justify-center gap-2 transition-colors cursor-pointer"
            >
              <FiPlus size={15} /> Adicionar outra coluna
            </button>
          </div>
        )}
      </div>

      <TaskCardModal
        isOpen={cardModalOpen}
        card={syncedEditingCard}
        defaultColumnId={defaultColumnId}
        columns={columns}
        teamMembers={teamMembers}
        tools={tools}
        nowMs={nowMs}
        saving={saving}
        onClose={() => setCardModalOpen(false)}
        onSave={handleSaveCard}
        onDeleteRequest={(card) => setDeleteTarget({ type: 'card', item: card })}
        onControlTimer={controlTimer}
        fetchComments={fetchComments}
        addComment={addComment}
        deleteComment={deleteComment}
        onUploadImage={uploadAttachmentImage}
      />

      <ColumnModal
        isOpen={columnModalOpen}
        column={editingColumn}
        saving={saving}
        onClose={() => setColumnModalOpen(false)}
        onSave={handleSaveColumn}
      />

      <ToolsModal
        isOpen={toolsModalOpen}
        tools={tools}
        saving={saving}
        onClose={() => setToolsModalOpen(false)}
        onCreateTool={createTool}
        onUpdateTool={updateTool}
        onDeleteTool={deleteTool}
      />

      <ConfirmDeleteModal
        isOpen={Boolean(deleteTarget)}
        title={deleteTarget?.type === 'column' ? 'Excluir Coluna' : 'Excluir Tarefa'}
        message={
          deleteTarget?.type === 'column'
            ? `Tem certeza que deseja excluir a coluna "${deleteTarget?.item?.name}"?`
            : `Tem certeza que deseja excluir a tarefa "${deleteTarget?.item?.title}"?`
        }
        saving={saving}
        otherColumns={columns.filter((c) => c.id !== deleteTarget?.item?.id)}
        showTargetColumnSelect={
          deleteTarget?.type === 'column' && (deleteTarget?.item?.cards?.length || 0) > 0
        }
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
      />
    </div>
  );
}
