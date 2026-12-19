import React, { useState } from 'react';
import { FiActivity, FiCheckSquare, FiKey, FiLink, FiShield } from 'react-icons/fi';
import useMcpAccess from './useMcpAccess';
import useMcpDispatchApprovals from './useMcpDispatchApprovals';
import { buildMcpUrl } from './mcpAccessUtils';
import { API_URL, WEBHOOK_BASE_URL } from '../../../../config';
import McpAccessUrlCard from './McpAccessUrlCard';
import McpAccessKeyForm from './McpAccessKeyForm';
import McpAccessKeyList from './McpAccessKeyList';
import McpAccessUsageLog from './McpAccessUsageLog';
import McpAccessConfigExample from './McpAccessConfigExample';
import McpDispatchApprovals from './McpDispatchApprovals';

const SECTIONS = [
    { id: 'connection', label: 'Conexão', icon: FiLink },
    { id: 'keys', label: 'Chaves', icon: FiKey },
    { id: 'approvals', label: 'Aprovações', icon: FiCheckSquare },
    { id: 'usage', label: 'Registro de uso', icon: FiActivity },
];

// Seção "Acesso via MCP (ZapVoice como servidor)" organizada em sub-abas internas
const McpAccessPanel = ({ user, activeClient }) => {
    const mcp = useMcpAccess({ user, activeClient });
    const mcpUrl = buildMcpUrl(mcp.publicBaseUrl || WEBHOOK_BASE_URL || API_URL);
    const approvals = useMcpDispatchApprovals({ user, activeClient });
    const [section, setSection] = useState('connection');

    const openSection = (id) => {
        setSection(id);
        if (id === 'approvals') approvals.loadDrafts();
    };
    const activeKeys = mcp.keys.filter((k) => k.is_active && !k.is_expired).length;

    const badge = (id) => {
        if (id === 'keys' && activeKeys > 0) return activeKeys;
        if (id === 'approvals' && approvals.pendingCount > 0) return approvals.pendingCount;
        if (id === 'usage' && mcp.usage.length > 0) return mcp.usage.length;
        return null;
    };

    return (
        <div className="space-y-5">
            <div className="flex gap-3 bg-indigo-500/10 border border-indigo-500/20 rounded-2xl p-4">
                <FiShield className="text-indigo-500 flex-shrink-0 mt-0.5" size={18} />
                <p className="text-xs text-gray-600 dark:text-gray-300 leading-relaxed">
                    Permita que outras IAs e sistemas consultem o ZapVoice via MCP. Cada chave acessa só os escopos marcados e
                    apenas os dados desta empresa. Disparos em massa preparados por IA viram rascunhos e só são enviados após a sua
                    aprovação na aba Aprovações (ou pela confirmação automática da chave, se você ligar).
                </p>
            </div>

            <div role="tablist" aria-label="Seções do acesso via MCP" className="flex flex-wrap items-center gap-2">
                {SECTIONS.map(({ id, label, icon }) => {
                    const Icon = icon;
                    const active = section === id;
                    const count = badge(id);
                    return (
                        <button
                            key={id}
                            type="button"
                            role="tab"
                            aria-selected={active}
                            onClick={() => openSection(id)}
                            className={`px-3.5 py-2 text-xs font-bold rounded-xl border transition cursor-pointer flex items-center gap-1.5 ${
                                active
                                    ? 'bg-indigo-600/20 text-indigo-400 border-indigo-500/40'
                                    : 'bg-white/5 text-gray-500 dark:text-gray-400 border-transparent hover:text-gray-200'
                            }`}
                        >
                            <Icon size={13} /> {label}
                            {count !== null && (
                                <span className={`ml-0.5 px-1.5 rounded-full text-[10px] ${active ? 'bg-indigo-500/30' : 'bg-gray-500/20'}`}>{count}</span>
                            )}
                        </button>
                    );
                })}
            </div>

            <div role="tabpanel" aria-label={SECTIONS.find((s) => s.id === section)?.label} className="space-y-6">
                {section === 'connection' && (
                    <>
                        <McpAccessUrlCard mcpUrl={mcpUrl} />
                        <McpAccessConfigExample mcpUrl={mcpUrl} />
                    </>
                )}
                {section === 'keys' && (
                    <>
                        <McpAccessKeyForm
                            catalog={mcp.catalog}
                            creating={mcp.creating}
                            createdKey={mcp.createdKey}
                            onCreate={mcp.createKey}
                            onDismissCreated={() => mcp.setCreatedKey(null)}
                        />
                        <McpAccessKeyList
                            keys={mcp.keys}
                            catalog={mcp.catalog}
                            loading={mcp.loading}
                            revokingId={mcp.revokingId}
                            onRevoke={mcp.revokeKey}
                            savingKeyId={mcp.savingKeyId}
                            onUpdate={mcp.updateKey}
                        />
                    </>
                )}
                {section === 'approvals' && (
                    <McpDispatchApprovals
                        drafts={approvals.drafts}
                        loading={approvals.loading}
                        busyId={approvals.busyId}
                        onReload={approvals.loadDrafts}
                        onApprove={approvals.approve}
                        onReject={approvals.reject}
                    />
                )}
                {section === 'usage' && (
                    <McpAccessUsageLog usage={mcp.usage} loading={mcp.loading} onReload={mcp.reload} />
                )}
            </div>
        </div>
    );
};

export default McpAccessPanel;
