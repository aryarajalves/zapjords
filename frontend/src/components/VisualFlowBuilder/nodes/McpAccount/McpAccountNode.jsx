import React from 'react';
import { Handle, Position } from 'reactflow';
import { FiUserPlus, FiLoader } from 'react-icons/fi';

import NodeHeader from '../../components/NodeHeader';
import VariableSelector from '../../components/VariableSelector';
import useMcpAccountData, { PLATFORM_CONFIG, COMMUNITY_DURATION_OPTIONS, BUSSOLA_DAYS_OPTIONS, normalizeCourseAccess } from './useMcpAccountData';

const inputClass = 'nodrag nopan w-full text-xs p-2 border rounded bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100 shadow-sm focus:ring-2 focus:ring-violet-500 outline-none';
const labelClass = 'text-[10px] font-bold text-gray-400 uppercase block';

const FieldWithVars = ({ label, value, placeholder, onChange }) => (
    <div>
        <div className="flex justify-between items-center mb-1">
            <label className={labelClass}>{label}</label>
            <VariableSelector onSelect={(v) => onChange(`${value || ''}${v}`)} />
        </div>
        <input type="text" className={inputClass} placeholder={placeholder} value={value || ''} onChange={(e) => onChange(e.target.value)} />
    </div>
);

const McpAccountNode = ({ id, data, platform }) => {
    const cfg = PLATFORM_CONFIG[platform];
    const serverId = data.serverId || '';
    const prefix = (data.variablePrefix || cfg.defaultPrefix).trim() || cfg.defaultPrefix;
    const courseAccess = normalizeCourseAccess(data);
    const findAccess = (courseId) => courseAccess.find((c) => String(c.course_id) === String(courseId));
    const { servers, loadingServers, courses, loadingCourses } = useMcpAccountData(platform, serverId);
    const update = (patch) => data.onChange(id, patch);

    const toggleCourse = (courseId) => {
        const next = findAccess(courseId)
            ? courseAccess.filter((c) => String(c.course_id) !== String(courseId))
            : [...courseAccess, { course_id: courseId, access_duration: 'lifetime' }];
        update({ courseAccess: next });
    };

    const setCourseDuration = (courseId, duration) => {
        update({ courseAccess: courseAccess.map((c) => (String(c.course_id) === String(courseId) ? { ...c, access_duration: duration } : c)) });
    };

    return (
        <div className="px-4 py-3 shadow-lg rounded-2xl bg-white dark:bg-gray-800 border-2 border-violet-500 min-w-[320px] max-w-[360px]">
            <Handle type="target" position={Position.Left} className="w-3 h-3 bg-violet-500" />

            <NodeHeader
                label={cfg.label}
                icon={FiUserPlus}
                colorClass="bg-violet-100 dark:bg-violet-900/40 text-violet-600 dark:text-violet-400"
                onDelete={() => data.onDelete(id)}
                onDuplicate={() => data.onDuplicate(id)}
                isStart={data.isStart}
                onSetStart={() => data.onSetStart(id, cfg.nodeType)}
            />

            <div className="space-y-3">
                <div>
                    <label className={`${labelClass} mb-1`}>Servidor MCP</label>
                    <select
                        className={`${inputClass} font-semibold`}
                        value={serverId}
                        disabled={loadingServers}
                        onChange={(e) => update({ serverId: e.target.value ? Number(e.target.value) : '', courseAccess: [] })}
                    >
                        <option value="">{loadingServers ? 'Carregando...' : 'Selecione o servidor'}</option>
                        {servers.map((srv) => <option key={srv.id} value={srv.id}>{srv.name}</option>)}
                    </select>
                    {!loadingServers && servers.length === 0 && (
                        <p className="text-[10px] text-amber-500 mt-1">Nenhum servidor com a tool "{cfg.createTool}". Sincronize as ferramentas em Configurações → MCP.</p>
                    )}
                </div>

                <p className="text-[9px] text-gray-400 leading-relaxed">Nome, e-mail e WhatsApp são preenchidos automaticamente com os dados do contato.</p>

                {platform === 'comunidade' ? (
                    <div>
                            <label className={`${labelClass} mb-1`}>Cursos liberados</label>
                            <div className="nodrag space-y-1.5 max-h-[180px] overflow-y-auto premium-scrollbar pr-1">
                                {loadingCourses && <p className="text-[10px] text-gray-400 flex items-center gap-1"><FiLoader className="animate-spin" /> Carregando cursos...</p>}
                                {!loadingCourses && !serverId && <p className="text-[10px] text-gray-400 italic">Escolha o servidor para listar os cursos.</p>}
                                {!loadingCourses && serverId && courses.length === 0 && <p className="text-[10px] text-gray-400 italic">Nenhum curso encontrado.</p>}
                                {courses.map((c) => {
                                    const access = findAccess(c.id);
                                    return (
                                        <div key={c.id} className="flex items-center gap-2">
                                            <label className="flex items-center gap-2 text-[11px] text-gray-700 dark:text-gray-300 cursor-pointer flex-1 min-w-0">
                                                <input type="checkbox" checked={Boolean(access)} onChange={() => toggleCourse(c.id)} />
                                                <span className="truncate">{c.title}</span>
                                            </label>
                                            {access && (
                                                <select
                                                    aria-label={`Prazo de ${c.title}`}
                                                    className="nodrag nopan text-[10px] border rounded px-1 py-0.5 bg-gray-50 dark:bg-gray-900 text-gray-700 dark:text-gray-300 font-semibold outline-none focus:ring-2 focus:ring-violet-500"
                                                    value={access.access_duration || 'lifetime'}
                                                    onChange={(e) => setCourseDuration(c.id, e.target.value)}
                                                >
                                                    {COMMUNITY_DURATION_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                                                </select>
                                            )}
                                        </div>
                                    );
                                })}
                            </div>
                    </div>
                ) : (
                    <div>
                        <label className={`${labelClass} mb-1`}>Tempo de acesso</label>
                        <select aria-label="Tempo de acesso" className={`${inputClass} font-semibold`} value={String(data.accessDays || '')} onChange={(e) => update({ accessDays: e.target.value })}>
                            {BUSSOLA_DAYS_OPTIONS.map((o) => <option key={o.label} value={o.value}>{o.label}</option>)}
                        </select>
                    </div>
                )}

                <FieldWithVars label="Link de acesso (login)" value={data.accessUrl} placeholder="https://..." onChange={(v) => update({ accessUrl: v })} />

                <div>
                    <label className={`${labelClass} mb-1`}>Prefixo das variáveis</label>
                    <input type="text" className={inputClass} placeholder={cfg.defaultPrefix} value={data.variablePrefix || ''} onChange={(e) => update({ variablePrefix: e.target.value.replace(/[^a-zA-Z0-9_]/g, '') })} />
                    <p className="text-[9px] text-gray-400 mt-1 leading-relaxed">
                        Use nas próximas mensagens: {`{{${prefix}.email}}`}, {`{{${prefix}.senha}}`}, {`{{${prefix}.link}}`}, {`{{${prefix}.ja_existia}}`}, {`{{${prefix}.link_redefinicao}}`}.
                        Se a conta já existir, segue pela saída "Já existe" (ou Sucesso, se ela não estiver ligada), com a senha vazia e o link de redefinição.
                    </p>
                </div>

                <div className="h-px bg-gray-100 dark:bg-gray-700 my-2"></div>
                <div className="flex flex-col gap-2 mt-2">
                    <div className="flex items-center justify-between bg-green-50 dark:bg-green-900/20 p-2 rounded-lg relative border border-green-100 dark:border-green-900 shadow-sm">
                        <span className="text-[11px] font-black text-green-700 dark:text-green-400 uppercase">✅ Sucesso</span>
                        <Handle id="success" type="source" position={Position.Right} className="w-3 h-3 bg-green-500 !-right-2" />
                    </div>
                    <div className="flex items-center justify-between bg-amber-50 dark:bg-amber-900/20 p-2 rounded-lg relative border border-amber-100 dark:border-amber-900 shadow-sm">
                        <span className="text-[11px] font-black text-amber-700 dark:text-amber-400 uppercase" title="Sem nada ligado aqui, segue por Sucesso">🔁 Já existe</span>
                        <Handle id="exists" type="source" position={Position.Right} className="w-3 h-3 bg-amber-500 !-right-2" />
                    </div>
                    <div className="flex items-center justify-between bg-red-50 dark:bg-red-900/20 p-2 rounded-lg relative border border-red-100 dark:border-red-900 shadow-sm">
                        <span className="text-[11px] font-black text-red-700 dark:text-red-400 uppercase">❌ Falha</span>
                        <Handle id="fail" type="source" position={Position.Right} className="w-3 h-3 bg-red-500 !-right-2" />
                    </div>
                </div>
            </div>
        </div>
    );
};

export const CommunityAccountNode = (props) => <McpAccountNode {...props} platform="comunidade" />;
export const BussolaAccountNode = (props) => <McpAccountNode {...props} platform="bussola" />;

export default McpAccountNode;
