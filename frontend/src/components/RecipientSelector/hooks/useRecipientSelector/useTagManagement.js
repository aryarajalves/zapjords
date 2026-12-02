import { useState, useCallback, useEffect } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';

export const useTagManagement = ({ 
    activeClient, 
    selectedList, 
    templateVariables, 
    tagVariables, 
    setContacts, 
    setWorkingMessage, 
    setIsProcessing, 
    setShowList, 
    setIsValidated,
    setOriginalTagPhones
}) => {
    const [availableTags, setAvailableTags] = useState([]);
    const [selectedTags, setSelectedTags] = useState([]);
    const [excludedTags, setExcludedTags] = useState([]);
    const [tagMode, setTagMode] = useState("OR");
    const [isLoadingTags, setIsLoadingTags] = useState(false);
    const [isSavingLeads, setIsSavingLeads] = useState(false);
    const [saveLeadsTags, setSaveLeadsTags] = useState('');
    const [isSaveTagsDropdownOpen, setIsSaveTagsDropdownOpen] = useState(false);
    const [saveTagsSearch, setSaveTagsSearch] = useState('');

    const toggleSaveLeadsTag = (tag) => {
        setSaveLeadsTags(prev => {
            const current = prev ? prev.split(',').map(t => t.trim()).filter(Boolean) : [];
            if (current.includes(tag)) {
                return current.filter(t => t !== tag).join(', ');
            } else {
                return [...current, tag].join(', ');
            }
        });
    };

    const loadFilters = useCallback(async () => {
        if (!activeClient) return;
        setIsLoadingTags(true);
        try {
            const res = await fetchWithAuth(`${API_URL}/leads/filters?only_leads=true`, {}, activeClient.id);
            if (res && res.ok) {
                const data = await res.json();
                setAvailableTags(data.tags || []);
            }
        } catch (err) {
            console.error("Erro ao carregar filtros de leads:", err);
        } finally {
            setIsLoadingTags(false);
        }
    }, [activeClient]);

    useEffect(() => {
        loadFilters();
    }, [loadFilters]);

    const loadContactsByTag = async () => {
        if (!selectedTags || selectedTags.length === 0) return toast.error("Selecione pelo menos uma etiqueta primeiro");
        if (!activeClient) return toast.error("Selecione um cliente primeiro");

        const conflicting = selectedTags.filter(t => excludedTags.includes(t));
        if (conflicting.length > 0) {
            return toast.error(`A etiqueta "${conflicting[0]}" não pode estar marcada para incluir e excluir ao mesmo tempo.`);
        }

        if (templateVariables && templateVariables.length > 0) {
            for (const v of templateVariables) {
                const val = tagVariables[v.key];
                if (!val || val.trim() === '') {
                    toast.error(`Faltou preencher a variável: ${v.label}`, {
                        icon: '⚠️',
                        duration: 4000
                    });
                    return;
                }
            }
        }

        const tagLabel = selectedTags.length === 1 ? `"${selectedTags[0]}"` : `${selectedTags.length} etiquetas`;
        setWorkingMessage(`Buscando contatos com a(s) etiqueta(s) ${tagLabel}...`);
        setIsProcessing(true);
        try {
            const tagParams = selectedTags.map(t => `tag=${encodeURIComponent(t)}`).join('&');
            const excludeParams = excludedTags.length > 0
                ? '&' + excludedTags.map(t => `exclude_tag=${encodeURIComponent(t)}`).join('&')
                : '';
            const pageSize = 100;
            const maxPages = 100;
            const rawItems = [];
            let fetchOk = true;

            for (let p = 0; p < maxPages; p++) {
                const skip = p * pageSize;
                const res = await fetchWithAuth(
                    `${API_URL}/leads?${tagParams}&tag_mode=${tagMode}${excludeParams}&skip=${skip}&limit=${pageSize}`,
                    {},
                    activeClient.id
                );
                if (!res || !res.ok) {
                    fetchOk = false;
                    break;
                }
                const data = await res.json();
                const batch = Array.isArray(data?.items) ? data.items : (Array.isArray(data) ? data : []);
                rawItems.push(...batch);
                const totalAvailable = typeof data?.total === 'number' ? data.total : rawItems.length;
                if (batch.length < pageSize || rawItems.length >= totalAvailable) {
                    break;
                }
            }

            if (fetchOk) {
                
                const incoming = rawItems
                    .filter(lead => lead && lead.phone)
                    .map(lead => {
                        const vars = {};
                        if (Array.isArray(templateVariables)) {
                            templateVariables.forEach(v => {
                                let val = tagVariables ? (tagVariables[v.key] || '') : '';
                                if (val) {
                                    const nameStr = String(lead.name || '');
                                    val = val.replace(/\{\{nome\}\}/gi, nameStr);
                                    val = val.replace(/\{\{primeiro_nome\}\}/gi, nameStr.split(' ')[0] || '');
                                    val = val.replace(/\{\{email\}\}/gi, String(lead.email || ''));
                                    val = val.replace(/\{\{telefone\}\}/gi, String(lead.phone || ''));
                                    val = val.replace(/\{\{produto\}\}/gi, String(lead.product_name || ''));
                                }
                                vars[v.key] = val;
                            });
                        }

                        const cleanPhone = String(lead.phone || '').replace(/\D/g, '');
                        return {
                            phone: cleanPhone,
                            vars: vars,
                            status: 'pending',
                            window_open: false,
                            name: lead.name || '',
                            email: lead.email || ''
                        };
                    })
                    .filter(item => item.phone.length > 0);

                if (incoming.length === 0) {
                    toast.error("Nenhum contato com telefone válido foi encontrado com esta(s) etiqueta(s)");
                    setIsProcessing(false);
                    return;
                }

                const contactsWithoutName = rawItems.filter(lead => !lead.name || lead.name.trim() === '');
                const hasContactsWithoutName = contactsWithoutName.length > 0;

                setContacts(prev => {
                    const existingPhones = new Set(prev.map(c => c.phone));
                    const seenInBatch = new Set();
                    const uniqueIncoming = incoming.filter(c => {
                        if (existingPhones.has(c.phone) || seenInBatch.has(c.phone)) return false;
                        seenInBatch.add(c.phone);
                        return true;
                    });
                    
                    const duplicatesCount = incoming.length - uniqueIncoming.length;
                    if (duplicatesCount > 0) {
                        toast(`${duplicatesCount} contatos já estavam na lista ou são duplicados.`, { icon: 'ℹ️' });
                    }
                    return [...prev, ...uniqueIncoming];
                });
                
                if (setOriginalTagPhones) {
                    setOriginalTagPhones(incoming.map(c => c.phone));
                }
                
                setShowList(true);
                setIsValidated(false);
                toast.success(`${incoming.length} contatos carregados!`);

                if (hasContactsWithoutName) {
                    setTimeout(() => {
                        toast.error(
                            `Atenção: ${contactsWithoutName.length} contato(s) carregado(s) não possui(em) nome cadastrado na base de dados.`,
                            {
                                duration: 6000,
                                icon: '⚠️',
                                style: {
                                    borderRadius: '12px',
                                    background: '#1e293b',
                                    color: '#f87171',
                                    border: '1px solid rgba(248, 113, 113, 0.2)'
                                }
                            }
                        );
                    }, 800);
                }
            }
        } catch (err) {
            console.error(err);
            toast.error("Erro ao buscar contatos por etiqueta");
        } finally {
            setIsProcessing(false);
        }
    };

    const handleSaveToLeads = async () => {
        if (!activeClient) return toast.error("Selecione um cliente primeiro");
        if (selectedList.length === 0) return toast.error("Nenhum contato selecionado para salvar");

        setIsSavingLeads(true);
        const loadingToast = toast.loading(`Salvando ${selectedList.length} contatos na base de Leads...`);

        try {
            const res = await fetchWithAuth(`${API_URL}/leads/bulk`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    leads: selectedList.map(c => ({
                        phone: c.phone,
                        name: c.name || c.vars?.nome || c.vars?.name || null,
                        email: c.email || c.vars?.email || null
                    })),
                    tags: saveLeadsTags
                })
            }, activeClient.id);

            if (res.ok) {
                const data = await res.json();
                toast.dismiss(loadingToast);
                toast.success(`${data.imported} contatos salvos com sucesso!`, { icon: '✅' });
                loadFilters();
                setSaveLeadsTags('');
            } else {
                const error = await res.json();
                throw new Error(error.detail || "Erro ao salvar leads");
            }
        } catch (err) {
            console.error(err);
            toast.dismiss(loadingToast);
            toast.error(err.message || "Erro ao salvar contatos no banco.");
        } finally {
            setIsSavingLeads(false);
        }
    };

    return {
        availableTags,
        selectedTags, setSelectedTags,
        excludedTags, setExcludedTags,
        tagMode, setTagMode,
        isLoadingTags,
        isSavingLeads,
        saveLeadsTags, setSaveLeadsTags,
        isSaveTagsDropdownOpen, setIsSaveTagsDropdownOpen,
        saveTagsSearch, setSaveTagsSearch,
        toggleSaveLeadsTag,
        loadFilters,
        loadContactsByTag,
        handleSaveToLeads
    };
};
