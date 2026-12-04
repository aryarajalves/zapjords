import React from 'react';
import { FiCopy, FiGlobe } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { copyText } from './mcpAccessUtils';

// Exibe a URL do servidor MCP do ZapVoice com botão de copiar
const McpAccessUrlCard = ({ mcpUrl }) => {
    const handleCopy = async () => {
        if (await copyText(mcpUrl)) toast.success('URL do MCP copiada!');
        else toast.error('Não foi possível copiar a URL.');
    };

    return (
        <div className="bg-indigo-500/10 border border-indigo-500/20 rounded-2xl p-4 space-y-3">
            <div>
                <h3 className="text-sm font-bold text-indigo-600 dark:text-indigo-400 flex items-center gap-2">
                    <FiGlobe /> Acesso via MCP (ZapVoice como servidor)
                </h3>
                <p className="text-xs text-gray-600 dark:text-gray-300 mt-1 leading-relaxed">
                    Permita que outras IAs e sistemas (Claude, Cursor, agentes próprios) consultem o ZapVoice pelo
                    protocolo MCP. Cada chave só acessa os escopos marcados e apenas os dados desta empresa.
                    Nenhuma ferramenta envia mensagens para contatos.
                </p>
            </div>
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
        </div>
    );
};

export default McpAccessUrlCard;
