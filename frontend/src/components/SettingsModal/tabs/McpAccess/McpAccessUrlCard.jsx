import React from 'react';
import { FiCopy, FiGlobe } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { copyText } from './mcpAccessUtils';

// URL do servidor MCP do ZapVoice com botão de copiar
const McpAccessUrlCard = ({ mcpUrl }) => {
    const handleCopy = async () => {
        if (await copyText(mcpUrl)) toast.success('URL do MCP copiada!');
        else toast.error('Não foi possível copiar a URL.');
    };

    return (
        <div className="space-y-2">
            <h4 className="text-sm font-semibold text-gray-700 dark:text-gray-300 flex items-center gap-2">
                <FiGlobe className="text-indigo-500" /> URL do servidor
            </h4>
            <div className="flex items-center gap-2 bg-white dark:bg-[#1a2234] border border-indigo-500/20 p-2.5 rounded-xl font-mono text-xs text-gray-800 dark:text-white">
                <span data-testid="mcp-url" className="flex-1 break-all select-all">{mcpUrl}</span>
                <button
                    type="button"
                    onClick={handleCopy}
                    className="p-2 bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-600 dark:text-indigo-400 rounded-lg transition-all flex-shrink-0"
                    title="Copiar URL do MCP"
                    aria-label="Copiar URL do MCP"
                >
                    <FiCopy size={16} />
                </button>
            </div>
            <p className="text-[11px] text-gray-500 dark:text-gray-400">
                Transporte Streamable HTTP. Autenticação pelo cabeçalho <span className="font-mono">Authorization: Bearer zv_live_...</span> com uma chave MCP.
            </p>
        </div>
    );
};

export default McpAccessUrlCard;
