import React from 'react';
import { FiCode, FiCopy } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { buildConfigExample, copyText } from './mcpAccessUtils';

// Exemplo de configuração JSON para clientes MCP (sempre com chave de exemplo)
const McpAccessConfigExample = ({ mcpUrl }) => {
    const example = buildConfigExample(mcpUrl);

    const handleCopy = async () => {
        if (await copyText(example)) toast.success('Exemplo copiado!');
        else toast.error('Não foi possível copiar o exemplo.');
    };

    return (
        <div className="space-y-2">
            <div className="flex items-center justify-between">
                <h4 className="text-sm font-semibold text-gray-700 dark:text-gray-300 flex items-center gap-2">
                    <FiCode className="text-indigo-500" /> Exemplo de configuração
                </h4>
                <button type="button" onClick={handleCopy} className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 flex items-center gap-1 hover:underline">
                    <FiCopy size={12} /> Copiar
                </button>
            </div>
            <pre data-testid="mcp-config-example" className="bg-gray-900 text-gray-100 text-xs rounded-2xl p-4 overflow-x-auto">{example}</pre>
            <p className="text-[11px] text-gray-500 dark:text-gray-400">
                Substitua <span className="font-mono">zv_live_SUA_CHAVE_AQUI</span> pela chave MCP criada acima. Transporte: Streamable HTTP.
            </p>
        </div>
    );
};

export default McpAccessConfigExample;
