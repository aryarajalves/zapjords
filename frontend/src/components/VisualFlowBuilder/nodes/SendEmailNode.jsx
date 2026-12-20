import React, { useEffect, useMemo, useState } from 'react';
import { Handle, Position } from 'reactflow';
import { FiMail } from 'react-icons/fi';
import { useClient } from '../../../contexts/ClientContext';
import { fetchWithAuth } from '../../../AuthContext';
import { API_URL } from '../../../config';
import NodeHeader from '../components/NodeHeader';
import SearchableSelect from '../../../pages/Integrations/components/SearchableSelect';

const SendEmailNode = ({ id, data }) => {
    const { activeClient } = useClient();
    const [templates, setTemplates] = useState([]);
    const [loading, setLoading] = useState(true);

    const emailTemplateId = data.emailTemplateId ? String(data.emailTemplateId) : '';

    useEffect(() => {
        if (!activeClient) return;
        let cancelled = false;
        setLoading(true);
        fetchWithAuth(`${API_URL}/email/templates`, {}, activeClient.id)
            .then((res) => (res.ok ? res.json() : []))
            .then((list) => {
                if (!cancelled) setTemplates(Array.isArray(list) ? list : []);
            })
            .catch((err) => {
                console.error('Erro ao carregar templates de e-mail:', err);
                if (!cancelled) setTemplates([]);
            })
            .finally(() => {
                if (!cancelled) setLoading(false);
            });
        return () => {
            cancelled = true;
        };
    }, [activeClient]);

    const options = useMemo(
        () =>
            templates.map((t) => ({
                value: String(t.id),
                label: t.name,
            })),
        [templates]
    );

    const selectedTemplate = useMemo(
        () => templates.find((t) => String(t.id) === emailTemplateId) || null,
        [templates, emailTemplateId]
    );

    return (
        <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg border border-sky-200 dark:border-sky-800/70 w-[290px] overflow-visible">
            <Handle
                type="target"
                position={Position.Left}
                className="w-3 h-3 bg-sky-500 border-2 border-white dark:border-gray-800"
            />

            <NodeHeader
                icon={FiMail}
                title="Enviar E-mail"
                colorClass="bg-sky-50 dark:bg-sky-900/30 text-sky-600 dark:text-sky-400"
                onDelete={() => data.onDelete?.(id)}
                onSetStart={() => data.onSetStart?.(id)}
                onDuplicate={() => data.onDuplicate?.(id)}
                isStart={data.isStart}
            />

            <div className="p-3 space-y-2.5 text-xs">
                <div className="space-y-1">
                    <label className="text-[10px] font-bold uppercase text-gray-500 dark:text-gray-400">
                        Template de E-mail
                    </label>
                    <SearchableSelect
                        options={options}
                        value={emailTemplateId}
                        onChange={(val) => {
                            const tpl = templates.find((t) => String(t.id) === String(val));
                            data.onChange?.(id, {
                                emailTemplateId: val ? Number(val) : '',
                                emailTemplateName: tpl?.name || '',
                                emailSubject: tpl?.subject || '',
                            });
                        }}
                        placeholder={loading ? 'Carregando templates...' : 'Selecione um template...'}
                    />
                </div>

                {selectedTemplate && (
                    <div className="rounded-lg bg-sky-50/70 dark:bg-sky-950/30 border border-sky-100 dark:border-sky-900/50 px-2.5 py-2 space-y-0.5">
                        <span className="text-[10px] font-bold uppercase text-sky-700 dark:text-sky-300">
                            Assunto do template
                        </span>
                        <p className="text-[11px] text-gray-700 dark:text-gray-200 break-words">
                            {selectedTemplate.subject || '(sem assunto)'}
                        </p>
                    </div>
                )}

                <p className="text-[10px] text-gray-400 dark:text-gray-500 leading-snug">
                    Busca o e-mail na execução, em Contatos e no CRM. Respeita Contatos Bloqueados.
                </p>

                <div className="pt-2 border-t border-gray-100 dark:border-gray-700 space-y-2">
                    <div className="relative flex items-center justify-end pr-2 text-[11px] font-semibold text-emerald-600 dark:text-emerald-400">
                        <span>Enviado</span>
                        <Handle
                            type="source"
                            position={Position.Right}
                            id="sent"
                            style={{ right: -14, top: '50%' }}
                            className="w-3 h-3 bg-emerald-500 border-2 border-white dark:border-gray-800"
                        />
                    </div>
                    <div className="relative flex items-center justify-end pr-2 text-[11px] font-semibold text-amber-600 dark:text-amber-400">
                        <span>Sem e-mail</span>
                        <Handle
                            type="source"
                            position={Position.Right}
                            id="no_email"
                            style={{ right: -14, top: '50%' }}
                            className="w-3 h-3 bg-amber-500 border-2 border-white dark:border-gray-800"
                        />
                    </div>
                    <div className="relative flex items-center justify-end pr-2 text-[11px] font-semibold text-rose-600 dark:text-rose-400">
                        <span>Falhou</span>
                        <Handle
                            type="source"
                            position={Position.Right}
                            id="fail"
                            style={{ right: -14, top: '50%' }}
                            className="w-3 h-3 bg-rose-500 border-2 border-white dark:border-gray-800"
                        />
                    </div>
                </div>
            </div>
        </div>
    );
};

export default SendEmailNode;
