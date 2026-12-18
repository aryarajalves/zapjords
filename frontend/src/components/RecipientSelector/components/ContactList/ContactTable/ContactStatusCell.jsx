import React from 'react';
import { FiSlash, FiLock, FiCheckCircle, FiUserPlus } from 'react-icons/fi';

const ICON_BASE = 'w-7 h-7 rounded-full inline-flex items-center justify-center border';

// Status compacto: ícone colorido (com tooltip) + pontinho da janela de 24h
const ContactStatusCell = ({ contact, isExcluded = false, onUnblock }) => {
    const c = contact;

    let statusIcon;
    if (isExcluded) {
        statusIcon = (
            <span className={`${ICON_BASE} text-amber-400 bg-amber-500/15 border-amber-500/30`} title="Filtro de exclusão: não recebe o disparo">
                <FiSlash size={13} />
            </span>
        );
    } else if (c.is_blocked) {
        const isTemporary = Boolean(c.is_resting);
        statusIcon = (
            <button
                type="button"
                data-no-drag="true"
                onClick={() => onUnblock && onUnblock(c.phone, isTemporary)}
                className={`${ICON_BASE} ${
                    isTemporary
                        ? 'text-amber-400 bg-amber-500/15 border-amber-500/40 hover:bg-amber-500/25'
                        : 'text-red-400 bg-red-500/10 border-red-500/30 hover:bg-red-500/25'
                } hover:scale-110 active:scale-95 transition-all cursor-pointer`}
                title={
                    isTemporary
                        ? 'Bloqueio temporário (Descanso): clique para desbloquear'
                        : 'Bloqueio permanente: clique para desbloquear'
                }
                aria-label={isTemporary ? 'Desbloquear bloqueio temporário' : 'Desbloquear contato'}
            >
                <FiLock size={13} />
            </button>
        );
    } else if (c.status === 'pending') {
        statusIcon = (
            <span className="w-7 h-7 inline-flex items-center justify-center" title="Validando...">
                <span className="w-2 h-2 rounded-full bg-slate-600 animate-pulse"></span>
            </span>
        );
    } else if (c.status === 'verified') {
        statusIcon = (
            <span className={`${ICON_BASE} text-blue-400 bg-blue-500/10 border-blue-500/30`} title="Cadastrado">
                <FiCheckCircle size={13} />
            </span>
        );
    } else {
        statusIcon = (
            <span className={`${ICON_BASE} text-purple-400 bg-purple-500/10 border-purple-500/30`} title="Novo contato">
                <FiUserPlus size={13} />
            </span>
        );
    }

    let windowDot;
    if (c.status === 'verified' && c.window_open) {
        windowDot = <span className="w-2.5 h-2.5 rounded-full bg-green-500 animate-pulse shadow-[0_0_8px_rgba(34,197,94,0.6)]" title="Janela de 24h aberta"></span>;
    } else if (c.status === 'verified') {
        windowDot = <span className="w-2.5 h-2.5 rounded-full bg-red-500/80" title="Janela de 24h fechada"></span>;
    } else {
        windowDot = <span className="w-2.5 h-2.5 rounded-full bg-slate-700" title="Janela de 24h: sem informação"></span>;
    }

    return (
        <div className="flex items-center justify-center gap-2.5">
            {statusIcon}
            {windowDot}
        </div>
    );
};

export default ContactStatusCell;
