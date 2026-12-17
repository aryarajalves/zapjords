import { useState, useEffect } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';
import { getAvailableDdiDdd } from '../../../../utils/dddInfo';
import { appendTagParams, getContactPhone, tagFiltersKey } from '../contactsModal/contactUtils';

export function useTriggerContactsLoader({
    activeClient,
    contactsModal,
    setContactsModal,
    setTriggers
}) {
    const [contactsFilter, setContactsFilter] = useState('all');
    const [contactsTypeFilter, setContactsTypeFilter] = useState('all');
    const [contactsErrorFilter, setContactsErrorFilter] = useState('all');
    const [contactsSearchPhone, setContactsSearchPhone] = useState('');
    const [contactsFilterDdi, setContactsFilterDdi] = useState('');
    const [contactsFilterDdd, setContactsFilterDdd] = useState('');
    const [contactsDdiOptions, setContactsDdiOptions] = useState([]);
    const [contactsDddOptions, setContactsDddOptions] = useState([]);
    const [loadingContacts, setLoadingContacts] = useState(false);
    const [contactsPage, setContactsPage] = useState(1);
    const [contactsPerPage, setContactsPerPage] = useState(20);
    const [contactsTotal, setContactsTotal] = useState(0);
    const [contactsTags, setContactsTags] = useState([]);
    const [contactsExcludedTags, setContactsExcludedTags] = useState([]);
    const [contactsTagMode, setContactsTagMode] = useState('OR');
    const [contactsAvailableTags, setContactsAvailableTags] = useState([]);

    const contactsTagFilters = {
        tags: contactsTags, setTags: setContactsTags,
        excludedTags: contactsExcludedTags, setExcludedTags: setContactsExcludedTags,
        tagMode: contactsTagMode, setTagMode: setContactsTagMode,
        availableTags: contactsAvailableTags
    };
    const resetTagFilters = () => {
        setContactsTags([]);
        setContactsExcludedTags([]);
        setContactsTagMode('OR');
    };

    const fetchTriggerContacts = async () => {
        if (!contactsModal?.triggerId) return;
        setLoadingContacts(true);
        try {
            let url = `${API_URL}/triggers/${contactsModal.triggerId}/messages`;
            const params = new URLSearchParams();

            if (contactsFilter === 'total') {
                // Opções de DDI/DDD vêm da lista completa do disparo (os itens já chegam paginados e com etiquetas)
                const resT = await fetchWithAuth(`${API_URL}/triggers/${contactsModal.triggerId}`, {}, activeClient?.id);
                if (resT.ok) {
                    const trig = await resT.json();
                    const cleanSearch = contactsSearchPhone ? contactsSearchPhone.replace(/\D/g, '') : '';
                    const allPhones = (trig.contacts_list || []).map(getContactPhone).filter(Boolean);
                    const optionsSource = cleanSearch
                        ? allPhones.filter(p => String(p).replace(/\D/g, '').includes(cleanSearch))
                        : allPhones;
                    const { ddis, ddds } = getAvailableDdiDdd(optionsSource);
                    if (!contactsFilterDdi) setContactsDdiOptions(ddis);
                    if (!contactsFilterDdd) setContactsDddOptions(ddds);
                }
            }

            if (contactsFilter !== 'all') params.append('status_filter', contactsFilter);
            if (contactsTypeFilter !== 'all') params.append('message_type', contactsTypeFilter);
            if (['failed', 'blocked', 'retrying', 'remaining'].includes(contactsFilter) && contactsErrorFilter !== 'all') {
                params.append('failure_reason', contactsErrorFilter);
            }
            if (contactsSearchPhone) params.append('search_phone', contactsSearchPhone);
            if (contactsFilterDdi) params.append('filter_ddi', contactsFilterDdi);
            if (contactsFilterDdd) params.append('filter_ddd', contactsFilterDdd);
            appendTagParams(params, contactsTagFilters);

            params.append('limit', contactsPerPage);
            params.append('skip', (contactsPage - 1) * contactsPerPage);
            const queryString = params.toString();
            if (queryString) url += `?${queryString}`;

            const res = await fetchWithAuth(url, {}, activeClient?.id);
            if (res.ok) {
                const data = await res.json();
                setContactsTotal(typeof data.total === 'number' ? data.total : (data.counts?.all || 0));
                setContactsModal(prev => ({
                    ...prev,
                    contacts: data.items || [],
                    counts: data.counts || {},
                    failureReasons: data.failure_reasons || [],
                    failureReasonCounts: data.failure_reason_counts || {}
                }));
                setContactsAvailableTags(data.available_tags || []);

                if (contactsFilter !== 'total') {
                    const phones = (data.items || []).map(i => i.phone_number || i.phone).filter(Boolean);
                    const { ddis, ddds } = getAvailableDdiDdd(phones);
                    if (!contactsFilterDdi) setContactsDdiOptions(ddis);
                    if (!contactsFilterDdd) setContactsDddOptions(ddds);
                }

                if (data.counts && setTriggers) {
                    const countsPatch = {
                        total_sent: data.counts.sent,
                        total_delivered: data.counts.delivered,
                        total_read: data.counts.read,
                        total_interactions: data.counts.interaction,
                        total_failed: data.counts.failed,
                        total_blocked: data.counts.blocked,
                        queue_count: data.counts.queue,
                        total_contacts: data.counts.all
                    };
                    setTriggers(prev => prev.map(t => t.id === contactsModal.triggerId ? { ...t, ...countsPatch } : t));
                }
            }
        } catch (e) {
            console.error("Erro ao carregar lista de contatos:", e);
            toast.error("Erro ao carregar lista de contatos: " + e.message);
        } finally {
            setLoadingContacts(false);
        }
    };

    useEffect(() => {
        if (contactsModal?.isOpen && contactsModal?.triggerId) {
            fetchTriggerContacts();
        }
    }, [
        contactsFilter,
        contactsTypeFilter,
        contactsErrorFilter,
        contactsSearchPhone,
        contactsFilterDdi,
        contactsFilterDdd,
        tagFiltersKey(contactsTagFilters),
        contactsModal?.isOpen,
        contactsModal?.triggerId,
        contactsPage,
        contactsPerPage
    ]);

    const handleViewContacts = (trigger, initialFilter = 'all') => {
        const filterLabels = {
            total: 'Total na Lista',
            sent: 'Enviados',
            queue: 'Fila (Meta)',
            retrying: 'Em Retentativa (3 min)',
            delivered: 'Recebidas',
            read: 'Lidos',
            failed: 'Falhas',
            interaction: 'Interações',
            blocked: 'Bloqueados',
            skipped: 'Pulados (24h)',
            free: 'Gratuitas',
            template: 'Templates',
            private_note: 'Notas Privadas',
            remaining: 'Restantes'
        };
        setContactsFilter(initialFilter);
        setContactsPage(1);
        setContactsPerPage(20);
        setContactsErrorFilter('all');
        resetTagFilters();
        setContactsAvailableTags([]);
        const label = filterLabels[initialFilter];
        setContactsModal({
            isOpen: true,
            title: label ? `${label} — ${trigger.funnel?.name || trigger.template_name || 'Envio em Massa'}` : `Contatos — ${trigger.funnel?.name || 'Envio em Massa'}`,
            triggerId: trigger.id,
            triggerStatus: trigger.status,
            isTemplate: !!trigger.template_name,
            showTabs: initialFilter === 'all',
            contacts: [],
            counts: {}
        });
    };

    return {
        contactsFilter, setContactsFilter,
        contactsTypeFilter, setContactsTypeFilter,
        contactsErrorFilter, setContactsErrorFilter,
        contactsSearchPhone, setContactsSearchPhone,
        contactsFilterDdi, setContactsFilterDdi,
        contactsFilterDdd, setContactsFilterDdd,
        contactsDdiOptions, setContactsDdiOptions,
        contactsDddOptions, setContactsDddOptions,
        loadingContacts, setLoadingContacts,
        contactsPage, setContactsPage,
        contactsPerPage, setContactsPerPage,
        contactsTotal, setContactsTotal,
        contactsTagFilters,
        fetchTriggerContacts,
        handleViewContacts
    };
}
