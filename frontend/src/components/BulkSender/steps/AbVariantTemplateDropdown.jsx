import React, { useState, useRef, useEffect, useLayoutEffect, useMemo } from 'react';
import { createPortal } from 'react-dom';
import { FiSearch, FiChevronDown } from 'react-icons/fi';

const MENU_GAP = 6;
const MENU_MIN_WIDTH = 400;
const VIEWPORT_MARGIN = 8;

export const MEDIA_ICONS = {
    IMAGE: '🖼️',
    VIDEO: '🎬',
    DOCUMENT: '📄',
};

function getHeaderMediaFormat(tpl) {
    const header = tpl?.components?.find((c) => c.type === 'HEADER');
    if (header && ['IMAGE', 'VIDEO', 'DOCUMENT'].includes(header.format)) {
        return header.format;
    }
    return null;
}

export function getTemplateVariableLabels(tpl) {
    if (!tpl || !Array.isArray(tpl.components)) return [];
    const seen = new Set();
    const labels = [];
    const regex = /\{\{\s*([^}]+?)\s*\}\}/g;

    const addLabel = (rawKey) => {
        const clean = String(rawKey || '').trim();
        if (!clean || seen.has(clean)) return;
        seen.add(clean);
        labels.push(`{{${clean}}}`);
    };

    for (const comp of tpl.components) {
        const compType = String(comp?.type || '').toUpperCase();
        if (compType === 'HEADER' && comp.format === 'TEXT' && comp.text) {
            let m;
            while ((m = regex.exec(comp.text)) !== null) {
                addLabel(m[1]);
            }
        } else if (compType === 'BODY' && comp.text) {
            let m;
            while ((m = regex.exec(comp.text)) !== null) {
                addLabel(m[1]);
            }
        } else if (compType === 'BUTTONS' && Array.isArray(comp.buttons)) {
            comp.buttons.forEach((btn, idx) => {
                if (btn?.type === 'URL' && btn?.url && btn.url.includes('{{')) {
                    addLabel(`URL ${idx + 1}`);
                }
            });
        }
    }
    return labels;
}

export default function AbVariantTemplateDropdown({
    variantKey,
    value,
    templates = [],
    disabledTemplateNames = [],
    onChange,
}) {
    const [isOpen, setIsOpen] = useState(false);
    const [search, setSearch] = useState('');
    const [position, setPosition] = useState({ top: 0, left: 0, width: 0 });
    const containerRef = useRef(null);
    const menuRef = useRef(null);

    const disabledSet = useMemo(
        () => new Set((disabledTemplateNames || []).map((n) => String(n || '').toLowerCase())),
        [disabledTemplateNames]
    );

    // Posiciona o menu (renderizado via portal) abaixo do botão, ou acima se não couber
    const updatePosition = () => {
        const rect = containerRef.current?.getBoundingClientRect();
        if (!rect) return;
        const menuHeight = menuRef.current?.offsetHeight || 0;
        const fitsBelow = rect.bottom + MENU_GAP + menuHeight <= window.innerHeight;
        const spaceAbove = rect.top - MENU_GAP;
        const openUp = !fitsBelow && spaceAbove > window.innerHeight - rect.bottom;
        // Largura própria (não herda o botão estreito), limitada à janela
        const width = Math.min(
            Math.max(rect.width, MENU_MIN_WIDTH),
            window.innerWidth - VIEWPORT_MARGIN * 2
        );
        const maxLeft = window.innerWidth - width - VIEWPORT_MARGIN;
        setPosition({
            top: openUp ? Math.max(VIEWPORT_MARGIN, rect.top - MENU_GAP - menuHeight) : rect.bottom + MENU_GAP,
            left: Math.max(VIEWPORT_MARGIN, Math.min(rect.left, maxLeft)),
            width,
        });
    };

    useLayoutEffect(() => {
        if (isOpen) updatePosition();
    }, [isOpen, search]);

    // Fecha ao clicar fora ou apertar ESC; reposiciona ao rolar/redimensionar
    useEffect(() => {
        if (!isOpen) return undefined;
        const handleOutside = (e) => {
            if (containerRef.current?.contains(e.target) || menuRef.current?.contains(e.target)) return;
            setIsOpen(false);
        };
        const handleEsc = (e) => {
            if (e.key === 'Escape') setIsOpen(false);
        };
        const handleScroll = (e) => {
            if (menuRef.current?.contains(e.target)) return;
            updatePosition();
        };
        document.addEventListener('mousedown', handleOutside);
        window.addEventListener('keydown', handleEsc);
        window.addEventListener('resize', updatePosition);
        window.addEventListener('scroll', handleScroll, true);
        return () => {
            document.removeEventListener('mousedown', handleOutside);
            window.removeEventListener('keydown', handleEsc);
            window.removeEventListener('resize', updatePosition);
            window.removeEventListener('scroll', handleScroll, true);
        };
    }, [isOpen]);

    const sortedAndFiltered = useMemo(() => {
        const approved = (templates || []).filter((t) => {
            if (!t || !t.name) return false;
            if (!t.status) return true;
            const st = String(t.status).toUpperCase();
            return st === 'APPROVED' || st === 'ACTIVE';
        });
        const baseList = approved.length > 0 ? approved : (templates || []).filter((t) => t && t.name);

        const q = search.trim().toLowerCase();
        const filtered = q
            ? baseList.filter((t) => t.name.toLowerCase().includes(q))
            : baseList;

        // Fixados (is_pinned) sempre primeiro; depois ordem alfabética
        return [...filtered].sort((a, b) => {
            const pinDiff = (b.is_pinned ? 1 : 0) - (a.is_pinned ? 1 : 0);
            if (pinDiff !== 0) return pinDiff;
            return a.name.localeCompare(b.name);
        });
    }, [templates, search]);

    const handleSelect = (tplName) => {
        if (disabledSet.has(String(tplName || '').toLowerCase())) return;
        setIsOpen(false);
        setSearch('');
        onChange(tplName);
    };

    return (
        <div ref={containerRef} className="relative flex-1 min-w-[200px]">
            <button
                type="button"
                aria-label={`Template da Variante ${variantKey}`}
                data-testid={`ab-dropdown-trigger-${variantKey}`}
                onClick={() => setIsOpen((prev) => !prev)}
                className="w-full bg-slate-900 border border-white/10 hover:border-green-500/40 rounded-xl px-3.5 py-2 text-xs font-bold text-left flex items-center justify-between gap-2 transition-all"
            >
                <span className={`truncate flex items-center gap-1.5 min-w-0 ${value ? 'text-white' : 'text-slate-500 font-medium'}`}>
                    {value ? (
                        <span className="truncate" title={value}>{value}</span>
                    ) : (
                        `-- Selecione o template da Variante ${variantKey} --`
                    )}
                </span>
                <FiChevronDown
                    className={`w-4 h-4 text-slate-400 flex-shrink-0 transition-transform ${isOpen ? 'rotate-180 text-green-400' : ''}`}
                />
            </button>

            {isOpen && createPortal(
                <div
                    ref={menuRef}
                    data-testid={`ab-dropdown-menu-${variantKey}`}
                    style={{ top: position.top, left: position.left, width: position.width }}
                    className="fixed bg-slate-900 border border-white/15 rounded-xl shadow-2xl z-[100000] overflow-hidden"
                >
                    <div className="p-2 border-b border-white/10 bg-slate-950/60">
                        <div className="relative">
                            <FiSearch className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500 w-3.5 h-3.5" />
                            <input
                                autoFocus
                                type="text"
                                autoComplete="off"
                                placeholder="Filtrar nome do template..."
                                aria-label={`Filtrar template da Variante ${variantKey}`}
                                value={search}
                                onChange={(e) => setSearch(e.target.value)}
                                className="w-full bg-slate-800 border border-white/10 rounded-lg pl-8 pr-3 py-1.5 text-xs text-white placeholder:text-slate-500 focus:outline-none focus:border-green-500/50"
                            />
                        </div>
                    </div>

                    <div className="max-h-64 overflow-y-auto overflow-x-hidden premium-scrollbar divide-y divide-white/5">
                        {sortedAndFiltered.length === 0 ? (
                            <div className="px-3 py-4 text-center text-[11px] text-slate-500 italic">
                                Nenhum template encontrado
                            </div>
                        ) : (
                            sortedAndFiltered.map((tpl) => {
                                const mediaFmt = getHeaderMediaFormat(tpl);
                                const varLabels = getTemplateVariableLabels(tpl);
                                const tplButtons = tpl.components?.find((c) => String(c?.type || '').toUpperCase() === 'BUTTONS')?.buttons || [];
                                const isSelected = tpl.name === value;
                                const isUsedElsewhere = disabledSet.has(tpl.name.toLowerCase());

                                return (
                                    <button
                                        key={`${variantKey}-${tpl.name}`}
                                        type="button"
                                        disabled={isUsedElsewhere}
                                        data-testid={`ab-dropdown-option-${variantKey}-${tpl.name}`}
                                        onClick={() => handleSelect(tpl.name)}
                                        title={isUsedElsewhere ? 'Template já selecionado em outra variante' : tpl.name}
                                        className={`w-full px-3 py-2 text-left flex flex-col gap-1 min-w-0 transition-colors ${
                                            isUsedElsewhere
                                                ? 'opacity-40 cursor-not-allowed bg-slate-950/40 text-slate-500'
                                                : isSelected
                                                ? 'bg-green-500/15 text-green-300'
                                                : 'hover:bg-white/5 text-slate-200'
                                        }`}
                                    >
                                        <span className="w-full text-xs font-bold truncate" title={tpl.name}>
                                            {tpl.is_pinned && <span title="Template fixado" className="mr-1">📌</span>}
                                            {tpl.name}
                                        </span>

                                        <span className="flex flex-wrap items-center gap-1">
                                            <span className="text-[9px] font-black uppercase tracking-wider px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">
                                                {tpl.category || 'MARKETING'}
                                            </span>
                                            {mediaFmt && (
                                                <span
                                                    title={`Cabeçalho: ${mediaFmt}`}
                                                    className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/20"
                                                >
                                                    {MEDIA_ICONS[mediaFmt]}
                                                </span>
                                            )}
                                            {varLabels.length > 0 && (
                                                <span
                                                    data-testid={`ab-option-var-badge-${variantKey}-${tpl.name}`}
                                                    title={`Possui ${varLabels.length} variável(is): ${varLabels.join(', ')}`}
                                                    className="px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[9px] font-mono font-black"
                                                >
                                                    {varLabels.length} var.
                                                </span>
                                            )}
                                            {tplButtons.length > 0 && (
                                                <span
                                                    data-testid={`ab-option-btn-badge-${variantKey}-${tpl.name}`}
                                                    title={`Botões: ${tplButtons.map((b) => b.text).filter(Boolean).join(', ')}`}
                                                    className="px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 text-[9px] font-mono font-black"
                                                >
                                                    🔘 {tplButtons.length} {tplButtons.length === 1 ? 'botão' : 'botões'}
                                                </span>
                                            )}
                                            {isUsedElsewhere && (
                                                <span className="text-[9px] font-black uppercase tracking-wider px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-white/10">
                                                    Em uso
                                                </span>
                                            )}
                                        </span>
                                    </button>
                                );
                            })
                        )}
                    </div>
                </div>,
                document.body
            )}
        </div>
    );
}
