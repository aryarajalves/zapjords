import React, { useState, useRef, useEffect, useMemo } from 'react';
import { FiChevronDown, FiSearch, FiCheck } from 'react-icons/fi';

export default function SearchableDropdown({
  value = '',
  options = [],
  placeholder = 'Selecionar...',
  searchPlaceholder = 'Filtrar...',
  emptyText = 'Nenhum resultado encontrado.',
  onChange,
  disabled = false,
  accentColor = 'blue',
  testId = 'searchable-dropdown',
  widthClass = 'w-[180px]',
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const containerRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (!isOpen) return undefined;

    const handleClickOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };
    const handleEsc = (e) => {
      if (e.key === 'Escape') setIsOpen(false);
    };

    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEsc);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEsc);
    };
  }, [isOpen]);

  useEffect(() => {
    if (isOpen) {
      setQuery('');
      setTimeout(() => inputRef.current?.focus(), 0);
    }
  }, [isOpen]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter(
      (opt) =>
        String(opt.label || '').toLowerCase().includes(q) ||
        String(opt.sublabel || '').toLowerCase().includes(q)
    );
  }, [options, query]);

  const selectedOption = options.find((o) => String(o.value) === String(value));
  const triggerLabel = selectedOption ? selectedOption.label : placeholder;

  const borderClass =
    accentColor === 'purple'
      ? 'border-purple-500/30 focus:border-purple-500 focus:ring-purple-500'
      : 'border-gray-200 dark:border-white/10 focus:border-blue-500 focus:ring-blue-500';

  const activeItemClass =
    accentColor === 'purple'
      ? 'bg-purple-500/15 text-purple-300'
      : 'bg-blue-500/15 text-blue-300';

  return (
    <div ref={containerRef} className={`relative ${widthClass}`}>
      <button
        type="button"
        disabled={disabled}
        onClick={() => setIsOpen((prev) => !prev)}
        data-testid={testId}
        title={triggerLabel}
        className={`w-full flex items-center justify-between gap-2 rounded-xl border ${borderClass} bg-white dark:bg-[#1a233a] px-2.5 py-1.5 text-xs text-gray-800 dark:text-gray-100 shadow-sm focus:outline-none focus:ring-1 disabled:opacity-50 cursor-pointer`}
      >
        <span className="truncate text-left flex-1">{triggerLabel}</span>
        <FiChevronDown
          size={14}
          className={`shrink-0 text-gray-400 transition-transform ${isOpen ? 'rotate-180' : ''}`}
        />
      </button>

      {isOpen && (
        <div
          data-testid={`${testId}-menu`}
          className="absolute left-0 top-full mt-1.5 z-50 w-56 rounded-xl border border-gray-200 dark:border-white/10 bg-white dark:bg-[#131b2e] shadow-2xl overflow-hidden"
        >
          <div className="p-2 border-b border-gray-100 dark:border-white/10">
            <div className="relative">
              <FiSearch size={12} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-400" />
              <input
                ref={inputRef}
                type="text"
                autoComplete="off"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={searchPlaceholder}
                data-testid={`${testId}-search`}
                className="w-full rounded-lg border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-[#1a233a] pl-7 pr-2 py-1 text-xs text-gray-800 dark:text-gray-100 placeholder-gray-400 focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>

          <div className="max-h-52 overflow-y-auto overflow-x-hidden py-1">
            {filtered.length === 0 ? (
              <div className="px-3 py-2 text-xs text-gray-400 text-center">{emptyText}</div>
            ) : (
              filtered.map((opt) => {
                const isSelected = String(opt.value) === String(value);
                return (
                  <button
                    key={String(opt.value)}
                    type="button"
                    title={opt.sublabel ? `${opt.label} (${opt.sublabel})` : opt.label}
                    onClick={() => {
                      onChange(opt.value);
                      setIsOpen(false);
                    }}
                    className={`w-full flex items-center justify-between gap-2 px-3 py-1.5 text-left text-xs transition-colors cursor-pointer ${
                      isSelected
                        ? `${activeItemClass} font-semibold`
                        : 'text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-white/5'
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="truncate">{opt.label}</div>
                      {opt.sublabel && (
                        <div className="truncate text-[10px] text-gray-400">{opt.sublabel}</div>
                      )}
                    </div>
                    {isSelected && <FiCheck size={12} className="shrink-0" />}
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
