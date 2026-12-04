import React, { useEffect, useId, useRef, useState } from 'react';
import { FiCheck, FiChevronDown } from 'react-icons/fi';

// Dropdown customizado no tema do app (substitui o <select> nativo de fundo cinza).
// Acessível: role="listbox", navegação por setas/Home/End, Enter/Espaço seleciona, Esc fecha.
const McpSelect = ({ value, options, onChange, disabled, ariaLabel, className = '' }) => {
    const [open, setOpen] = useState(false);
    const [activeIndex, setActiveIndex] = useState(0);
    const rootRef = useRef(null);
    const buttonRef = useRef(null);
    const listId = useId();

    const selectedIndex = Math.max(0, options.findIndex((opt) => opt.value === value));
    const selected = options[selectedIndex];

    // Fecha ao clicar fora
    useEffect(() => {
        if (!open) return undefined;
        const handleClick = (e) => {
            if (rootRef.current && !rootRef.current.contains(e.target)) setOpen(false);
        };
        document.addEventListener('mousedown', handleClick);
        return () => document.removeEventListener('mousedown', handleClick);
    }, [open]);

    const openList = () => {
        if (disabled) return;
        setActiveIndex(selectedIndex);
        setOpen(true);
    };

    const choose = (index) => {
        onChange(options[index].value);
        setOpen(false);
        buttonRef.current?.focus();
    };

    const handleKeyDown = (e) => {
        if (disabled) return;
        if (!open) {
            if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(e.key)) {
                e.preventDefault();
                openList();
            }
            return;
        }
        const last = options.length - 1;
        const actions = {
            ArrowDown: () => setActiveIndex((i) => Math.min(last, i + 1)),
            ArrowUp: () => setActiveIndex((i) => Math.max(0, i - 1)),
            Home: () => setActiveIndex(0),
            End: () => setActiveIndex(last),
            Enter: () => choose(activeIndex),
            ' ': () => choose(activeIndex),
            Escape: () => setOpen(false),
            Tab: () => setOpen(false),
        };
        if (actions[e.key]) {
            if (e.key !== 'Tab') e.preventDefault();
            actions[e.key]();
        }
    };

    return (
        <div ref={rootRef} className={`relative ${className}`}>
            <button
                ref={buttonRef}
                type="button"
                disabled={disabled}
                onClick={() => (open ? setOpen(false) : openList())}
                onKeyDown={handleKeyDown}
                aria-label={ariaLabel}
                aria-haspopup="listbox"
                aria-expanded={open}
                aria-controls={open ? listId : undefined}
                aria-activedescendant={open ? `${listId}-opt-${activeIndex}` : undefined}
                className={`w-full flex items-center justify-between gap-2 p-2.5 pl-3 rounded-xl border text-sm transition-all outline-none
                    bg-white dark:bg-[#1f2937]/50 text-gray-900 dark:text-white
                    ${open ? 'border-indigo-500 ring-2 ring-indigo-500/30' : 'border-gray-200 dark:border-white/10 hover:border-indigo-400/60'}
                    focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-50`}
            >
                <span className="truncate">{selected?.label}</span>
                <FiChevronDown className={`flex-shrink-0 text-gray-400 transition-transform ${open ? 'rotate-180 text-indigo-400' : ''}`} />
            </button>

            {open && (
                <ul
                    id={listId}
                    role="listbox"
                    aria-label={ariaLabel}
                    className="absolute z-50 mt-1.5 w-full min-w-[10rem] p-1 rounded-xl border border-gray-200 dark:border-white/10
                        bg-white dark:bg-[#1e293b] shadow-xl shadow-black/30"
                >
                    {options.map((opt, index) => {
                        const isSelected = index === selectedIndex;
                        const isActive = index === activeIndex;
                        return (
                            <li
                                key={opt.label}
                                id={`${listId}-opt-${index}`}
                                role="option"
                                aria-selected={isSelected}
                                onMouseDown={(e) => e.preventDefault()}
                                onClick={() => choose(index)}
                                onMouseEnter={() => setActiveIndex(index)}
                                className={`flex items-center justify-between gap-2 px-3 py-2 rounded-lg text-sm cursor-pointer transition-colors
                                    ${isSelected ? 'bg-indigo-600/20 text-indigo-600 dark:text-indigo-300 font-semibold' : 'text-gray-700 dark:text-gray-300'}
                                    ${isActive && !isSelected ? 'bg-gray-100 dark:bg-white/5' : ''}`}
                            >
                                <span>{opt.label}</span>
                                {isSelected && <FiCheck size={14} />}
                            </li>
                        );
                    })}
                </ul>
            )}
        </div>
    );
};

export default McpSelect;
