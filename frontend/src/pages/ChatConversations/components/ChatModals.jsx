import React from 'react';
import MediaPreviewModal from '../MediaPreviewModal';
import DeleteConvoModal from '../DeleteConvoModal';
import BlockContactModal from '../../WebhookLeads/components/BlockContactModal';
import ResendAgentflowModal from '../ResendAgentflowModal';
import SendTemplateModal from '../SendTemplateModal';
import MaximizedInputModal from '../MaximizedInputModal';
import TriggerFunnelModal from '../TriggerFunnelModal';
import AutomationPipelineModal from '../../../components/TriggerHistory/components/AutomationPipelineModal';
import BulkTagModal from '../Modals/BulkTagModal';
import CancelFunnelModal from '../Modals/CancelFunnelModal';
import AiReportModal from '../Modals/AiReportModal';
import PrivateNoteMaximizedModal from '../Modals/PrivateNoteMaximizedModal';
import DeletePrivateNoteConfirmModal from '../Modals/DeletePrivateNoteConfirmModal';
import ClearChatConfirmModal from '../Modals/ClearChatConfirmModal';
import ExportConversationModal from '../Modals/ExportConversationModal';
import AddChatToCrmModal from '../Modals/AddChatToCrmModal';
import BulkPipelineModal from '../Modals/BulkPipelineModal';
import BulkTemplateModal from '../Modals/BulkTemplateModal';
import McpAccessModal from '../Modals/McpAccessModal';

export default function ChatModals({
    engine,
    selectedConvo,
    activeClient,
    mediaUploader,
    noteAndAi,
    chatOps,
    showTemplateModal,
    setShowTemplateModal,
    showMcpAccessModal,
    setShowMcpAccessModal,
    retryTemplateMessage,
    setRetryTemplateMessage,
    isMaximizedInputOpen,
    setIsMaximizedInputOpen,
    showFunnelModal,
    setShowFunnelModal,
    isCancelFunnelModalOpen,
    setIsCancelFunnelModalOpen,
    isCancelingFunnel,
    setIsCancelingFunnel,
    selectAllPages,
    excludedConvoIds = [],
    setExcludedConvoIds,
    exportModal,
    setExportModal,
    isCrmModalOpen,
    setIsCrmModalOpen,
    isBulkPipelineModalOpen,
    setIsBulkPipelineModalOpen,
    isBulkTemplateModalOpen,
    setIsBulkTemplateModalOpen,
    filterParams
}) {
    const effectiveSelectedCount = selectAllPages
        ? Math.max(0, engine.totalConvos - (excludedConvoIds?.length || 0))
        : engine.selectedConvoIds.length;

    const targetConvo = React.useMemo(() => {
        if (!engine?.selectedConvoIds?.length) return selectedConvo || null;
        if (selectedConvo && selectedConvo.id === engine.selectedConvoIds[0]) return selectedConvo;
        return (engine.conversations || []).find(c => c.id === engine.selectedConvoIds[0]) || selectedConvo || null;
    }, [engine?.selectedConvoIds, engine?.conversations, selectedConvo]);

    const initialChatLabels = React.useMemo(() => {
        if (engine?.selectedConvoIds?.length === 1) {
            return targetConvo?.labels || [];
        }
        if (engine?.selectedConvoIds?.length > 1) {
            const list = (engine.conversations || []).filter(c => engine.selectedConvoIds.includes(c.id));
            if (!list.length) return [];
            return list.reduce((acc, c, idx) => {
                const cLabels = c.labels || [];
                return idx === 0 ? cLabels : acc.filter(l => cLabels.includes(l));
            }, []);
        }
        return [];
    }, [engine?.selectedConvoIds, targetConvo, engine?.conversations]);

    const initialContactLabels = React.useMemo(() => {
        if (engine?.selectedConvoIds?.length === 1 || !engine?.selectedConvoIds?.length) {
            return targetConvo?.contact_labels || [];
        }
        if (engine?.selectedConvoIds?.length > 1) {
            const list = (engine.conversations || []).filter(c => engine.selectedConvoIds.includes(c.id));
            if (!list.length) return [];
            return list.reduce((acc, c, idx) => {
                const cLabels = c.contact_labels || [];
                return idx === 0 ? cLabels : acc.filter(l => cLabels.includes(l));
            }, []);
        }
        return [];
    }, [engine?.selectedConvoIds, targetConvo, engine?.conversations]);

    return (
        <>
            <MediaPreviewModal
                mediaPreview={engine.mediaPreview}
                previewCaption={engine.previewCaption}
                setPreviewCaption={engine.setPreviewCaption}
                isSendingMedia={engine.isSendingMedia}
                onClose={() => { engine.setMediaPreview(null); engine.setPreviewCaption(''); }}
                onSend={() => mediaUploader.sendMedia(engine.mediaPreview.file, engine.mediaPreview.messageType, engine.previewCaption)}
            />

            <DeleteConvoModal
                isOpen={!!engine.confirmDeleteConvos}
                isBulk={engine.confirmDeleteConvos === 'bulk'}
                selectedCount={effectiveSelectedCount}
                selectAllPages={selectAllPages}
                contactName={
                    engine.confirmDeleteConvos === 'single'
                        ? (engine.conversations?.find(c => c.id === engine.deletingConvoId)?.contact_name ||
                           engine.conversations?.find(c => c.id === engine.deletingConvoId)?.phone ||
                           (selectedConvo?.id === engine.deletingConvoId ? (selectedConvo.contact_name || selectedConvo.phone) : null))
                        : null
                }
                onClose={() => { engine.setConfirmDeleteConvos(null); engine.setDeletingConvoId(null); }}
                onConfirm={engine.confirmDeleteConvos === 'bulk' ? chatOps.handleDeleteSelectedConversations : () => chatOps.handleDeleteConversation(engine.deletingConvoId)}
            />

            <ClearChatConfirmModal
                isOpen={engine.isClearChatModalOpen}
                onClose={() => engine.setIsClearChatModalOpen(false)}
                onConfirm={() => selectedConvo && chatOps.handleClearConversationMessages(selectedConvo.id)}
                isClearing={engine.isClearingChat}
                contactName={selectedConvo?.contact_name || selectedConvo?.phone}
            />

            <BlockContactModal
                isOpen={engine.isBlockModalOpen}
                onClose={() => {
                    engine.setIsBlockModalOpen(false);
                    if (engine.setBlockModalMode) engine.setBlockModalMode('single');
                }}
                onConfirm={engine.blockModalMode === 'bulk' ? chatOps.handleBulkBlock : chatOps.handleConfirmBlockContact}
                isSaving={engine.isBlockingContact}
                count={engine.blockModalMode === 'bulk' ? effectiveSelectedCount : 1}
                selectAllPages={engine.blockModalMode === 'bulk' && selectAllPages}
                targetLabel={engine.blockModalMode === 'bulk' ? null : (selectedConvo ? `${selectedConvo.contact_name || selectedConvo.phone} (${selectedConvo.phone})` : null)}
            />

            <ResendAgentflowModal
                isOpen={engine.confirmResendAgentflow !== null}
                onClose={() => engine.setConfirmResendAgentflow(null)}
                onConfirm={async (editedContent) => {
                    const msgId = engine.confirmResendAgentflow;
                    engine.setConfirmResendAgentflow(null);
                    await chatOps.handleResendToAgentFlow(msgId, editedContent);
                }}
                initialContent={engine.messages?.find(m => m.id === engine.confirmResendAgentflow)?.content || ""}
            />

            <SendTemplateModal
                isOpen={showTemplateModal}
                onClose={() => {
                    setShowTemplateModal(false);
                    setRetryTemplateMessage?.(null);
                }}
                retryMessage={retryTemplateMessage}
                activeClient={activeClient}
                selectedConvo={selectedConvo}
                onSendSuccess={(sentMsg, retriedOriginalMsg) => {
                    if (retriedOriginalMsg?.id) {
                        engine.setMessages(prev => prev.map(m => m.id === retriedOriginalMsg.id ? {
                            ...m,
                            ...sentMsg,
                            content: sentMsg.content || m.content,
                            meta_data: sentMsg.meta_data || { ...m.meta_data, status: 'sent', can_retry: false }
                        } : m));
                    } else {
                        engine.setMessages(prev => [...prev, sentMsg]);
                        engine.setShouldScrollToBottom(true);
                    }
                    setRetryTemplateMessage?.(null);
                    if (selectedConvo?.id && engine.setConversations) {
                        engine.setConversations(prev => prev.map(c => c.id === selectedConvo.id ? { ...c, unread_count: 0 } : c));
                    }
                }}
            />

            <McpAccessModal
                isOpen={showMcpAccessModal}
                onClose={() => setShowMcpAccessModal(false)}
                selectedConvo={selectedConvo}
                activeClient={activeClient}
                timeLeft24h={engine.timeLeft24h}
                onFillChatInput={(txt) => engine.setNewMessage && engine.setNewMessage(txt)}
                onRefreshMessages={() => engine.fetchMessages && selectedConvo && engine.fetchMessages(selectedConvo.id)}
            />

            {selectedConvo && (
                <MaximizedInputModal
                    isOpen={isMaximizedInputOpen}
                    onClose={() => setIsMaximizedInputOpen(false)}
                    value={engine.newMessage}
                    onChange={engine.setNewMessage}
                    onSend={async (e, options) => {
                        if (!engine.newMessage.trim() || engine.isSending) return;
                        await engine.handleSendMessage(e, options);
                        setIsMaximizedInputOpen(false);
                    }}
                    isSending={engine.isSending}
                    contactName={selectedConvo.contact_name || selectedConvo.phone}
                    selectedConvo={selectedConvo}
                    activeClientId={activeClient?.id}
                />
            )}

            <PrivateNoteMaximizedModal
                isOpen={noteAndAi.isNoteModalMaximized}
                onClose={() => noteAndAi.setIsNoteModalMaximized(false)}
                contactName={selectedConvo?.contact_name || selectedConvo?.phone}
                editingNoteText={noteAndAi.editingNoteText}
                setEditingNoteText={noteAndAi.setEditingNoteText}
                onSave={async () => {
                    if (noteAndAi.editingNoteId) {
                        await noteAndAi.handleSaveEditedNote(noteAndAi.editingNoteId);
                    }
                    noteAndAi.setIsNoteModalMaximized(false);
                }}
                isSaving={noteAndAi.isSavingNoteMsg}
            />

            <DeletePrivateNoteConfirmModal
                isOpen={!!noteAndAi.deleteNoteConfirmMsgId}
                onClose={() => noteAndAi.setDeleteNoteConfirmMsgId(null)}
                onConfirm={() => noteAndAi.handleDeleteNoteMsg(noteAndAi.deleteNoteConfirmMsgId)}
                isDeleting={noteAndAi.isDeletingNoteMsg}
            />

            {selectedConvo && (
                <TriggerFunnelModal
                    isOpen={showFunnelModal}
                    onClose={() => setShowFunnelModal(false)}
                    onTrigger={async (funnelId) => {
                        const success = await engine.handleTriggerFunnel(funnelId);
                        if (success) setShowFunnelModal(false);
                    }}
                    isTriggering={engine.isSending}
                />
            )}

            <TriggerFunnelModal
                isOpen={engine.isBulkFunnelModalOpen}
                onClose={() => engine.setIsBulkFunnelModalOpen(false)}
                onTrigger={async (funnelId) => {
                    const payloadExtra = chatOps.getBulkPayloadExtra ? chatOps.getBulkPayloadExtra() : (
                        selectAllPages ? {
                            select_all_pages: true,
                            excluded_ids: excludedConvoIds?.length > 0 ? excludedConvoIds : undefined
                        } : { ids: engine.selectedConvoIds }
                    );
                    const success = await engine.handleBulkTriggerFunnel(funnelId, payloadExtra);
                    if (success) {
                        engine.setIsBulkFunnelModalOpen(false);
                        if (selectAllPages) {
                            engine.setSelectedConvoIds([]);
                            if (setExcludedConvoIds) setExcludedConvoIds([]);
                        }
                    }
                }}
                isTriggering={engine.isTriggeringBulkFunnel}
                selectedCount={effectiveSelectedCount}
                isBulk={true}
            />

            <CancelFunnelModal
                isOpen={isCancelFunnelModalOpen && !!selectedConvo?.active_funnel}
                onClose={() => setIsCancelFunnelModalOpen(false)}
                funnelName={selectedConvo?.active_funnel?.name}
                contactName={selectedConvo?.contact_name || selectedConvo?.phone}
                onConfirm={async () => {
                    setIsCancelingFunnel(true);
                    const success = await engine.handleCancelFunnel();
                    setIsCancelingFunnel(false);
                    if (success) setIsCancelFunnelModalOpen(false);
                }}
                isCanceling={isCancelingFunnel}
            />

            {chatOps.pipelineTrigger && (
                <AutomationPipelineModal
                    trigger={chatOps.pipelineTrigger}
                    onClose={() => chatOps.setPipelineTrigger(null)}
                    onStop={async () => {
                        await engine.handleCancelFunnel();
                        chatOps.setPipelineTrigger(null);
                    }}
                    hideTabs={true}
                />
            )}

            <BulkTagModal
                isOpen={chatOps.isBulkTagModalOpen}
                onClose={() => {
                    chatOps.setIsBulkTagModalOpen(false);
                    if (chatOps.setBulkTagAddOnly) chatOps.setBulkTagAddOnly(false);
                    chatOps.setSelectedBulkTag('');
                    chatOps.setCustomBulkTag('');
                }}
                chatLabels={engine.chatLabels}
                contactLabels={engine.contactLabels}
                availableLabels={engine.availableLabels}
                availableLabelsDetails={engine.availableLabelsDetails}
                getLabelColor={engine.getLabelColor}
                selectedBulkTag={chatOps.selectedBulkTag}
                setSelectedBulkTag={chatOps.setSelectedBulkTag}
                customBulkTag={chatOps.customBulkTag}
                setCustomBulkTag={chatOps.setCustomBulkTag}
                initialChatLabels={chatOps.bulkTagAddOnly ? [] : initialChatLabels}
                initialContactLabels={chatOps.bulkTagAddOnly ? [] : initialContactLabels}
                onApply={(tag, target, options) => chatOps.handleBulkTagConversations(tag, target, options)}
                isApplying={chatOps.isApplyingBulkTag}
                selectedCount={effectiveSelectedCount}
                loadAvailableLabels={engine.loadAvailableLabels}
                activeClientId={activeClient?.id}
            />

            <AiReportModal
                isOpen={noteAndAi.isAiReportModalOpen}
                onClose={() => noteAndAi.setIsAiReportModalOpen(false)}
                aiReportData={noteAndAi.aiReportData}
                onExportHtml={noteAndAi.exportAiReportHtml}
            />

            <ExportConversationModal
                isOpen={exportModal?.isOpen}
                status={exportModal?.status}
                contactName={exportModal?.contactName || selectedConvo?.contact_name || selectedConvo?.phone}
                phone={exportModal?.phone || selectedConvo?.phone}
                totalMessages={exportModal?.totalMessages || engine.messages?.length || 0}
                fileName={exportModal?.fileName}
                errorMessage={exportModal?.errorMessage}
                onClose={() => setExportModal(prev => ({ ...prev, isOpen: false }))}
            />

            <AddChatToCrmModal
                isOpen={isCrmModalOpen}
                onClose={() => setIsCrmModalOpen && setIsCrmModalOpen(false)}
                selectedConvo={selectedConvo}
            />

            <BulkPipelineModal
                isOpen={isBulkPipelineModalOpen}
                onClose={() => setIsBulkPipelineModalOpen && setIsBulkPipelineModalOpen(false)}
                selectedCount={effectiveSelectedCount}
                selectAllPages={selectAllPages}
                selectedConvoIds={engine.selectedConvoIds}
                excludedConvoIds={excludedConvoIds}
                filterParams={filterParams}
                activeClientId={activeClient?.id}
                pipelines={engine.pipelines || []}
                onSuccess={() => {
                    engine.setSelectedConvoIds([]);
                    if (selectAllPages && setExcludedConvoIds) {
                        setExcludedConvoIds([]);
                    }
                    if (engine.loadConversations) {
                        engine.loadConversations();
                    }
                }}
            />

            <BulkTemplateModal
                isOpen={isBulkTemplateModalOpen}
                onClose={() => setIsBulkTemplateModalOpen && setIsBulkTemplateModalOpen(false)}
                selectedCount={effectiveSelectedCount}
                selectAllPages={selectAllPages}
                selectedConvoIds={engine.selectedConvoIds}
                excludedConvoIds={excludedConvoIds}
                filterParams={filterParams}
                activeClientId={activeClient?.id}
                chatwootLabels={engine.chatLabels || []}
                onSuccess={() => {
                    engine.setSelectedConvoIds([]);
                    if (selectAllPages && setExcludedConvoIds) {
                        setExcludedConvoIds([]);
                    }
                    if (engine.loadConversations) {
                        engine.loadConversations();
                    }
                }}
            />
        </>
    );
}
