import { useState, useEffect, useCallback, useRef } from 'react';
import { toast } from 'react-hot-toast';
import { useClient } from '../../../../contexts/ClientContext';
import { useBulkScheduling } from '../useBulkScheduling';
import { useBulkExclusion } from './useBulkExclusion';
import { useBulkDataLoaders } from './useBulkDataLoaders';
import { executeBulkSend } from './bulkSendExecutor';
import { extractTemplateVariables, extractTemplateButtons } from './templateUtils';
import { DEFAULT_FOLLOWUP_BUSINESS_HOURS } from '../../utils/followupBusinessHours';

export {
    useBulkExclusion,
    useBulkDataLoaders,
    executeBulkSend,
    extractTemplateVariables,
    extractTemplateButtons
};

export const useBulkSender = (onViewChange, onSuccess) => {
    const { activeClient } = useClient();
    const prevClientIdRef = useRef(activeClient?.id);

    // --- Core State ---
    const [step, setStep] = useState(1);
    const [isGuideOpen, setIsGuideOpen] = useState(false);
    const [isWorking, setIsWorking] = useState(false);
    const [workingMessage, setWorkingMessage] = useState("");

    // Sub-hook: Data Loaders (Templates, Funnels, Labels, WhatsApp Profile)
    const {
        templates, setTemplates, isLoadingTemplates,
        chatwootLabels, setChatwootLabels, isLoadingChatwootLabels,
        funnels, setFunnels, isLoadingFunnels,
        whatsappProfile, setWhatsappProfile,
        loadTemplates, loadChatwootLabels, loadFunnels, loadWhatsAppProfile
    } = useBulkDataLoaders({ activeClient });

    // Step 1: Configuration
    const [selectedTemplate, setSelectedTemplate] = useState("");
    const [templateSearch, setTemplateSearch] = useState("");
    const [isTemplateDropdownOpen, setIsTemplateDropdownOpen] = useState(false);
    const [templateParams, setTemplateParams] = useState({});

    // Teste A/B com Failover Automático (2 a 4 variantes)
    const [abTestEnabled, setAbTestEnabled] = useState(false);
    const [abVariants, setAbVariants] = useState([
        { key: 'A', template_name: '', language: 'pt_BR', weight: 50 },
        { key: 'B', template_name: '', language: 'pt_BR', weight: 50 },
    ]);
    // Proteção Utilidade -> Marketing (ligado por padrão para templates UTILITY)
    const [abortOnUtilityToMarketing, setAbortOnUtilityToMarketing] = useState(true);

    // Automation (Private Notes)
    const [sendPrivateMessage, setSendPrivateMessage] = useState(false);
    const [privateMessageText, setPrivateMessageText] = useState("");
    const [privateMessageDelay, setPrivateMessageDelay] = useState(15);
    const [privateMessageDelayUnit, setPrivateMessageDelayUnit] = useState("seconds");
    const [privateMessageConcurrency, setPrivateMessageConcurrency] = useState(1);
    const [selectedChatwootLabels, setSelectedChatwootLabels] = useState([]);
    const [selectedContactLabels, setSelectedContactLabels] = useState([]);
    const [inviteConfig, setInviteConfig] = useState({
        invite_role: 'aluno',
        invite_duration_hours: 0,
        invite_course_access: [],
        bussola_invite_role: 'client',
        bussola_validity_type: 'never',
        bussola_access_days: null,
        bussola_request_limit_mode: 'strict',
        bussola_max_total_requests: null,
        bussola_daily_request_limit: null,
        bussola_allow_multiple_profiles: false,
        bussola_max_extra_profiles: null
    });

    // Button Actions (card 04)
    const [buttonActions, setButtonActions] = useState({});

    // Follow-up Sequence (card 03)
    const [isFollowupEnabled, setIsFollowupEnabled] = useState(false);
    const [followups, setFollowups] = useState([]);
    const [stopTags, setStopTags] = useState([]);
    const [followupBusinessHours, setFollowupBusinessHours] = useState(DEFAULT_FOLLOWUP_BUSINESS_HOURS);

    // Step 2: Execution & Contacts
    const [finalContacts, setFinalContacts] = useState([]);
    const [selectionMetadata, setSelectionMetadata] = useState({});
    const [isSending, setIsSending] = useState(false);
    const [delaySeconds, setDelaySeconds] = useState(1);
    const [delayUnit, setDelayUnit] = useState("seconds");
    const [concurrency, setConcurrency] = useState(10);
    const [isValidated, setIsValidated] = useState(false);

    // Sub-hook: Agendamento e Recorrência
    const {
        scheduledTime, setScheduledTime,
        maxDispatchTime, setMaxDispatchTime, clearMaxDispatchTime,
        isDynamicLabel, setIsDynamicLabel,
        isRecurring, setIsRecurring,
        recurrenceFrequency, setRecurrenceFrequency,
        recurrenceDaysOfWeek, setRecurrenceDaysOfWeek,
        recurrenceDayOfMonth, setRecurrenceDayOfMonth,
        recurrenceTime, setRecurrenceTime
    } = useBulkScheduling();

    // Sub-hook: Exclusões
    const {
        exclusionList, setExclusionList,
        exclusionMode, setExclusionMode,
        exclusionText, setExclusionText,
        exclusionAvailableTags, setExclusionAvailableTags,
        isLoadingExclusionTags,
        selectedExclusionTag, setSelectedExclusionTag,
        configuredExclusionTags, setConfiguredExclusionTags,
        exclusionTagMode, setExclusionTagMode,
        exclusionCsvData, setExclusionCsvData,
        exclusionColSelector, setExclusionColSelector,
        exclusionSelectedCol, setExclusionSelectedCol,
        loadExclusionTags,
        handleSaveExclusion,
        clearExclusionList,
        handleExclusionFileUpload,
        confirmExclusionColumn,
        loadExclusionContactsByTag,
        selectedExclusionPipelines, setSelectedExclusionPipelines,
        selectedExclusionStages, setSelectedExclusionStages,
        loadExclusionContactsByKanban,
        resetExclusion
    } = useBulkExclusion({ activeClient, setIsWorking, setWorkingMessage });

    // Modal Expansion
    const [expansionModal, setExpansionModal] = useState({ isOpen: false, title: '', key: '', value: '' });

    // Sync com activeClient
    useEffect(() => {
        if (activeClient) {
            if (prevClientIdRef.current && prevClientIdRef.current !== activeClient.id) {
                setStep(1);
                setSelectedTemplate("");
                setTemplateSearch("");
                setTemplateParams({});
                setAbTestEnabled(false);
                setAbVariants([
                    { key: 'A', template_name: '', language: 'pt_BR', weight: 50 },
                    { key: 'B', template_name: '', language: 'pt_BR', weight: 50 },
                ]);
                setSendPrivateMessage(false);
                setPrivateMessageText("");
                setSelectedChatwootLabels([]);
                setSelectedContactLabels([]);
                setButtonActions({});
                setIsFollowupEnabled(false);
                setFollowups([]);
                setStopTags([]);
                setFollowupBusinessHours(DEFAULT_FOLLOWUP_BUSINESS_HOURS);
                setFinalContacts([]);
                setSelectionMetadata({});
                setIsValidated(false);
                resetExclusion();
                setScheduledTime("");
                setIsRecurring(false);
            }
            prevClientIdRef.current = activeClient.id;

            loadTemplates();
            loadChatwootLabels();
            loadExclusionTags();
            loadFunnels();
            loadWhatsAppProfile();
        }
    }, [activeClient?.id]);

    // Handlers
    const handleTemplateChange = (e) => {
        const name = e.target.value;
        setSelectedTemplate(name);
        setTemplateParams({});
        const t = templates.find(x => x.name === name);
        if (t && t.inbox_id) {
            setSelectionMetadata(prev => ({ ...prev, inbox_id: t.inbox_id }));
        }
    };

    const handleRecipientSelect = useCallback((contacts, metadata) => {
        setFinalContacts(contacts);
        setSelectionMetadata(metadata);
        setIsValidated(metadata?.isValidated || false);
    }, []);

    const handleCopyFinalList = async () => {
        const phones = (finalContacts || [])
            .map(c => String(c?.phone ?? '').trim())
            .filter(Boolean);
        if (phones.length === 0) {
            toast.error("A lista de contatos está vazia. Selecione contatos antes de copiar.");
            return;
        }
        try {
            await navigator.clipboard.writeText(phones.join('\n'));
            toast.success(`${phones.length} contato(s) copiado(s) para a área de transferência!`);
        } catch (err) {
            toast.error("Não foi possível copiar a lista. Tente novamente.");
        }
    };

    const handleReset = () => {
        setStep(1);
        setSelectedTemplate("");
        setTemplateParams({});
        setAbTestEnabled(false);
        setAbVariants([
            { key: 'A', template_name: '', language: 'pt_BR', weight: 50 },
            { key: 'B', template_name: '', language: 'pt_BR', weight: 50 },
        ]);
        setSendPrivateMessage(false);
        setPrivateMessageText("");
        setSelectedChatwootLabels([]);
        setSelectedContactLabels([]);
        setFinalContacts([]);
        resetExclusion();
        setScheduledTime("");
        setMaxDispatchTime("");
        setIsRecurring(false);
        setButtonActions({});
        setIsFollowupEnabled(false);
        setFollowups([]);
        setStopTags([]);
        setFollowupBusinessHours(DEFAULT_FOLLOWUP_BUSINESS_HOURS);
        toast.success("Configurações resetadas!");
    };

    const handleSend = async (options = {}) => {
        const recurringIsActive = options?.recurringIsActive !== false;
        await executeBulkSend({
            activeClient,
            finalContacts,
            isValidated,
            templates,
            selectedTemplate,
            templateParams,
            abTestEnabled,
            abVariants,
            abortOnUtilityToMarketing,
            selectionMetadata,
            exclusionList,
            configuredExclusionTags,
            selectedExclusionTag,
            exclusionTagMode,
            delayUnit,
            delaySeconds,
            concurrency,
            scheduledTime,
            maxDispatchTime,
            selectedChatwootLabels,
            selectedContactLabels,
            inviteConfig,
            sendPrivateMessage,
            privateMessageText,
            privateMessageDelayUnit,
            privateMessageDelay,
            privateMessageConcurrency,
            buttonActions,
            isFollowupEnabled,
            followups,
            stopTags,
            followupBusinessHours,
            isDynamicLabel,
            isRecurring,
            recurringIsActive,
            recurrenceFrequency,
            recurrenceDaysOfWeek,
            recurrenceDayOfMonth,
            recurrenceTime,
            setIsSending,
            onSuccess,
            onViewChange
        });
    };

    return {
        step, setStep, isGuideOpen, setIsGuideOpen, isWorking, setIsWorking, workingMessage,
        templates, isLoadingTemplates, chatwootLabels, isLoadingChatwootLabels,
        funnels, isLoadingFunnels,
        selectedTemplate, setSelectedTemplate, templateSearch, setTemplateSearch,
        isTemplateDropdownOpen, setIsTemplateDropdownOpen, templateParams, setTemplateParams,
        abTestEnabled, setAbTestEnabled, abVariants, setAbVariants,
        abortOnUtilityToMarketing, setAbortOnUtilityToMarketing,
        buttonActions, setButtonActions,
        isFollowupEnabled, setIsFollowupEnabled,
        followups, setFollowups,
        stopTags, setStopTags,
        followupBusinessHours, setFollowupBusinessHours,
        sendPrivateMessage, setSendPrivateMessage, privateMessageText, setPrivateMessageText,
        privateMessageDelay, setPrivateMessageDelay, privateMessageDelayUnit, setPrivateMessageDelayUnit,
        privateMessageConcurrency, setPrivateMessageConcurrency, selectedChatwootLabels, setSelectedChatwootLabels,
        selectedContactLabels, setSelectedContactLabels,
        inviteConfig, setInviteConfig,
        finalContacts, selectionMetadata, isSending, delaySeconds, setDelaySeconds,
        delayUnit, setDelayUnit, concurrency, setConcurrency, scheduledTime, setScheduledTime,
        maxDispatchTime, setMaxDispatchTime, clearMaxDispatchTime,
        isDynamicLabel, setIsDynamicLabel,

        exclusionList, setExclusionList, exclusionMode, setExclusionMode, exclusionText, setExclusionText,
        exclusionAvailableTags, isLoadingExclusionTags, selectedExclusionTag, setSelectedExclusionTag,
        configuredExclusionTags, setConfiguredExclusionTags,
        exclusionTagMode, setExclusionTagMode,
        exclusionCsvData, exclusionColSelector, setExclusionColSelector, exclusionSelectedCol, setExclusionSelectedCol,
        isRecurring, setIsRecurring, recurrenceFrequency, setRecurrenceFrequency,
        recurrenceDaysOfWeek, setRecurrenceDaysOfWeek, recurrenceDayOfMonth, setRecurrenceDayOfMonth,
        recurrenceTime, setRecurrenceTime, expansionModal, setExpansionModal,
        whatsappProfile,
        handleTemplateChange, handleRecipientSelect, handleReset, handleCopyFinalList, handleSaveExclusion, clearExclusionList,
        handleExclusionFileUpload, confirmExclusionColumn, loadExclusionContactsByTag,
        selectedExclusionPipelines, setSelectedExclusionPipelines,
        selectedExclusionStages, setSelectedExclusionStages,
        loadExclusionContactsByKanban, handleSend,
        extractTemplateVariables, extractTemplateButtons,
        activeClient
    };
};

export default useBulkSender;
