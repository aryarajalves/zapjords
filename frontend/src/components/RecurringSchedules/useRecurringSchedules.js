import { useState, useEffect, useCallback } from 'react';
import { API_URL } from '../../config';
import { fetchWithAuth } from '../../AuthContext';
import { toast } from 'react-hot-toast';

export function useRecurringSchedules(activeClient) {
    const [schedules, setSchedules] = useState([]);
    const [isLoading, setIsLoading] = useState(true);
    const [isDeleting, setIsDeleting] = useState(false);
    const [isEditing, setIsEditing] = useState(false);
    const [isTriggering, setIsTriggering] = useState(false);
    const [viewingContacts, setViewingContacts] = useState(null);
    const [selectedSchedule, setSelectedSchedule] = useState(null);
    
    // Novo estado para visualização/edição de mensagem
    const [viewingMessageSchedule, setViewingMessageSchedule] = useState(null);
    const [templates, setTemplates] = useState([]);
    const [isLoadingTemplates, setIsLoadingTemplates] = useState(false);
    const [funnels, setFunnels] = useState([]);
    const [isLoadingFunnels, setIsLoadingFunnels] = useState(false);
    const [isUpdatingMessage, setIsUpdatingMessage] = useState(false);
    
    // Edit States
    const [editFreq, setEditFreq] = useState('weekly');
    const [editDays, setEditDays] = useState([]); // [{day, time}]
    const [editDayOfMonth, setEditDayOfMonth] = useState("");
    const [editTime, setEditTime] = useState('09:00');
    const [editInviteConfig, setEditInviteConfig] = useState({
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

    const fetchSchedules = useCallback(async () => {
        if (!activeClient?.id) return;
        setIsLoading(true);
        try {
            const response = await fetchWithAuth(`${API_URL}/schedules/recurring`, {}, activeClient.id);
            if (response.ok) {
                const data = await response.json();
                setSchedules(data.items);
            } else {
                toast.error('Erro ao carregar agendamentos');
            }
        } catch {
            toast.error('Erro ao carregar agendamentos recorrentes');
        } finally {
            setIsLoading(false);
        }
    }, [activeClient?.id]);

    const fetchTemplates = useCallback(async () => {
        if (!activeClient?.id) return;
        setIsLoadingTemplates(true);
        try {
            const response = await fetchWithAuth(`${API_URL}/whatsapp/templates?include_paused=false`, {}, activeClient.id);
            if (response.ok) {
                const data = await response.json();
                setTemplates(data || []);
            }
        } catch (err) {
            console.error("Erro ao buscar templates:", err);
        } finally {
            setIsLoadingTemplates(false);
        }
    }, [activeClient?.id]);

    const fetchFunnels = useCallback(async () => {
        if (!activeClient?.id) return;
        setIsLoadingFunnels(true);
        try {
            const response = await fetchWithAuth(`${API_URL}/funnels`, {}, activeClient.id);
            if (response.ok) {
                const data = await response.json();
                setFunnels(data || []);
            }
        } catch (err) {
            console.error("Erro ao buscar funis:", err);
        } finally {
            setIsLoadingFunnels(false);
        }
    }, [activeClient?.id]);

    useEffect(() => {
        fetchSchedules();
        fetchTemplates();
        fetchFunnels();
    }, [fetchSchedules, fetchTemplates, fetchFunnels]);

    const handleToggleStatus = async (schedule) => {
        try {
            const response = await fetchWithAuth(`${API_URL}/schedules/recurring/${schedule.id}`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ is_active: !schedule.is_active })
            }, activeClient.id);
            
            if (response.ok) {
                toast.success(schedule.is_active ? 'Desativado' : 'Ativado');
                fetchSchedules();
            } else {
                toast.error('Erro ao alterar status');
            }
        } catch {
            toast.error('Erro ao alterar status');
        }
    };

    const handleDelete = async (id) => {
        setIsDeleting(true);
        try {
            const response = await fetchWithAuth(`${API_URL}/schedules/recurring/${id}`, {
                method: 'DELETE'
            }, activeClient.id);

            if (response.ok) {
                toast.success('Agendamento removido');
                setSelectedSchedule(null);
                fetchSchedules();
            } else {
                toast.error('Erro ao excluir agendamento');
            }
        } catch {
            toast.error('Erro ao excluir agendamento');
        } finally {
            setIsDeleting(false);
        }
    };

    const handleUpdate = async () => {
        if (!selectedSchedule) return;
        setIsEditing(true);
        try {
            const response = await fetchWithAuth(`${API_URL}/schedules/recurring/${selectedSchedule.id}`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    frequency: editFreq,
                    days_of_week: editFreq === 'weekly' ? editDays : null,
                    day_of_month: editFreq === 'monthly' ? editDays : null,
                    scheduled_time: (editDays && editDays.length > 0) ? editDays[0].time : editTime,
                    invite_role: editInviteConfig.invite_role || 'aluno',
                    invite_duration_hours: Number(editInviteConfig.invite_duration_hours || 0),
                    invite_course_access: Array.isArray(editInviteConfig.invite_course_access) ? editInviteConfig.invite_course_access : null,
                    bussola_invite_role: editInviteConfig.bussola_invite_role || 'client',
                    bussola_validity_type: editInviteConfig.bussola_validity_type || 'never',
                    bussola_access_days: editInviteConfig.bussola_access_days ?? null,
                    bussola_request_limit_mode: editInviteConfig.bussola_request_limit_mode || 'strict',
                    bussola_max_total_requests: editInviteConfig.bussola_max_total_requests ?? null,
                    bussola_daily_request_limit: editInviteConfig.bussola_daily_request_limit ?? null,
                    bussola_allow_multiple_profiles: Boolean(editInviteConfig.bussola_allow_multiple_profiles),
                    bussola_max_extra_profiles: editInviteConfig.bussola_allow_multiple_profiles
                        ? (editInviteConfig.bussola_max_extra_profiles ?? null)
                        : null
                })
            }, activeClient.id);

            if (response.ok) {
                toast.success('Agendamento atualizado');
                setSelectedSchedule(null);
                fetchSchedules();
            } else {
                toast.error('Erro ao atualizar agendamento');
            }
        } catch {
            toast.error('Erro ao atualizar agendamento');
        } finally {
            setIsEditing(false);
        }
    };

    const handleUpdateMessage = async (id, payload) => {
        setIsUpdatingMessage(true);
        try {
            const response = await fetchWithAuth(`${API_URL}/schedules/recurring/${id}`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            }, activeClient.id);

            if (response.ok) {
                toast.success('Mensagem do agendamento atualizada!');
                setViewingMessageSchedule(null);
                fetchSchedules();
                return true;
            } else {
                const err = await response.json();
                toast.error(err.detail || 'Erro ao atualizar mensagem do agendamento');
                return false;
            }
        } catch (err) {
            toast.error('Erro de conexão ao salvar alterações');
            return false;
        } finally {
            setIsUpdatingMessage(false);
        }
    };

    const fetchContacts = async (id, { page = 1, limit = 50, filter_type = 'all', interaction_filter_days = null, created_filter_days = null, search = '' } = {}) => {
        try {
            const params = new URLSearchParams({
                page: String(page),
                limit: String(Math.min(100, Math.max(1, limit))),
                filter_type: filter_type || 'all',
            });
            if (interaction_filter_days) params.append('interaction_filter_days', String(interaction_filter_days));
            if (created_filter_days) params.append('created_filter_days', String(created_filter_days));
            if (search && search.trim()) params.append('search', search.trim());

            const response = await fetchWithAuth(`${API_URL}/schedules/recurring/${id}/contacts?${params.toString()}`, {}, activeClient.id);
            if (response.ok) {
                const data = await response.json();
                setViewingContacts(prev => ({
                    ...data,
                    id,
                    _queryKey: `${id}|${page}|${limit}|${filter_type}|${interaction_filter_days || ''}|${created_filter_days || ''}`,
                    _keepLocalState: prev?.id === id && Boolean(prev?._keepLocalState)
                }));
            } else {
                toast.error('Erro ao buscar contatos');
            }
        } catch {
            toast.error('Erro ao buscar contatos');
        }
    };

    const [isUpdatingExclusions, setIsUpdatingExclusions] = useState(false);
    const handleUpdateExclusions = async (id, payloadOrList) => {
        setIsUpdatingExclusions(true);
        try {
            const bodyPayload = Array.isArray(payloadOrList)
                ? { exclusion_list: payloadOrList }
                : (payloadOrList && typeof payloadOrList === 'object' ? payloadOrList : { exclusion_list: payloadOrList });

            const response = await fetchWithAuth(`${API_URL}/schedules/recurring/${id}`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(bodyPayload)
            }, activeClient.id);

            if (response.ok) {
                toast.success('Público alvo e exclusões atualizados com sucesso!');
                fetchContacts(id);
                fetchSchedules();
                return true;
            } else {
                const err = await response.json();
                toast.error(err.detail || 'Erro ao atualizar público alvo');
                return false;
            }
        } catch (err) {
            toast.error('Erro de conexão ao salvar público alvo');
            return false;
        } finally {
            setIsUpdatingExclusions(false);
        }
    };

    const openEdit = (schedule) => {
        setSelectedSchedule(schedule);
        setEditFreq(schedule.frequency);
        
        const isWeekly = schedule.frequency === 'weekly';
        const rawDays = isWeekly ? (schedule.days_of_week || []) : (schedule.day_of_month || []);
        
        const formattedDays = rawDays.map(d => typeof d === 'number' ? { day: d, time: schedule.scheduled_time || '09:00' } : d);
        setEditDays(formattedDays);
        
        if (!isWeekly) {
            const daysOnly = rawDays.map(d => typeof d === 'number' ? d : d.day);
            setEditDayOfMonth(daysOnly.join(', '));
        } else {
            setEditDayOfMonth("");
        }
        
        setEditTime(schedule.scheduled_time || '09:00');
        setEditInviteConfig({
            invite_role: schedule.invite_role || 'aluno',
            invite_duration_hours: Number(schedule.invite_duration_hours || 0),
            invite_course_access: Array.isArray(schedule.invite_course_access) ? schedule.invite_course_access : [],
            bussola_invite_role: schedule.bussola_invite_role || 'client',
            bussola_validity_type: schedule.bussola_validity_type || 'never',
            bussola_access_days: schedule.bussola_access_days ?? null,
            bussola_request_limit_mode: schedule.bussola_request_limit_mode || 'strict',
            bussola_max_total_requests: schedule.bussola_max_total_requests ?? null,
            bussola_daily_request_limit: schedule.bussola_daily_request_limit ?? null,
            bussola_allow_multiple_profiles: Boolean(schedule.bussola_allow_multiple_profiles),
            bussola_max_extra_profiles: schedule.bussola_max_extra_profiles ?? null
        });
    };

    const handleManualTrigger = async (id) => {
        if (isTriggering) return;
        setIsTriggering(true);
        try {
            const response = await fetchWithAuth(`${API_URL}/schedules/recurring/${id}/trigger`, {
                method: 'POST'
            }, activeClient.id);

            if (response.ok) {
                toast.success('Disparo manual iniciado com sucesso!');
            } else {
                const err = await response.json();
                toast.error(err.detail || 'Erro ao disparar manualmente');
            }
        } catch {
            toast.error('Erro na comunicação com o servidor');
        } finally {
            setIsTriggering(false);
        }
    };

    return {
        schedules,
        isLoading,
        isDeleting,
        isEditing,
        isTriggering,
        viewingContacts,
        setViewingContacts,
        selectedSchedule,
        setSelectedSchedule,
        editFreq,
        setEditFreq,
        editDays,
        setEditDays,
        editDayOfMonth,
        setEditDayOfMonth,
        editTime,
        setEditTime,
        editInviteConfig,
        setEditInviteConfig,
        fetchSchedules,
        handleToggleStatus,
        handleDelete,
        handleUpdate,
        fetchContacts,
        openEdit,
        handleManualTrigger,
        
        // Novos retornos
        viewingMessageSchedule,
        setViewingMessageSchedule,
        templates,
        isLoadingTemplates,
        funnels,
        isLoadingFunnels,
        isUpdatingMessage,
        handleUpdateMessage,
        isUpdatingExclusions,
        handleUpdateExclusions
    };
}
