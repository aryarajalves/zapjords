import { toast } from 'react-hot-toast';
import { fetchWithAuth } from '../../../../AuthContext';
import { API_URL } from '../../../../config';
import { buildComponentsPayload, buildDeduplicatedPayloadContacts } from '../../utils/payloadBuilder';
import { validateBusinessHours } from '../../utils/followupBusinessHours';
import { validateFollowupStepConfig } from '../../utils/followupTemplateValidation';
import { extractTemplateVariables, extractAbCombinedVariables } from './templateUtils';
import { findMissingNameVars } from './nameVariableCheck';
import { hasInvalidMetaFormat, computeBodyLength, META_BODY_MAX_CHARS } from '../../../../utils/metaTemplateRules';

export const executeBulkSend = async ({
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
    recurringIsActive = true,
    recurrenceFrequency,
    recurrenceDaysOfWeek,
    recurrenceDayOfMonth,
    recurrenceTime,
    setIsSending,
    onSuccess,
    onViewChange
}) => {
    if (!activeClient) return;

    // Validações de pré-requisitos
    if (finalContacts.length === 0) {
        return toast.error("Você precisa carregar os leads antes de iniciar o disparo!", {
            duration: 5000,
            icon: '📂',
            style: { borderRadius: '15px', background: '#1e293b', color: '#fff', border: '1px solid rgba(255,255,255,0.1)' }
        });
    }

    if (!isValidated) {
        return toast.error("Por favor, clique em 'VALIDAR CANAIS & JANELAS' antes de iniciar o disparo.", {
            duration: 5000,
            icon: '🛡️',
            style: { borderRadius: '15px', background: '#1e293b', color: '#fff', border: '1px solid rgba(255,255,255,0.1)' }
        });
    }

    const selectedTemplateObj = templates.find(t => t.name === selectedTemplate);
    if (!selectedTemplateObj) return toast.error("Selecione um template");

    // Validação de variáveis obrigatórias do template (ou união de todas as variantes no Teste A/B)
    const reqVars = abTestEnabled
        ? extractAbCombinedVariables(abVariants, templates)
        : extractTemplateVariables(selectedTemplateObj);

    // Adiciona variáveis de botões com URL dinâmica
    const buttonsComp = selectedTemplateObj.components?.find(c => c.type === 'BUTTONS');
    if (buttonsComp?.buttons) {
        buttonsComp.buttons.forEach((btn, idx) => {
            if (btn.type === 'URL' && btn.url?.includes('{{1}}')) {
                reqVars.push({
                    key: `BUTTONS_${idx}`,
                    label: `Variável do Botão ${idx + 1} (${btn.text || ''})`
                });
            }
        });
    }

    const missingVars = [];
    for (const v of reqVars) {
        const hasGlobal = templateParams[v.key] !== undefined && templateParams[v.key] !== null && String(templateParams[v.key]).trim() !== '';
        if (hasGlobal) continue;

        const emptyCount = finalContacts.filter(c => {
            const val = c.vars ? c.vars[v.key] : undefined;
            return val === undefined || val === null || String(val).trim() === '';
        }).length;

        if (emptyCount > 0) {
            missingVars.push(`${v.label} vazia em ${emptyCount} contato${emptyCount > 1 ? 's' : ''}`);
        }
    }

    if (missingVars.length > 0) {
        return toast.error(`Disparo bloqueado: você esqueceu de preencher variáveis (${missingVars.join('; ')}). Use o filtro "Vazios" na tabela de contatos para achar e corrigir.`, {
            duration: 9000,
            icon: '⚠️',
            style: { borderRadius: '15px', background: '#1e293b', color: '#fff', border: '1px solid rgba(255,255,255,0.1)' }
        });
    }

    const effectiveGlobalParams = {
        ...(selectionMetadata?.fileVariables || {}),
        ...(selectionMetadata?.tagVariables || {}),
        ...templateParams
    };
    if (!effectiveGlobalParams.BODY_0) {
        effectiveGlobalParams.BODY_0 = '{{primeiro_nome}}';
    }

    // Bloqueia quando a variável usa o nome do contato ({{nome}}/{{primeiro_nome}}) e o contato não tem nome
    const missingNames = findMissingNameVars(reqVars, finalContacts, effectiveGlobalParams);
    if (missingNames.length > 0) {
        const details = missingNames
            .map(m => `${m.label} sairia sem nome em ${m.count} contato${m.count > 1 ? 's' : ''}`)
            .join('; ');
        return toast.error(`Disparo bloqueado: ${details}. Esses contatos não têm nome. Use "Ver Nome do WhatsApp" ou o filtro "Vazios" na tabela e preencha a variável (ex.: "Amigo").`, {
            duration: 10000,
            icon: '⚠️',
            style: { borderRadius: '15px', background: '#1e293b', color: '#fff', border: '1px solid rgba(255,255,255,0.1)' }
        });
    }

    // Bloqueia valores que a Meta recusaria (erro 132018) ou corpo acima de 1.024 caracteres
    const metaIssues = [];
    const pickValue = (c, key) => {
        const own = c.vars ? c.vars[key] : undefined;
        if (own !== undefined && own !== null && String(own).trim() !== '') return own;
        return effectiveGlobalParams[key];
    };
    const badFormatCount = finalContacts.filter(c => reqVars.some(v => hasInvalidMetaFormat(pickValue(c, v.key)))).length;
    if (badFormatCount > 0) {
        metaIssues.push(`${badFormatCount} contato${badFormatCount > 1 ? 's' : ''} com quebra de linha, tab ou mais de 4 espaços seguidos numa variável`);
    }
    const bodyText = !abTestEnabled ? selectedTemplateObj.components?.find(c => c.type === 'BODY')?.text : null;
    if (bodyText) {
        const tooLongCount = finalContacts.filter(c => computeBodyLength(bodyText, (k) => pickValue(c, k)) > META_BODY_MAX_CHARS).length;
        if (tooLongCount > 0) {
            metaIssues.push(`${tooLongCount} contato${tooLongCount > 1 ? 's' : ''} com a mensagem final acima de ${META_BODY_MAX_CHARS} caracteres`);
        }
    }
    if (metaIssues.length > 0) {
        return toast.error(`Disparo bloqueado pelas regras da Meta: ${metaIssues.join('; ')}. Use o filtro "Fora da regra Meta" na tabela para achar e corrigir.`, {
            duration: 10000,
            icon: '⚠️',
            style: { borderRadius: '15px', background: '#1e293b', color: '#fff', border: '1px solid rgba(255,255,255,0.1)' }
        });
    }

    let formattedFollowups = [];
    if (isFollowupEnabled && Array.isArray(followups) && followups.length > 0) {
        const mainTemplatesSet = new Set(
            abTestEnabled
                ? (abVariants || []).map(v => v?.template_name).filter(Boolean)
                : (selectedTemplate ? [selectedTemplate] : [])
        );
        const usedFollowupTemplates = new Set();

        for (let i = 0; i < followups.length; i++) {
            const fu = followups[i];
            const stepBh = fu.business_hours !== undefined ? fu.business_hours : followupBusinessHours;
            const bhError = validateBusinessHours(stepBh);
            if (bhError) {
                return toast.error(`Etapa #${i + 1}: ${bhError}`);
            }
            if (!fu.template_name) {
                return toast.error(`Selecione o template para a etapa #${i + 1} de follow-up.`, {
                    duration: 5000,
                    icon: '⚠️',
                    style: { borderRadius: '15px', background: '#1e293b', color: '#fff', border: '1px solid rgba(255,255,255,0.1)' }
                });
            }
            if (mainTemplatesSet.has(fu.template_name)) {
                return toast.error(`A etapa #${i + 1} de follow-up não pode repetir o mesmo template do disparo inicial (${fu.template_name}).`);
            }
            if (usedFollowupTemplates.has(fu.template_name)) {
                return toast.error(`A etapa #${i + 1} de follow-up está repetindo o template "${fu.template_name}" de outra etapa.`);
            }
            usedFollowupTemplates.add(fu.template_name);

            if (fu.schedule_type === 'fixed' && !fu.scheduled_time) {
                return toast.error(`Defina a data e horário para a etapa #${i + 1} de follow-up.`, {
                    duration: 5000,
                    icon: '⚠️',
                    style: { borderRadius: '15px', background: '#1e293b', color: '#fff', border: '1px solid rgba(255,255,255,0.1)' }
                });
            }
            const fuTpl = templates.find(t => t.name === fu.template_name);
            const fuTplError = validateFollowupStepConfig(fu, fuTpl, `Etapa #${i + 1}`);
            if (fuTplError) {
                return toast.error(fuTplError);
            }
            const fuParams = { ...(fu.template_params || {}) };
            formattedFollowups.push({
                template_name: fu.template_name,
                language: fu.language || fuTpl?.language || 'pt_BR',
                schedule_type: fu.schedule_type || 'relative',
                relative_delay_hours: fu.schedule_type === 'fixed' ? null : (parseInt(fu.relative_delay_hours) || 24),
                scheduled_time: fu.schedule_type === 'fixed' && fu.scheduled_time ? new Date(fu.scheduled_time).toISOString() : null,
                button_actions: fu.button_actions && Object.keys(fu.button_actions).length > 0 ? fu.button_actions : null,
                stop_tags: stopTags || [],
                business_hours: stepBh?.enabled ? stepBh : null,
                components: fuTpl ? buildComponentsPayload(fuTpl, fuParams) : []
            });
        }
    }

    setIsSending(true);
    try {
        const vFilters = selectionMetadata?.variableFilters || {};

        let abTestConfigPayload = null;
        if (abTestEnabled) {
            const validAbVariants = (abVariants || [])
                .filter((v) => v && v.template_name)
                .slice(0, 4)
                .map((v, idx) => {
                    const tplObj = templates.find((t) => t.name === v.template_name);
                    const variantParams = { ...effectiveGlobalParams, ...(v.params || {}) };
                    return {
                        key: v.key || ['A', 'B', 'C', 'D'][idx],
                        template_name: v.template_name,
                        language: v.language || tplObj?.language || 'pt_BR',
                        category: tplObj?.category || 'MARKETING',
                        weight: Number(v.weight) || 0,
                        components: tplObj ? buildComponentsPayload(tplObj, variantParams) : [],
                    };
                });
            if (validAbVariants.length < 2) {
                setIsSending(false);
                return toast.error("O Teste A/B exige pelo menos 2 templates selecionados.");
            }
            const uniqueAbNames = new Set(validAbVariants.map((v) => v.template_name.toLowerCase()));
            if (uniqueAbNames.size !== validAbVariants.length) {
                setIsSending(false);
                return toast.error("Não é permitido repetir o mesmo template em variantes diferentes do Teste A/B.");
            }
            abTestConfigPayload = {
                enabled: true,
                variants: validAbVariants,
            };
        }

        const payload = {
            contacts_list: buildDeduplicatedPayloadContacts(finalContacts, selectedTemplateObj, templateParams, vFilters),
            exclusion_list: [...new Set([...exclusionList, ...(selectionMetadata?.tagExclusions || [])])],
            exclusion_tags: [...new Set([...configuredExclusionTags, ...(Array.isArray(selectedExclusionTag) ? selectedExclusionTag : (selectedExclusionTag ? [selectedExclusionTag] : []))])],
            exclusion_tag_mode: exclusionTagMode || 'OR',
            delay_seconds: delayUnit === 'minutes' ? delaySeconds * 60 : delaySeconds,
            concurrency_limit: concurrency,
            schedule_at: scheduledTime ? new Date(scheduledTime).toISOString() : new Date().toISOString(),
            max_dispatch_time: maxDispatchTime ? new Date(maxDispatchTime).toISOString() : null,
            chatwoot_label: selectedChatwootLabels,
            contact_labels: (selectedContactLabels || []).map(l => typeof l === 'object' ? l.value : l).filter(Boolean),
            template_name: selectedTemplate,
            template_category: selectedTemplateObj.category || 'MARKETING',
            language: selectedTemplateObj.language || 'pt_BR',
            components: buildComponentsPayload(selectedTemplateObj, effectiveGlobalParams),
            ab_test_config: abTestConfigPayload,
            abort_on_utility_to_marketing: Boolean(abortOnUtilityToMarketing),
            private_message: sendPrivateMessage ? privateMessageText : null,
            private_message_delay: privateMessageDelayUnit === 'minutes' ? privateMessageDelay * 60 : privateMessageDelay,
            private_message_concurrency: privateMessageConcurrency,
            button_actions: Object.keys(buttonActions).length > 0 ? buttonActions : null,
            followups: formattedFollowups.length > 0 ? formattedFollowups : null,
            is_dynamic_label: !!(scheduledTime && isDynamicLabel && (selectionMetadata?.mode === 'tag' || (selectedChatwootLabels && selectedChatwootLabels.length > 0))),
            dynamic_label_name: selectionMetadata?.tag || (selectedChatwootLabels && selectedChatwootLabels[0]) || null,
            invite_role: inviteConfig?.invite_role || 'aluno',
            invite_duration_hours: Number(inviteConfig?.invite_duration_hours || 0),
            invite_course_access: Array.isArray(inviteConfig?.invite_course_access) ? inviteConfig.invite_course_access : null,
            bussola_invite_role: inviteConfig?.bussola_invite_role || 'client',
            bussola_validity_type: inviteConfig?.bussola_validity_type || 'never',
            bussola_access_days: inviteConfig?.bussola_access_days ?? null,
            bussola_request_limit_mode: inviteConfig?.bussola_request_limit_mode || 'strict',
            bussola_max_total_requests: inviteConfig?.bussola_max_total_requests ?? null,
            bussola_daily_request_limit: inviteConfig?.bussola_daily_request_limit ?? null,
            bussola_allow_multiple_profiles: Boolean(inviteConfig?.bussola_allow_multiple_profiles),
            bussola_max_extra_profiles: inviteConfig?.bussola_allow_multiple_profiles
                ? (inviteConfig?.bussola_max_extra_profiles ?? null)
                : null
        };

        let res;
        if (isRecurring) {
            const isTagMode = selectionMetadata?.mode === 'tag';
            const rtPayload = { 
                ...payload, 
                frequency: recurrenceFrequency, 
                days_of_week: recurrenceDaysOfWeek, 
                day_of_month: recurrenceDayOfMonth ? [parseInt(recurrenceDayOfMonth)] : [], 
                scheduled_time: (recurrenceDaysOfWeek && recurrenceDaysOfWeek.length > 0) ? recurrenceDaysOfWeek[0].time : recurrenceTime, 
                is_active: Boolean(recurringIsActive),
                tag: isTagMode ? selectionMetadata.tag : null,
                contacts_list: payload.contacts_list
            };
            res = await fetchWithAuth(`${API_URL}/schedules/recurring`, { method: 'POST', body: JSON.stringify(rtPayload) }, activeClient.id);
        } else {
            res = await fetchWithAuth(`${API_URL}/bulk-send/schedule`, { method: 'POST', body: JSON.stringify(payload) }, activeClient.id);
        }

        if (res.ok) {
            toast.success(
                isRecurring && !recurringIsActive
                    ? "Disparo recorrente criado como pausado (sem disparar)!"
                    : "Disparo processado com sucesso!"
            );
            if (onSuccess) onSuccess();
            if (onViewChange) onViewChange(isRecurring ? 'recurring_schedules' : 'history');
        } else {
            const errData = await res.json();
            toast.error(errData.detail || "Falha ao processar disparo.");
        }
    } catch (error) {
        console.error("Erro no envio:", error);
        toast.error("Falha ao processar disparo.");
    } finally {
        setIsSending(false);
    }
};
