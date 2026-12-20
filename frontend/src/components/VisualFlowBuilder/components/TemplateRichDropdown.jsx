import React, { useEffect, useMemo, useRef, useState } from 'react';
import { FiChevronDown, FiFile, FiHash, FiImage, FiSearch, FiVideo, FiCornerDownRight } from 'react-icons/fi';

export function extractTemplateMeta(template) {
    if (!template) {
        return { category: '', mediaType: null, varsCount: 0, buttonsCount: 0 };
    }
    const components = Array.isArray(template.components) ? template.components : [];
    const header = components.find((c) => String(c?.type || '').toUpperCase() === 'HEADER');
    const headerFormat = String(header?.format || '').toUpperCase();
    const mediaType = ['IMAGE', 'VIDEO', 'DOCUMENT'].includes(headerFormat) ? headerFormat : null;

    const body = components.find((c) => String(c?.type || '').toUpperCase() === 'BODY');
    const bodyText = body?.text || '';
    const matches = bodyText.match(/\{\{(\d+)\}\}/g);
    const varsCount = matches
        ? Math.max(...matches.map((m) => parseInt(m.replace(/[\{\}]/g, ''), 10)), 0)
        : 0;

    const buttonsComp = components.find((c) => String(c?.type || '').toUpperCase() === 'BUTTONS');
    const buttonsCount = Array.isArray(buttonsComp?.buttons) ? buttonsComp.buttons.length : 0;

    return {
        category: String(template.category || '').toUpperCase(),
        mediaType,
        varsCount,
        buttonsCount,
    };
}

const getCategoryBadgeClass = (category) => {
    if (category === 'UTILITY') {
        return 'bg-sky-500/15 text-sky-600 dark:text-sky-300 border-sky-500/30';
    }
    if (category === 'AUTHENTICATION') {
        return 'bg-amber-500/15 text-amber-600 dark:text-amber-300 border-amber-500/30';
    }
    return 'bg-purple-500/15 text-purple-600 dark:text-purple-300 border-purple-500/30';
};

export const TemplateMetaBadges = ({ template }) => {
    const { category, mediaType, varsCount, buttonsCount } = extractTemplateMeta(template);
    const shortCat = category === 'AUTHENTICATION' ? 'AUTH' : category;

    return (
        <div className="flex items-center gap-1 flex-wrap">
            {shortCat && (
                <span className={`px-1.5 py-0.5 rounded border text-[8px] font-bold uppercase tracking-wide ${getCategoryBadgeClass(category)}`}>
                    {shortCat}
                </span>
            )}
            {mediaType === 'IMAGE' && (
                <span title="Possui imagem" className="inline-flex items-center gap-0.5 px-1 py-0.5 rounded bg-pink-500/10 text-pink-600 dark:text-pink-300 text-[8px] font-semibold">
                    <FiImage size={9} /> Img
                </span>
            )}
            {mediaType === 'VIDEO' && (
                <span title="Possui vídeo" className="inline-flex items-center gap-0.5 px-1 py-0.5 rounded bg-violet-500/10 text-violet-600 dark:text-violet-300 text-[8px] font-semibold">
                    <FiVideo size={9} /> Vid
                </span>
            )}
            {mediaType === 'DOCUMENT' && (
                <span title="Possui documento" className="inline-flex items-center gap-0.5 px-1 py-0.5 rounded bg-amber-500/10 text-amber-600 dark:text-amber-300 text-[8px] font-semibold">
                    <FiFile size={9} /> Doc
                </span>
            )}
            {varsCount > 0 && (
                <span title={`${varsCount} variável(is)`} className="inline-flex items-center gap-0.5 px-1 py-0.5 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 text-[8px] font-semibold">
                    <FiHash size={9} /> {varsCount} var
                </span>
            )}
            {buttonsCount > 0 && (
                <span title={`${buttonsCount} botão(ões)`} className="inline-flex items-center gap-0.5 px-1 py-0.5 rounded bg-blue-500/10 text-blue-600 dark:text-blue-300 text-[8px] font-semibold">
                    <FiCornerDownRight size={9} /> {buttonsCount} btn
                </span>
            )}
        </div>
    );
};

export default function TemplateRichDropdown({
    templates = [],
    value = '',
    onChange,
    placeholder = 'Selecione um Template...',
    allowNone = true,
}) {
    const [open, setOpen] = useState(false);
    const [search, setSearch] = useState('');
    const containerRef = useRef(null);
    const inputRef = useRef(null);

    const selected = useMemo(
        () => templates.find((t) => t.name === value) || null,
        [templates, value]
    );

    const filtered = useMemo(() => {
        const q = search.trim().toLowerCase();
        if (!q) return templates;
        return templates.filter(
            (t) =>
                (t.name || '').toLowerCase().includes(q) ||
                (t.category || '').toLowerCase().includes(q) ||
                (t.language || '').toLowerCase().includes(q)
        );
    }, [templates, search]);

    useEffect(() => {
        if (!open) return;
        if (inputRef.current) inputRef.current.focus();

        const handleOutside = (e) => {
            if (containerRef.current && !containerRef.current.contains(e.target)) {
                setOpen(false);
            }
        };
        const handleEsc = (e) => {
            if (e.key === 'Escape') setOpen(false);
        };
        document.addEventListener('mousedown', handleOutside);
        document.addEventListener('keydown', handleEsc);
        return () => {
            document.removeEventListener('mousedown', handleOutside);
            document.removeEventListener('keydown', handleEsc);
        };
    }, [open]);

    const handleSelect = (name) => {
        onChange?.(name);
        setOpen(false);
        setSearch('');
    };

    return (
        <div ref={containerRef} className="relative nodrag nopan w-full">
            <button
                type="button"
                onClick={() => setOpen((prev) => !prev)}
                className="w-full flex items-center justify-between gap-2 text-left text-xs px-2.5 py-2 rounded-lg border bg-gray-50 dark:bg-gray-900 border-gray-300 dark:border-gray-700 text-gray-900 dark:text-gray-100 hover:border-emerald-500 transition-colors cursor-pointer"
            >
                <span className="truncate font-semibold">
                    {selected
                        ? `${selected.is_pinned ? '📌 ' : ''}${selected.name} (${selected.language})`
                        : placeholder}
                </span>
                <FiChevronDown size={14} className={`shrink-0 text-gray-400 transition-transform ${open ? 'rotate-180' : ''}`} />
            </button>

            {open && (
                <div className="absolute left-0 right-0 mt-1 z-50 rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 shadow-2xl overflow-hidden">
                    <div className="p-1.5 border-b border-gray-100 dark:border-gray-800 relative">
                        <FiSearch size={12} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
                        <input
                            ref={inputRef}
                            type="text"
                            value={search}
                            onChange={(e) => setSearch(e.target.value)}
                            placeholder="Buscar template..."
                            className="w-full text-[11px] pl-7 pr-2 py-1.5 rounded border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                        />
                    </div>

                    <div className="max-h-[210px] overflow-y-auto divide-y divide-gray-100 dark:divide-gray-800/80">
                        {allowNone && (
                            <button
                                type="button"
                                onClick={() => handleSelect('')}
                                className="w-full text-left px-2.5 py-1.5 text-[11px] italic text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors cursor-pointer"
                            >
                                Nenhum
                            </button>
                        )}
                        {filtered.length === 0 ? (
                            <div className="px-2.5 py-3 text-center text-[11px] text-gray-400">
                                Nenhum template encontrado
                            </div>
                        ) : (
                            filtered.map((t) => {
                                const isSelected = t.name === value;
                                return (
                                    <button
                                        key={`${t.name}-${t.language}`}
                                        type="button"
                                        onClick={() => handleSelect(t.name)}
                                        className={`w-full text-left px-2.5 py-1.5 space-y-1 transition-colors cursor-pointer ${
                                            isSelected
                                                ? 'bg-emerald-50 dark:bg-emerald-900/30'
                                                : 'hover:bg-gray-50 dark:hover:bg-gray-800'
                                        }`}
                                    >
                                        <div className="flex items-center justify-between gap-2">
                                            <span className={`text-[11px] font-semibold truncate ${isSelected ? 'text-emerald-700 dark:text-emerald-300' : 'text-gray-800 dark:text-gray-100'}`}>
                                                {t.is_pinned ? '📌 ' : ''}{t.name}
                                            </span>
                                            <span className="text-[9px] text-gray-400 shrink-0">{t.language}</span>
                                        </div>
                                        <TemplateMetaBadges template={t} />
                                    </button>
                                );
                            })
                        )}
                    </div>
                </div>
            )}
        </div>
    );
}
