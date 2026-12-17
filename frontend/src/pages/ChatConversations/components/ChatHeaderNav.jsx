import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { FiMessageSquare, FiX, FiHome, FiClock, FiLayers, FiUsers, FiGlobe, FiTrello, FiTag, FiMoreHorizontal } from 'react-icons/fi';

const NAV_SHORTCUTS = [
    { view: 'webhook_integrations', label: 'Integração Webhook', icon: FiGlobe, roles: ['super_admin', 'admin', 'premium'] },
    { view: 'bulk_sender', label: 'Disparo em Massa', icon: FiHome, roles: ['super_admin', 'admin', 'premium', 'vendedor'] },
    { view: 'history',     label: 'Histórico de Disparos', icon: FiClock, roles: ['super_admin', 'admin', 'premium', 'user', 'vendedor'] },
    { view: 'funnels',     label: 'Funis', icon: FiLayers, roles: ['super_admin', 'admin', 'premium'] },
    { view: 'sales_kanban', label: 'Kanban', icon: FiTrello, roles: ['super_admin', 'admin', 'premium', 'user', 'vendedor'] },
    { view: 'leads',       label: 'Contatos', icon: FiUsers, roles: ['super_admin', 'admin', 'premium', 'vendedor'] },
];

export default function ChatHeaderNav({ activeClient, user, onClose, onNavigate, onOpenAutoTagRules }) {
    const userRole = user?.role || 'user';
    const visibleShortcuts = NAV_SHORTCUTS.filter(s => s.roles.includes(userRole));
    const canManageRules = ['super_admin', 'admin', 'premium'].includes(userRole);
    const [menuOpen, setMenuOpen] = useState(false);
    const [coords, setCoords] = useState({ bottom: 0, right: 0 });
    const moreBtnRef = useRef(null);

    useEffect(() => {
        if (!menuOpen) return undefined;
        const onKey = (e) => {
            if (e.key === 'Escape') setMenuOpen(false);
        };
        window.addEventListener('keydown', onKey);
        return () => window.removeEventListener('keydown', onKey);
    }, [menuOpen]);

    const toggleMenu = () => {
        if (!menuOpen && moreBtnRef.current) {
            const rect = moreBtnRef.current.getBoundingClientRect();
            setCoords({ bottom: rect.bottom, right: rect.right });
        }
        setMenuOpen((prev) => !prev);
    };

    const handleShortcutClick = (s) => {
        setMenuOpen(false);
        if (s.view === 'bulk_sender' && onClose) {
            onClose();
        } else if (onNavigate) {
            onNavigate(s.view);
        }
    };

    return (
        <div
            data-testid="chat-header-nav"
            className="min-h-[3.5rem] sm:h-16 py-1.5 sm:py-0 border-b border-gray-200 dark:border-white/5 flex items-center justify-between gap-2 sm:gap-4 px-3 sm:px-6 bg-white dark:bg-[#1e293b] shrink-0 overflow-hidden"
        >
            <div className="flex items-center gap-2 sm:gap-3 min-w-0 flex-1 overflow-hidden">
                <div className="w-7 h-7 sm:w-8 sm:h-8 rounded-lg bg-blue-500/10 flex items-center justify-center text-blue-500 animate-pulse shrink-0">
                    <FiMessageSquare size={16} className="sm:w-[18px] sm:h-[18px]" />
                </div>
                <div className="min-w-0 overflow-hidden">
                    <h2 className="text-xs sm:text-sm font-bold text-gray-800 dark:text-white tracking-tight truncate">Painel de Atendimento</h2>
                    {activeClient && <p className="text-[10px] text-gray-500 truncate">Cliente: {activeClient.name}</p>}
                </div>
            </div>
            <div className="flex items-center gap-2 sm:gap-3 shrink-0">
                {canManageRules && onOpenAutoTagRules && (
                    <button
                        type="button"
                        data-testid="chat-header-auto-tag-rules-btn"
                        onClick={onOpenAutoTagRules}
                        title="Regras Automáticas de Etiquetagem"
                        className="flex items-center gap-1.5 px-2.5 sm:px-3 py-1.5 bg-blue-500/15 hover:bg-blue-500/25 text-blue-400 border border-blue-500/30 rounded-xl transition-colors duration-150 text-xs font-bold cursor-pointer shrink-0 select-none"
                    >
                        <FiTag size={14} />
                        <span className="hidden sm:inline">Regras</span>
                    </button>
                )}
                {visibleShortcuts.length > 0 && (
                    <>
                        <button
                            ref={moreBtnRef}
                            type="button"
                            data-testid="chat-header-more-options-btn"
                            onClick={toggleMenu}
                            title="Mais opções"
                            aria-haspopup="menu"
                            aria-expanded={menuOpen}
                            className={`flex items-center gap-1.5 px-2.5 sm:px-3 py-1.5 border rounded-xl transition-colors duration-150 text-xs font-semibold cursor-pointer shrink-0 select-none ${menuOpen ? 'bg-blue-500/10 text-blue-500 border-blue-500/30' : 'bg-gray-100 dark:bg-white/5 hover:bg-blue-500/10 text-gray-600 dark:text-gray-300 hover:text-blue-500 border-transparent'}`}
                        >
                            <FiMoreHorizontal size={14} />
                            <span className="hidden sm:inline">Mais opções</span>
                        </button>

                        {menuOpen && createPortal(
                            <>
                                <div className="fixed inset-0 z-[99999]" onClick={() => setMenuOpen(false)} />
                                <div
                                    role="menu"
                                    data-testid="chat-header-more-options-menu"
                                    className="fixed bg-white dark:bg-[#0f172a] border border-gray-100 dark:border-white/5 rounded-xl shadow-2xl z-[100000] p-1.5"
                                    style={{
                                        right: Math.max(8, window.innerWidth - coords.right),
                                        top: coords.bottom + 6,
                                        minWidth: 210,
                                        maxWidth: 'calc(100vw - 16px)',
                                    }}
                                >
                                    {visibleShortcuts.map((s) => {
                                        const Icon = s.icon;
                                        return (
                                            <button
                                                key={s.view}
                                                type="button"
                                                role="menuitem"
                                                onClick={() => handleShortcutClick(s)}
                                                className="w-full px-2.5 py-2 text-xs font-semibold rounded-lg cursor-pointer flex items-center gap-2.5 text-left text-gray-700 dark:text-gray-200 hover:bg-blue-500/10 hover:text-blue-500 transition-colors"
                                            >
                                                <Icon size={14} />
                                                {s.label}
                                            </button>
                                        );
                                    })}
                                </div>
                            </>,
                            document.body
                        )}
                    </>
                )}
                {onClose && (
                    <button
                        type="button"
                        data-testid="chat-header-close-nav-btn"
                        onClick={onClose}
                        title="Fechar painel de atendimento"
                        aria-label="Fechar painel de atendimento"
                        className="w-7 h-7 sm:w-8 sm:h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-red-500 hover:bg-red-500/10 transition-colors duration-150 shrink-0 cursor-pointer select-none relative z-10"
                    >
                        <FiX size={18} />
                    </button>
                )}
            </div>
        </div>
    );
}
