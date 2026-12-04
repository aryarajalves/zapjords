import React from 'react';
import useMcpAccess from './useMcpAccess';
import { buildMcpUrl } from './mcpAccessUtils';
import { API_URL } from '../../../../config';
import McpAccessUrlCard from './McpAccessUrlCard';
import McpAccessKeyForm from './McpAccessKeyForm';
import McpAccessKeyList from './McpAccessKeyList';
import McpAccessUsageLog from './McpAccessUsageLog';
import McpAccessConfigExample from './McpAccessConfigExample';

// Seção "Acesso via MCP (ZapVoice como servidor)" das Configurações
const McpAccessPanel = ({ user, activeClient }) => {
    const mcp = useMcpAccess({ user, activeClient });
    const mcpUrl = buildMcpUrl(API_URL);

    return (
        <div className="space-y-6">
            <McpAccessUrlCard mcpUrl={mcpUrl} />
            <McpAccessKeyForm
                catalog={mcp.catalog}
                creating={mcp.creating}
                createdKey={mcp.createdKey}
                onCreate={mcp.createKey}
                onDismissCreated={() => mcp.setCreatedKey(null)}
            />
            <McpAccessKeyList keys={mcp.keys} loading={mcp.loading} revokingId={mcp.revokingId} onRevoke={mcp.revokeKey} />
            <McpAccessConfigExample mcpUrl={mcpUrl} />
            <McpAccessUsageLog usage={mcp.usage} loading={mcp.loading} onReload={mcp.reload} />
        </div>
    );
};

export default McpAccessPanel;
