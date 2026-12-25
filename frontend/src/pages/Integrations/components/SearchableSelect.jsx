import React, { useState, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { FiChevronDown, FiX, FiCheck, FiCode, FiImage, FiVideo, FiFileText, FiMousePointer } from 'react-icons/fi';

const SearchableSelect = ({ options, value, onChange, placeholder, icon: Icon, colorClass, isMulti, allowNone, disabled = false }) => {
  const [isOpen, setIsOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const containerRef = useRef(null);
  const [coords, setCoords] = useState({ top: 0, bottom: 0, left: 0, width: 0 });
  const [direction, setDirection] = useState('down');

  const updateCoords = () => {
    if (containerRef.current) {
      const rect = containerRef.current.getBoundingClientRect();
      const spaceBelow = window.innerHeight - rect.bottom;
      setDirection(spaceBelow < 250 ? 'up' : 'down');
      setCoords({
        top: rect.top,
        bottom: rect.bottom,
        left: rect.left,
        width: rect.width
      });
    }
  };

  const [selectedTag, setSelectedTag] = useState(null);

  // Normaliza e deduplica opções de forma canônica e estrita
  const rawOptions = React.useMemo(() => {
    const list = options || [];
    const seen = new Set();
    const result = [];
    list.forEach(opt => {
      if (!opt && opt !== '') return;
      const isObj = typeof opt === 'object';
      const rawVal = isObj ? (opt.value ?? '') : opt;
      const val = String(rawVal ?? '');
      const label = isObj ? String(opt.label ?? val).trim() : val.trim();
      const cleanVal = val.trim();
      if (!cleanVal && !label) return;
      const key = (cleanVal + '::' + label).toLowerCase();
      if (!seen.has(key)) {
        seen.add(key);
        if (isObj) {
          result.push({ ...opt, value: opt.value !== undefined ? opt.value : cleanVal, label: label || cleanVal });
        } else {
          result.push({ value: cleanVal, label: cleanVal });
        }
      }
    });
    return result;
  }, [options]);

  const allTags = React.useMemo(() => {
    const tagsSet = new Set();
    rawOptions.forEach(opt => {
      if (opt && Array.isArray(opt.tags)) {
        opt.tags.forEach(t => {
          if (t && t.trim()) {
            tagsSet.add(t.trim());
          }
        });
      }
    });
    return Array.from(tagsSet);
  }, [rawOptions]);

  const filteredOptions = rawOptions.filter(opt => {
    if (!opt || !opt.label) return false;
    const matchesSearch = String(opt.label).toLowerCase().includes(searchTerm.toLowerCase());
    const matchesTag = !selectedTag || (Array.isArray(opt.tags) && opt.tags.includes(selectedTag));
    return matchesSearch && matchesTag;
  });

  const sortedFiltered = React.useMemo(() => {
    return [...filteredOptions].sort((a, b) => {
      const aPinned = a.is_pinned ? 1 : 0;
      const bPinned = b.is_pinned ? 1 : 0;
      return bPinned - aPinned;
    });
  }, [filteredOptions]);

  // Se permitir "Nenhum" e não estiver filtrando por tag (ou "Nenhum" bate com o filtro)
  const displayOptions = [...sortedFiltered];
  if (allowNone && !isMulti && !selectedTag && (!searchTerm || "nenhum".includes(searchTerm.toLowerCase()))) {
    displayOptions.unshift({ value: "", label: "Nenhum" });
  }

  // Lista de valores selecionados deduplicada case-insensitively
  const currentValues = React.useMemo(() => {
    let rawList = [];
    if (isMulti) {
      rawList = Array.isArray(value)
        ? value
        : (typeof value === 'string' && value.trim() ? value.split(',') : []);
    } else {
      rawList = value !== null && value !== undefined && value !== '' ? [value] : [];
    }
    const seen = new Set();
    const cleanList = [];
    rawList.forEach(v => {
      const clean = String(v).trim();
      if (!clean) return;
      const key = clean.toLowerCase();
      if (!seen.has(key)) {
        seen.add(key);
        cleanList.push(clean);
      }
    });
    return cleanList;
  }, [value, isMulti]);

  const isSelected = (optValue) => {
    if (optValue === "" || optValue === null || optValue === undefined) {
      return !isMulti && (value === "" || value === null || value === undefined);
    }
    const cleanOpt = String(optValue).trim().toLowerCase();
    return currentValues.some(v => v.toLowerCase() === cleanOpt);
  };

  const selectedOptions = currentValues.map(v => {
    const found = rawOptions.find(opt => opt && String(opt.value).toLowerCase() === v.toLowerCase());
    return found || { value: v, label: v };
  });

  const handleToggle = (optValue) => {
    const cleanOpt = String(optValue ?? '').trim();
    if (!cleanOpt) {
      if (isMulti) {
        onChange([]);
      } else {
        onChange('');
        setIsOpen(false);
        setSearchTerm("");
      }
      return;
    }
    if (isMulti) {
      const exists = currentValues.some(v => v.toLowerCase() === cleanOpt.toLowerCase());
      const newValue = exists
        ? currentValues.filter(v => v.toLowerCase() !== cleanOpt.toLowerCase())
        : [...currentValues, cleanOpt];
      onChange(newValue);
    } else {
      onChange(cleanOpt);
      setIsOpen(false);
      setSearchTerm("");
    }
  };

  const cleanSearchTerm = searchTerm.trim();
  const searchLower = cleanSearchTerm.toLowerCase();
  const isAlreadyInOptions = rawOptions.some(opt => {
    if (!opt) return false;
    const v = String(opt.value || '').trim().toLowerCase();
    const l = String(opt.label || '').trim().toLowerCase();
    return v === searchLower || l === searchLower;
  });
  const isAlreadySelected = currentValues.some(v => v.toLowerCase() === searchLower);
  const canCreateTag = Boolean(cleanSearchTerm && !isAlreadyInOptions && !isAlreadySelected);

  return (
    <div className="relative w-full" ref={containerRef}>
      <div
        aria-disabled={disabled || undefined}
        className={`flex items-center gap-2 w-full min-h-[38px] py-1.5 px-3 text-sm bg-white dark:bg-[#0b1120] text-gray-900 dark:text-white border border-gray-200 dark:border-white/5 rounded-lg outline-none focus-within:ring-2 ${colorClass || 'focus-within:ring-blue-500/20'} ${disabled ? 'opacity-50 cursor-not-allowed pointer-events-none select-none' : 'cursor-pointer'} group/sel flex-wrap shadow-inner`}
        onClick={() => { if (disabled) return; if (!isOpen) updateCoords(); setIsOpen(!isOpen); }}
      >
        {Icon && <Icon className={colorClass?.includes('purple') ? 'text-purple-500' : 'text-blue-500'} size={14} />}

        <div className="flex flex-wrap gap-1 flex-1 overflow-hidden">
          {selectedOptions.length > 0 ? (
            isMulti ? (
              selectedOptions.map(opt => (
                <span key={opt.value} className="bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300 px-2 py-0.5 rounded-md text-[10px] font-bold flex items-center gap-1">
                  {opt.label}
                  <FiX
                    className="hover:text-blue-900 dark:hover:text-white"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleToggle(opt.value);
                    }}
                  />
                </span>
              ))
            ) : (
              <span className="truncate font-medium">{selectedOptions[0].label}</span>
            )
          ) : (
            <span className="text-gray-400 font-normal">{placeholder}</span>
          )}
        </div>

        <FiChevronDown className={`ml-auto text-gray-400 group-hover/sel:text-gray-600 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
      </div>

      {isOpen && !disabled && createPortal(
        <>
          <div className="fixed inset-0 z-[99999]" onClick={() => setIsOpen(false)}></div>
          <div
            className="fixed bg-white dark:bg-[#0f172a] border border-gray-100 dark:border-white/5 rounded-xl shadow-2xl z-[100000] overflow-hidden"
            style={{
              left: coords.left,
              minWidth: coords.width,
              width: 'max-content',
              maxWidth: 'min(420px, calc(100vw - 32px))',
              maxHeight: '300px',
              ...(direction === 'up'
                ? { bottom: window.innerHeight - coords.top + 4 }
                : { top: coords.bottom + 4 })
            }}
          >
            <div className="p-2 border-b border-gray-50 dark:border-white/5 space-y-1.5">
              <input
                autoFocus
                type="text"
                className="w-full bg-gray-50 dark:bg-[#0b1120] border-none rounded-lg px-3 py-1.5 text-xs outline-none focus:ring-1 focus:ring-blue-500/30 text-gray-900 dark:text-white shadow-inner"
                placeholder="Digite para buscar..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                onClick={(e) => e.stopPropagation()}
              />
              {allTags.length > 0 && (
                <div className="flex flex-wrap gap-1 pt-1" onClick={(e) => e.stopPropagation()}>
                  <button
                    type="button"
                    onClick={() => setSelectedTag(null)}
                    className={`px-2 py-0.5 rounded text-[9px] font-black uppercase tracking-wider transition-all ${
                      !selectedTag 
                        ? 'bg-blue-500 text-white shadow-md shadow-blue-500/20' 
                        : 'bg-gray-100 dark:bg-slate-800 text-gray-500 dark:text-slate-400 hover:bg-gray-200 dark:hover:bg-slate-750 hover:text-gray-800 dark:hover:text-white'
                    }`}
                  >
                    Todos
                  </button>
                  {allTags.map(tag => (
                    <button
                      type="button"
                      key={tag}
                      onClick={() => setSelectedTag(selectedTag === tag ? null : tag)}
                      className={`px-2 py-0.5 rounded text-[9px] font-black uppercase tracking-wider transition-all ${
                        selectedTag === tag 
                          ? 'bg-blue-500 text-white shadow-md shadow-blue-500/20' 
                          : 'bg-gray-100 dark:bg-slate-800 text-gray-500 dark:text-slate-400 hover:bg-gray-200 dark:hover:bg-slate-750 hover:text-gray-800 dark:hover:text-white'
                      }`}
                    >
                      {tag}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div
              role="listbox"
              style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}
              className="max-h-60 overflow-y-auto overflow-x-hidden no-scrollbar p-1"
            >
              {/* Opção para criar nova etiqueta caso o termo digitado ainda não exista e não esteja selecionado */}
              {canCreateTag && (
                <div
                  className="p-2.5 text-xs rounded-lg cursor-pointer transition-colors flex items-center justify-between mb-1 bg-blue-500/10 hover:bg-blue-500/20 text-blue-400 font-bold border border-blue-500/20"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleToggle(cleanSearchTerm.slice(0, 25));
                    setSearchTerm("");
                  }}
                >
                  <span className="truncate">
                    + Criar etiqueta: <strong className="underline">{cleanSearchTerm.slice(0, 25)}</strong>
                  </span>
                  <span className="text-[10px] bg-blue-500 text-white px-2 py-0.5 rounded font-extrabold shrink-0">
                    ADICIONAR
                  </span>
                </div>
              )}

              {displayOptions.length === 0 && !searchTerm.trim() ? (
                <div className="p-3 text-center text-gray-500 text-[10px] italic">Nenhum resultado encontrado</div>
              ) : (
                displayOptions.map(opt => {
                  const active = isSelected(opt.value);
                  const isNone = opt.value === "" && !String(opt.label || '').toLowerCase().includes('todos');
                  return (
                    <div
                      key={opt.value !== "" && opt.value !== undefined ? String(opt.value) : `empty-${opt.label}`}
                      className={`p-2.5 text-xs rounded-lg cursor-pointer transition-colors flex items-center justify-between mb-0.5 last:mb-0 ${active ? 'bg-blue-500 text-white font-bold' : isNone ? 'text-gray-500 italic hover:bg-gray-100 dark:hover:bg-white/5' : 'hover:bg-blue-50 dark:hover:bg-blue-900/40 text-gray-800 dark:text-gray-200'}`}
                      onClick={(e) => {
                        e.stopPropagation();
                        handleToggle(opt.value);
                      }}
                    >
                      <div className="flex items-center justify-between w-full gap-2 min-w-0">
                        <span className="truncate">
                          {opt.is_pinned && !String(opt.label).includes('📌') && <span className="mr-1">📌</span>}
                          {opt.label}
                        </span>
                        <div className="flex items-center flex-wrap gap-1 justify-end shrink-0">
                          {opt.templateMeta?.category && (
                            <span
                              title={`Categoria: ${opt.templateMeta.category === 'UTILITY' ? 'Utilidade' : opt.templateMeta.category === 'AUTHENTICATION' ? 'Autenticação' : 'Marketing'}`}
                              className={`px-1.5 py-0.5 rounded text-[9px] font-black uppercase tracking-wider ${
                                active
                                  ? 'bg-white/20 text-white'
                                  : opt.templateMeta.category === 'UTILITY'
                                    ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/25'
                                    : opt.templateMeta.category === 'AUTHENTICATION'
                                      ? 'bg-sky-500/15 text-sky-400 border border-sky-500/25'
                                      : 'bg-pink-500/15 text-pink-400 border border-pink-500/25'
                              }`}
                            >
                              {opt.templateMeta.category === 'UTILITY'
                                ? 'Utilidade'
                                : opt.templateMeta.category === 'AUTHENTICATION'
                                  ? 'Auth'
                                  : 'Marketing'}
                            </span>
                          )}
                          {opt.templateMeta?.mediaType && (
                            <span
                              title={`Contém mídia (${opt.templateMeta.mediaType})`}
                              className={`inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[9px] font-bold ${
                                active
                                  ? 'bg-white/20 text-white'
                                  : 'bg-purple-500/15 text-purple-300 border border-purple-500/25'
                              }`}
                            >
                              {opt.templateMeta.mediaType === 'IMAGE' && <FiImage size={10} />}
                              {opt.templateMeta.mediaType === 'VIDEO' && <FiVideo size={10} />}
                              {opt.templateMeta.mediaType === 'DOCUMENT' && <FiFileText size={10} />}
                              <span>
                                {opt.templateMeta.mediaType === 'IMAGE'
                                  ? 'Img'
                                  : opt.templateMeta.mediaType === 'VIDEO'
                                    ? 'Vídeo'
                                    : 'Doc'}
                              </span>
                            </span>
                          )}
                          {opt.templateMeta?.varsCount > 0 && (
                            <span
                              title={`${opt.templateMeta.varsCount} variável(is)`}
                              className={`inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[9px] font-bold ${
                                active
                                  ? 'bg-white/20 text-white'
                                  : 'bg-blue-500/15 text-blue-300 border border-blue-500/25'
                              }`}
                            >
                              <FiCode size={10} />
                              <span>{opt.templateMeta.varsCount}</span>
                            </span>
                          )}
                          {opt.templateMeta?.buttonsCount > 0 && (
                            <span
                              title={`${opt.templateMeta.buttonsCount} botão(ões)`}
                              className={`inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[9px] font-bold ${
                                active
                                  ? 'bg-white/20 text-white'
                                  : 'bg-amber-500/15 text-amber-300 border border-amber-500/25'
                              }`}
                            >
                              <FiMousePointer size={10} />
                              <span>{opt.templateMeta.buttonsCount}</span>
                            </span>
                          )}
                          {opt.tags && opt.tags.length > 0 && (
                            opt.tags.map(t => (
                              <span key={t} className={`px-1.5 py-0.2 rounded text-[8px] font-bold truncate ${active ? 'bg-white/20 text-white border border-white/10' : 'bg-slate-100 dark:bg-slate-800 text-blue-600 dark:text-blue-400 border border-blue-500/10'}`}>
                                {t}
                              </span>
                            ))
                          )}
                        </div>
                      </div>
                      {active && <FiCheck size={12} className="ml-2 shrink-0" />}
                    </div>
                  );
                })
              )}
            </div>
            {isMulti && (
              <div className="p-2 border-t border-gray-50 dark:border-white/5 bg-gray-50 dark:bg-[#0b1120]/50 flex justify-end">
                <button
                  onClick={() => setIsOpen(false)}
                  className="text-[10px] font-bold text-blue-600 bg-white dark:bg-[#1e293b] px-4 py-1.5 rounded-lg border border-blue-500/20 hover:bg-blue-50 dark:hover:bg-blue-500/10 transition-colors"
                >
                  Concluir
                </button>
              </div>
            )}
          </div>
        </>,
        document.body
      )}
    </div>
  );
};

export default SearchableSelect;
