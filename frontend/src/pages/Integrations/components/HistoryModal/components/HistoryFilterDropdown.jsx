import React, { useState, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { FiChevronDown, FiSearch, FiCheck } from 'react-icons/fi';

const HistoryFilterDropdown = ({
  label,
  ariaLabel,
  value = '',
  onChange,
  options = [],
  searchPlaceholder = 'Filtrar...',
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [coords, setCoords] = useState({ top: 0, bottom: 0, left: 0, width: 200 });
  const [direction, setDirection] = useState('down');
  const triggerRef = useRef(null);
  const menuRef = useRef(null);
  const searchInputRef = useRef(null);

  const selectedOption = options.find((opt) => opt.value === value) || options[0] || { value: '', label: 'TODOS' };

  const filteredOptions = options.filter((opt) =>
    String(opt.label || '').toLowerCase().includes(searchTerm.trim().toLowerCase())
  );

  const updateCoords = () => {
    if (!triggerRef.current) return;
    const rect = triggerRef.current.getBoundingClientRect();
    const spaceBelow = window.innerHeight - rect.bottom;
    setDirection(spaceBelow < 240 ? 'up' : 'down');
    const menuWidth = Math.max(rect.width, 210);
    const maxLeft = Math.max(8, window.innerWidth - menuWidth - 8);
    setCoords({
      top: rect.top,
      bottom: rect.bottom,
      left: Math.min(rect.left, maxLeft),
      width: menuWidth,
    });
  };

  useEffect(() => {
    if (!isOpen) return;
    updateCoords();
    const timer = setTimeout(() => searchInputRef.current?.focus(), 0);

    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        setIsOpen(false);
        setSearchTerm('');
      }
    };

    const handleClickOutside = (e) => {
      if (
        triggerRef.current && !triggerRef.current.contains(e.target) &&
        menuRef.current && !menuRef.current.contains(e.target)
      ) {
        setIsOpen(false);
        setSearchTerm('');
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    document.addEventListener('mousedown', handleClickOutside);
    window.addEventListener('resize', updateCoords);
    window.addEventListener('scroll', updateCoords, true);

    return () => {
      clearTimeout(timer);
      window.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('mousedown', handleClickOutside);
      window.removeEventListener('resize', updateCoords);
      window.removeEventListener('scroll', updateCoords, true);
    };
  }, [isOpen]);

  const handleSelect = (optValue) => {
    onChange?.(optValue);
    setIsOpen(false);
    setSearchTerm('');
  };

  const isActive = Boolean(value);

  return (
    <div ref={triggerRef} className="inline-flex">
      <button
        type="button"
        aria-label={ariaLabel || `Filtrar por ${label}`}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        onClick={() => {
          if (!isOpen) updateCoords();
          setIsOpen((prev) => !prev);
        }}
        className={`flex items-center gap-2 px-3 py-1 rounded-xl border transition-all cursor-pointer ${
          isActive && selectedOption.activePillClass
            ? selectedOption.activePillClass
            : 'bg-white/5 hover:bg-white/10 border-white/5'
        }`}
      >
        <span className="text-[10px] font-black text-gray-400 tracking-wider uppercase whitespace-nowrap">
          {label}:
        </span>
        <span className={`text-xs font-bold whitespace-nowrap ${selectedOption.textClass || 'text-gray-200'}`}>
          {selectedOption.label}
        </span>
        <FiChevronDown
          size={13}
          className={`text-gray-400 transition-transform duration-150 ${isOpen ? 'rotate-180' : ''}`}
        />
      </button>

      {isOpen &&
        createPortal(
          <div
            ref={menuRef}
            role="listbox"
            aria-label={ariaLabel || label}
            style={{
              position: 'fixed',
              left: `${coords.left}px`,
              width: `${coords.width}px`,
              ...(direction === 'down'
                ? { top: `${coords.bottom + 6}px` }
                : { bottom: `${window.innerHeight - coords.top + 6}px` }),
            }}
            className="z-[10050] bg-[#0f172a] border border-white/10 rounded-xl shadow-2xl overflow-hidden"
          >
            <div className="p-2 border-b border-white/10">
              <div className="relative">
                <FiSearch
                  size={12}
                  className="absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none"
                />
                <input
                  ref={searchInputRef}
                  type="text"
                  autoComplete="off"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder={searchPlaceholder}
                  className="w-full bg-[#0b1120] border border-white/10 rounded-lg pl-7 pr-2.5 py-1.5 text-[11px] text-gray-200 placeholder-gray-500 outline-none focus:border-blue-500/60"
                />
              </div>
            </div>

            <div className="max-h-[205px] overflow-y-auto py-1">
              {filteredOptions.length === 0 ? (
                <div className="px-3 py-2.5 text-[11px] text-gray-500 text-center">
                  Nenhuma opção encontrada
                </div>
              ) : (
                filteredOptions.map((opt) => {
                  const selected = opt.value === value;
                  return (
                    <button
                      key={opt.value || '__all__'}
                      type="button"
                      role="option"
                      aria-selected={selected}
                      onClick={() => handleSelect(opt.value)}
                      className={`w-full flex items-center justify-between gap-2 px-3 py-2 text-left text-xs font-semibold transition-colors cursor-pointer ${
                        selected
                          ? 'bg-blue-500/15 text-white'
                          : 'text-gray-300 hover:bg-white/5'
                      }`}
                    >
                      <span className={`truncate ${opt.textClass || ''}`}>{opt.label}</span>
                      {selected && <FiCheck size={13} className="text-blue-400 shrink-0" />}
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
};

export default HistoryFilterDropdown;
