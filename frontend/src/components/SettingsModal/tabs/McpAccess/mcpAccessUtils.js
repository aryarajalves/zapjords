// Utilitários da seção "Acesso via MCP (ZapVoice como servidor)"

// Opções de validade da chave (em dias). null = sem expiração.
export const EXPIRATION_OPTIONS = [
    { value: '30', label: '30 dias' },
    { value: '90', label: '90 dias' },
    { value: '180', label: '180 dias' },
    { value: '365', label: '1 ano' },
    { value: '', label: 'Sem expiração' },
];

// Monta a URL pública do MCP a partir da URL da API (remove o sufixo /api)
export const buildMcpUrl = (apiUrl) => {
    const base = String(apiUrl || '').replace(/\/+$/, '').replace(/\/api$/, '');
    if (base) return `${base}/mcp`;
    if (typeof window !== 'undefined') return `${window.location.origin}/mcp`;
    return '/mcp';
};

// Agrupa o catálogo de escopos por grupo, preservando a ordem do backend
export const groupScopes = (catalog = []) => {
    const groups = [];
    const index = {};
    catalog.forEach((item) => {
        const name = item.grupo || 'Outros';
        if (index[name] === undefined) {
            index[name] = groups.length;
            groups.push({ name, scopes: [] });
        }
        groups[index[name]].scopes.push(item);
    });
    return groups;
};

// Exemplo de configuração para clientes MCP (Claude Desktop/Code, Cursor, etc.)
export const buildConfigExample = (mcpUrl, token = 'zv_live_SUA_CHAVE_AQUI') => JSON.stringify({
    mcpServers: {
        zapvoice: {
            type: 'http',
            url: mcpUrl,
            headers: {
                Authorization: `Bearer ${token}`,
            },
        },
    },
}, null, 2);

export const formatDateTime = (value) => {
    if (!value) return '—';
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return '—';
    return d.toLocaleString('pt-BR', {
        day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
    });
};

export const copyText = async (text) => {
    if (!text) return false;
    try {
        await navigator.clipboard.writeText(text);
        return true;
    } catch {
        return false;
    }
};
