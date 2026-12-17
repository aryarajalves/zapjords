import React from 'react';

/**
 * Célula que mostra o nome do WhatsApp do contato ou por que não temos esse nome.
 */
export default function WhatsappNameCell({ info, isLoading }) {
    if (!info) {
        return isLoading ? (
            <span className="text-[10px] text-slate-500">Consultando...</span>
        ) : (
            <span className="text-[10px] text-slate-600 italic">Não verificado</span>
        );
    }

    if (info.status === 'found') {
        return (
            <span className="text-[11px] font-bold text-emerald-300" title="Nome salvo no chat (perfil do WhatsApp)">
                {info.name}
            </span>
        );
    }

    if (info.status === 'no_name') {
        return (
            <span
                className="text-[9.5px] font-black uppercase tracking-wider text-amber-300 bg-amber-500/10 px-2.5 py-1 rounded-lg border border-amber-500/30"
                title="O contato já escreveu, mas o perfil do WhatsApp não tem um nome utilizável"
            >
                Sem nome no WhatsApp
            </span>
        );
    }

    return (
        <span
            className="text-[9.5px] font-black uppercase tracking-wider text-rose-300 bg-rose-500/10 px-2.5 py-1 rounded-lg border border-rose-500/30"
            title="O contato nunca escreveu. A Meta só envia o nome do perfil quando o contato manda mensagem."
        >
            Nunca escreveu
        </span>
    );
}
