import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';

import { FiCheck, FiChevronDown, FiSearch } from 'react-icons/fi';

const LIST_MAX_HEIGHT = 260;

/**
 * Select com campo de busca, no visual do modal de tarefa.
 * A lista é renderizada via portal (position: fixed) para não ficar presa
 * dentro do modal e abre para cima quando não há espaço abaixo.
 */
export default function TaskSearchSelect({ options = [], value, onChange, ariaLabel, placeholder = 'Selecione...' }) {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [pos, setPos] = useState(null);
  const triggerRef = useRef(null);
  const listRef = useRef(null);

  const selected = options.find((o) => String(o.value) === String(value));
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? options.filter((o) => String(o.label).toLowerCase().includes(q)) : options;
  }, [options, query]);

  const updatePos = () => {
    if (!triggerRef.current) return;
    const r = triggerRef.current.getBoundingClientRect();
    const up = window.innerHeight - r.bottom < LIST_MAX_HEIGHT + 16 && r.top > window.innerHeight - r.bottom;
    setPos({ left: r.left, width: Math.max(r.width, 200), up, top: r.bottom + 4, bottom: window.innerHeight - r.top + 4 });
  };

  useEffect(() => {
    if (!isOpen) return undefined;
    updatePos();
    const onDown = (e) => {
      if (!triggerRef.current?.contains(e.target) && !listRef.current?.contains(e.target)) setIsOpen(false);
    };
    const onKey = (e) => { if (e.key === 'Escape') { e.stopPropagation(); setIsOpen(false); } };
    const onScroll = (e) => { if (!listRef.current?.contains(e.target)) updatePos(); };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey, true);
    window.addEventListener('scroll', onScroll, true);
    window.addEventListener('resize', updatePos);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey, true);
      window.removeEventListener('scroll', onScroll, true);
      window.removeEventListener('resize', updatePos);
    };
  }, [isOpen]);

  const pick = (val) => {
    onChange(val);
    setIsOpen(false);
    setQuery('');
  };

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        role="combobox"
        aria-label={ariaLabel}
        aria-expanded={isOpen}
        onClick={() => setIsOpen((o) => !o)}
        className="w-full flex items-center justify-between gap-1 px-3 py-2 rounded-xl bg-slate-800 border border-slate-700 text-xs text-white text-left focus:outline-none focus:border-blue-500"
      >
        <span className={`truncate ${selected ? '' : 'text-slate-400'}`}>{selected ? selected.label : placeholder}</span>
        <FiChevronDown size={14} className={`shrink-0 text-slate-400 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
      </button>

      {isOpen && pos && createPortal(
        <div
          ref={listRef}
          className="fixed z-[10000] bg-slate-900 border border-slate-700 rounded-xl shadow-2xl overflow-hidden"
          style={{ left: pos.left, width: pos.width, ...(pos.up ? { bottom: pos.bottom } : { top: pos.top }) }}
        >
          <div className="p-2 border-b border-slate-800 relative flex items-center">
            <FiSearch size={13} className="absolute left-4 text-slate-500 pointer-events-none" />
            <input
              autoFocus
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' && filtered.length > 0) { e.preventDefault(); pick(filtered[0].value); } }}
              placeholder="Digite para filtrar..."
              aria-label={ariaLabel ? `Buscar ${ariaLabel}` : 'Buscar'}
              className="w-full pl-7 pr-2 py-1.5 text-xs rounded-lg bg-slate-800 border border-slate-700 text-white placeholder-slate-500 focus:outline-none focus:border-blue-500"
            />
          </div>
          <ul role="listbox" className="overflow-y-auto overflow-x-hidden no-scrollbar p-1" style={{ maxHeight: LIST_MAX_HEIGHT - 50 }}>
            {filtered.length === 0 ? (
              <li className="px-3 py-3 text-center text-xs text-slate-500">Nenhum resultado</li>
            ) : filtered.map((o) => {
              const active = String(o.value) === String(value);
              return (
                <li key={o.value}>
                  <button
                    type="button"
                    role="option"
                    aria-selected={active}
                    onClick={() => pick(o.value)}
                    className={`w-full flex items-center justify-between gap-2 px-3 py-2 rounded-lg text-xs text-left transition-colors ${active ? 'bg-blue-600 text-white' : 'text-slate-200 hover:bg-slate-800'}`}
                  >
                    <span className="truncate">{o.label}</span>
                    {active && <FiCheck size={13} className="shrink-0" />}
                  </button>
                </li>
              );
            })}
          </ul>
        </div>,
        document.body
      )}
    </>
  );
}
