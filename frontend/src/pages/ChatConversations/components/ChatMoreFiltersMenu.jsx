import React, { useState, useRef, useEffect, useLayoutEffect } from 'react';
import { createPortal } from 'react-dom';
import { FiChevronDown } from 'react-icons/fi';

const MENU_WIDTH = 220;

// Botão "Mais opções" da barra de filtros do chat: abre um dropdown flutuante (portal)
// logo abaixo com os filtros que não cabem na barra.
export default function ChatMoreFiltersMenu({ tabs = [], activeFilterTab, onSelect }) {
    const [open, setOpen] = useState(false);
    const [pos, setPos] = useState(null);
    const triggerRef = useRef(null);
    const menuRef = useRef(null);

    const close = () => setOpen(false);
    const activeCount = tabs.filter(t => t.active).length;
    const hasSelectedTab = tabs.some(t => t.key === activeFilterTab);

    useLayoutEffect(() => {
        if (!open || !triggerRef.current) return;
        const rect = triggerRef.current.getBoundingClientRect();
        const menuHeight = menuRef.current?.offsetHeight || 160;
        const spaceBelow = window.innerHeight - rect.bottom;
        const top = spaceBelow < menuHeight + 12 ? Math.max(8, rect.top - menuHeight - 6) : rect.bottom + 6;
        const left = Math.max(8, Math.min(rect.left, window.innerWidth - MENU_WIDTH - 8));
        setPos({ top, left });
    }, [open]);

    useEffect(() => {
        if (!open) return undefined;
        const handleClickOutside = (e) => {
            if (menuRef.current?.contains(e.target) || triggerRef.current?.contains(e.target)) return;
            close();
        };
        const handleEscape = (e) => {
            if (e.key === 'Escape') close();
        };
        document.addEventListener('mousedown', handleClickOutside);
        document.addEventListener('keydown', handleEscape);
        window.addEventListener('scroll', close, true);
        window.addEventListener('resize', close);
        return () => {
            document.removeEventListener('mousedown', handleClickOutside);
            document.removeEventListener('keydown', handleEscape);
            window.removeEventListener('scroll', close, true);
            window.removeEventListener('resize', close);
        };
    }, [open]);

    const menu = open
        ? createPortal(
            <div
                ref={menuRef}
                role="menu"
                data-testid="chat-more-filters-menu"
                style={{ top: pos?.top ?? -9999, left: pos?.left ?? -9999, width: MENU_WIDTH }}
                className="fixed z-[9999] p-1.5 rounded-xl border border-gray-200 dark:border-white/10 bg-white/95 dark:bg-[#0f172a]/95 backdrop-blur-xl shadow-2xl shadow-black/20 flex flex-col gap-0.5"
            >
                {tabs.map(t => (
                    <button
                        key={t.key}
                        type="button"
                        role="menuitem"
                        data-testid={`filter-tab-${t.key}`}
                        onClick={() => {
                            close();
                            onSelect(t.key);
                        }}
                        className={`w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold rounded-lg transition-colors text-left ${
                            activeFilterTab === t.key
                                ? 'bg-blue-600 text-white'
                                : t.active
                                ? 'text-blue-600 dark:text-blue-400 bg-blue-500/10 hover:bg-blue-500/20'
                                : 'text-gray-700 dark:text-gray-200 hover:bg-blue-50 dark:hover:bg-blue-900/20 hover:text-blue-600'
                        }`}
                    >
                        <t.icon size={14} className="shrink-0" />
                        <span className="flex-1 truncate">{t.label}</span>
                        {t.active && <span className="w-2 h-2 rounded-full bg-blue-500 shrink-0" />}
                    </button>
                ))}
            </div>,
            document.body
        )
        : null;

    return (
        <>
            <button
                ref={triggerRef}
                type="button"
                data-testid="filter-more-options"
                onClick={() => setOpen(prev => !prev)}
                aria-haspopup="menu"
                aria-expanded={open}
                className={`relative shrink-0 flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold border whitespace-nowrap transition-all ${
                    open || hasSelectedTab
                        ? 'bg-blue-600 text-white border-blue-500 shadow-sm'
                        : activeCount > 0
                        ? 'bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/35 hover:border-blue-500/50'
                        : 'bg-white dark:bg-[#1e293b] text-gray-500 dark:text-gray-400 border-gray-200 dark:border-white/5 hover:border-gray-300 dark:hover:border-white/10'
                }`}
            >
                <span>{activeCount > 0 ? `Mais opções (${activeCount})` : 'Mais opções'}</span>
                <FiChevronDown size={12} className={`shrink-0 transition-transform ${open ? 'rotate-180' : ''}`} />
            </button>
            {menu}
        </>
    );
}
