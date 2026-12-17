import React, { useState, useRef, useEffect, useMemo, useCallback } from 'react';
import { createPortal } from 'react-dom';

import { FiSearch, FiChevronDown, FiCheck, FiX } from 'react-icons/fi';

export default function TemplateSelectorSection({
  templates = [],
  selectedTemplate,
  onSelectTemplate,
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const containerRef = useRef(null);
  const searchInputRef = useRef(null);
  const triggerRef = useRef(null);
  const dropdownRef = useRef(null);
  const [pos, setPos] = useState(null);

  // Lista flutua via portal (fixed) para não ficar presa/cortada dentro do modal
  const updatePos = useCallback(() => {
    if (!triggerRef.current) return;
    const r = triggerRef.current.getBoundingClientRect();
    const below = window.innerHeight - r.bottom;
    const up = below < 340 && r.top > below;
    const maxHeight = Math.max(160, Math.min(360, (up ? r.top : below) - 24));
    setPos({ left: r.left, width: r.width, up, maxHeight, top: r.bottom + 6, bottom: window.innerHeight - r.top + 6 });
  }, []);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (containerRef.current?.contains(e.target) || dropdownRef.current?.contains(e.target)) return;
      setIsOpen(false);
    };
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  useEffect(() => {
    if (!isOpen) return undefined;
    updatePos();
    const onScroll = (e) => { if (!dropdownRef.current?.contains(e.target)) updatePos(); };
    window.addEventListener('scroll', onScroll, true);
    window.addEventListener('resize', updatePos);
    return () => {
      window.removeEventListener('scroll', onScroll, true);
      window.removeEventListener('resize', updatePos);
    };
  }, [isOpen, updatePos]);

  useEffect(() => {
    if (isOpen && searchInputRef.current) {
      searchInputRef.current.focus();
    }
  }, [isOpen]);

  const filteredTemplates = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return templates;
    return templates.filter((tpl) => {
      const name = String(tpl.name || '').toLowerCase();
      const cat = String(tpl.category || '').toLowerCase();
      const lang = String(tpl.language || '').toLowerCase();
      return name.includes(q) || cat.includes(q) || lang.includes(q);
    });
  }, [templates, searchQuery]);

  const handleSelect = (tpl) => {
    onSelectTemplate(tpl);
    setIsOpen(false);
    setSearchQuery('');
  };

  return (
    <div ref={containerRef} className="relative flex flex-col gap-1.5">
      <label className="text-xs font-semibold text-gray-400 uppercase tracking-wider">
        Template
      </label>

      <div className="relative">
        <button
          ref={triggerRef}
          type="button"
          role="combobox"
          aria-expanded={isOpen}
          aria-haspopup="listbox"
          onClick={() => setIsOpen((prev) => !prev)}
          className="w-full flex items-center justify-between gap-2 bg-[#1e293b] border border-white/10 hover:border-blue-500/40 text-white rounded-xl px-4 py-3 focus:outline-none focus:ring-1 focus:ring-blue-500 text-sm text-left cursor-pointer transition-colors"
        >
          {selectedTemplate ? (
            <div className="flex items-center gap-2 min-w-0">
              <span className="font-medium truncate">{selectedTemplate.name}</span>
              {selectedTemplate.language && (
                <span className="shrink-0 text-[10px] font-mono px-1.5 py-0.5 rounded bg-blue-500/15 text-blue-300 border border-blue-500/20">
                  {selectedTemplate.language}
                </span>
              )}
            </div>
          ) : (
            <span className="text-gray-400">Selecione um template...</span>
          )}

          <div className="flex items-center gap-1.5 shrink-0">
            {selectedTemplate && (
              <span
                role="button"
                tabIndex={-1}
                aria-label="Limpar template selecionado"
                onClick={(e) => {
                  e.stopPropagation();
                  onSelectTemplate(null);
                }}
                className="p-0.5 rounded hover:bg-white/10 text-gray-400 hover:text-white cursor-pointer"
              >
                <FiX size={14} />
              </span>
            )}
            <FiChevronDown
              size={16}
              className={`text-gray-400 transition-transform duration-150 ${isOpen ? 'rotate-180' : ''}`}
            />
          </div>
        </button>

        {isOpen && pos && createPortal(
          <div
            ref={dropdownRef}
            className="fixed z-[10000] flex flex-col bg-[#0f172a] border border-white/15 rounded-xl shadow-2xl overflow-hidden"
            style={{ left: pos.left, width: pos.width, maxHeight: pos.maxHeight, ...(pos.up ? { bottom: pos.bottom } : { top: pos.top }) }}
          >
            <div className="p-2 border-b border-white/10 bg-[#0b1120]">
              <div className="relative flex items-center">
                <FiSearch size={14} className="absolute left-3 text-gray-400 pointer-events-none" />
                <input
                  ref={searchInputRef}
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Buscar template pelo nome..."
                  className="w-full pl-8 pr-8 py-2 text-xs rounded-lg bg-[#1e293b] border border-white/10 text-white placeholder-gray-400 focus:outline-none focus:border-blue-500"
                />
                {searchQuery && (
                  <button
                    type="button"
                    onClick={() => setSearchQuery('')}
                    aria-label="Limpar busca"
                    className="absolute right-2.5 text-gray-400 hover:text-white cursor-pointer"
                  >
                    <FiX size={13} />
                  </button>
                )}
              </div>
            </div>

            <ul role="listbox" className="flex-1 min-h-0 overflow-y-auto custom-scrollbar divide-y divide-white/5">
              {filteredTemplates.length === 0 ? (
                <li className="px-4 py-6 text-center text-xs text-gray-400">
                  Nenhum template encontrado para "{searchQuery}".
                </li>
              ) : (
                filteredTemplates.map((tpl) => {
                  const isSelected = selectedTemplate?.name === tpl.name;
                  return (
                    <li key={tpl.id || tpl.name}>
                      <button
                        type="button"
                        role="option"
                        aria-selected={isSelected}
                        onClick={() => handleSelect(tpl)}
                        className={`w-full px-4 py-2.5 flex items-center justify-between gap-2 text-left text-xs transition-colors cursor-pointer ${
                          isSelected
                            ? 'bg-blue-600/20 text-blue-300 font-semibold'
                            : 'text-gray-200 hover:bg-white/5'
                        }`}
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          <span className="truncate">{tpl.name}</span>
                          {tpl.language && (
                            <span className="shrink-0 text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/5 text-gray-400">
                              {tpl.language}
                            </span>
                          )}
                          {tpl.category && (
                            <span className="shrink-0 text-[9px] font-bold uppercase px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-300">
                              {tpl.category}
                            </span>
                          )}
                        </div>
                        {isSelected && <FiCheck size={14} className="text-blue-400 shrink-0" />}
                      </button>
                    </li>
                  );
                })
              )}
            </ul>
          </div>,
          document.body
        )}
      </div>
    </div>
  );
}
