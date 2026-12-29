import React, { useState, useEffect, useLayoutEffect, useRef, useMemo, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { FiChevronDown, FiSearch } from 'react-icons/fi';
import { getToolMetadata } from './mcpFieldMetadata';

const ESTIMATED_DROPDOWN_HEIGHT = 280;

function normalizeSearch(value) {
  return String(value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

export default function McpToolCombobox({ tools = [], value = '', onChange, ariaLabel = 'Ferramenta MCP' }) {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [coords, setCoords] = useState(null);
  const triggerRef = useRef(null);
  const dropdownRef = useRef(null);

  const selectedTool = tools.find((t) => t.name === value);
  const selectedLabel = selectedTool ? getToolMetadata(selectedTool).label : 'Selecione a ferramenta...';

  const filteredTools = useMemo(() => {
    const q = normalizeSearch(query);
    if (!q) return tools;
    return tools.filter((tool) => {
      const meta = getToolMetadata(tool);
      const haystack = normalizeSearch(`${meta.label} ${tool.name} ${meta.description || ''}`);
      return haystack.includes(q);
    });
  }, [tools, query]);

  const computePosition = useCallback(() => {
    if (!triggerRef.current) return null;
    const rect = triggerRef.current.getBoundingClientRect();
    const width = Math.max(rect.width, 320);
    const maxLeft = Math.max(8, window.innerWidth - width - 12);
    const left = Math.max(8, Math.min(rect.left, maxLeft));

    const spaceBelow = window.innerHeight - rect.bottom - 8;
    const spaceAbove = rect.top - 8;
    let top;
    if (spaceBelow >= ESTIMATED_DROPDOWN_HEIGHT || spaceBelow >= spaceAbove) {
      top = Math.min(rect.bottom + 4, Math.max(8, window.innerHeight - ESTIMATED_DROPDOWN_HEIGHT - 8));
    } else {
      top = Math.max(8, rect.top - ESTIMATED_DROPDOWN_HEIGHT - 4);
    }

    return { top, left, width };
  }, []);

  const updatePosition = useCallback(() => {
    const next = computePosition();
    if (next) setCoords(next);
  }, [computePosition]);

  useLayoutEffect(() => {
    if (!isOpen) return;
    updatePosition();
  }, [isOpen, updatePosition]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleOutside = (e) => {
      if (
        triggerRef.current?.contains(e.target) ||
        dropdownRef.current?.contains(e.target)
      ) {
        return;
      }
      setIsOpen(false);
    };
    const handleEsc = (e) => {
      if (e.key === 'Escape') setIsOpen(false);
    };
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleEsc);
    window.addEventListener('resize', updatePosition);
    window.addEventListener('scroll', updatePosition, true);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleEsc);
      window.removeEventListener('resize', updatePosition);
      window.removeEventListener('scroll', updatePosition, true);
    };
  }, [isOpen, updatePosition]);

  const dropdown = isOpen && coords ? (
    <div
      ref={dropdownRef}
      style={{ position: 'fixed', top: coords.top, left: coords.left, width: coords.width, zIndex: 99999 }}
      className="rounded-xl bg-[#0f172a] border border-slate-700 shadow-2xl overflow-hidden"
    >
      <div className="p-2 border-b border-slate-800 flex items-center gap-2 bg-slate-900">
        <FiSearch size={13} className="text-slate-400 shrink-0" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Digite para filtrar ferramentas..."
          autoFocus
          className="w-full bg-transparent text-xs text-white placeholder-slate-400 outline-none"
        />
      </div>
      <div role="listbox" className="max-h-60 overflow-y-auto overflow-x-hidden no-scrollbar py-1">
        {filteredTools.length === 0 ? (
          <div className="px-3 py-3 text-xs text-slate-400 text-center">
            Nenhuma ferramenta encontrada.
          </div>
        ) : (
          filteredTools.map((tool) => {
            const meta = getToolMetadata(tool);
            const active = tool.name === value;
            return (
              <button
                key={tool.name}
                type="button"
                role="option"
                aria-selected={active}
                onClick={() => {
                  onChange(tool.name);
                  setIsOpen(false);
                  setQuery('');
                }}
                className={`w-full text-left px-3 py-2 text-xs transition-colors cursor-pointer flex flex-col gap-0.5 hover:ring-0 ${
                  active
                    ? 'bg-indigo-600/30 text-indigo-200 font-semibold'
                    : 'text-slate-200 hover:bg-slate-800'
                }`}
              >
                <span className="truncate">{meta.label}</span>
                {meta.description && (
                  <span className="text-[10px] text-slate-400 line-clamp-1">{meta.description}</span>
                )}
              </button>
            );
          })
        )}
      </div>
    </div>
  ) : null;

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        aria-label={ariaLabel}
        aria-expanded={isOpen}
        onClick={() => {
          setQuery('');
          setIsOpen((prev) => {
            if (!prev) {
              setCoords(computePosition());
              return true;
            }
            return false;
          });
        }}
        className="w-full px-2.5 py-2 text-xs rounded-lg bg-gray-50 dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white outline-none flex items-center justify-between gap-2 cursor-pointer"
      >
        <span className="truncate text-left">{selectedLabel}</span>
        <FiChevronDown size={14} className="shrink-0 text-gray-400" />
      </button>
      {dropdown && createPortal(dropdown, document.body)}
    </>
  );
}
