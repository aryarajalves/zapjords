import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { FiTag, FiChevronDown, FiSearch, FiX, FiCheck, FiPlus } from 'react-icons/fi';

import useLabelFolderGroups from '../../hooks/useLabelFolderGroups';
import { groupNamesByFolder, allSelected, toggleFolderSelection } from '../../utils/labelFolders';
import FolderGroupHeader, { folderActionClass } from './FolderGroupHeader';
import useCollapsedGroups from './useCollapsedGroups';

const keyOf = (n) => String(n || '').trim().toLowerCase();

/** Lista sem vazios e sem repetidos (ignorando maiúsculas), mantendo a 1ª grafia */
export const uniqueLabels = (list = []) => {
  const seen = new Set();
  const out = [];
  list.forEach((raw) => {
    const name = typeof raw === 'object' && raw ? (raw.title || raw.name || raw.label) : raw;
    const clean = String(name || '').trim();
    if (clean && !seen.has(keyOf(clean))) {
      seen.add(keyOf(clean));
      out.push(clean);
    }
  });
  return out;
};

/**
 * Seletor padrão de etiquetas (cadastro único) com agrupamento por pasta.
 * `value` é uma lista de nomes; `allowCreate` deixa digitar uma etiqueta nova e apertar Enter.
 */
export default function LabelMultiSelect({ value = [], onChange, options = [], placeholder = 'Adicione etiquetas...', allowCreate = true, id }) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const [coords, setCoords] = useState(null);
  const boxRef = useRef(null);
  const menuRef = useRef(null);
  const folders = useLabelFolderGroups(undefined, open);
  const { isCollapsed, toggle } = useCollapsedGroups();

  const selected = useMemo(() => uniqueLabels(value), [value]);
  const available = useMemo(() => uniqueLabels([...options, ...selected]), [options, selected]);
  const selectedKeys = useMemo(() => new Set(selected.map(keyOf)), [selected]);
  const filtered = available.filter((n) => !search || keyOf(n).includes(keyOf(search)));
  const { groups, rest } = groupNamesByFolder(filtered, folders);
  const canCreate = allowCreate && search.trim() && !available.some((n) => keyOf(n) === keyOf(search));

  useEffect(() => {
    if (!open) return undefined;
    const place = () => {
      const r = boxRef.current?.getBoundingClientRect();
      if (r) setCoords({ left: r.left, width: r.width, top: r.bottom + 6, up: window.innerHeight - r.bottom < 300, bottom: window.innerHeight - r.top + 6 });
    };
    const close = (e) => {
      if (!boxRef.current?.contains(e.target) && !menuRef.current?.contains(e.target)) { setOpen(false); setSearch(''); }
    };
    place();
    window.addEventListener('resize', place);
    window.addEventListener('scroll', place, true);
    document.addEventListener('mousedown', close);
    return () => {
      window.removeEventListener('resize', place);
      window.removeEventListener('scroll', place, true);
      document.removeEventListener('mousedown', close);
    };
  }, [open]);

  const toggleLabel = (name) => {
    onChange(selectedKeys.has(keyOf(name)) ? selected.filter((n) => keyOf(n) !== keyOf(name)) : [...selected, name]);
  };
  const createLabel = () => {
    const clean = search.trim().replace(/,/g, '').slice(0, 25);
    if (clean && !selectedKeys.has(keyOf(clean))) onChange([...selected, clean]);
    setSearch('');
  };

  const renderItem = (name, prefix) => {
    const isOn = selectedKeys.has(keyOf(name));
    return (
      <button
        type="button"
        key={`${prefix}-${name}`}
        onClick={() => toggleLabel(name)}
        className={`w-full flex items-center justify-between gap-2 px-3 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${isOn ? 'bg-blue-500/10 text-blue-600 dark:text-blue-300' : 'text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-white/5'}`}
      >
        <span className="truncate" title={name}>{name}</span>
        {isOn && <FiCheck size={12} className="shrink-0" />}
      </button>
    );
  };

  const menu = open && coords && createPortal(
    <div
      ref={menuRef}
      data-testid="label-multiselect-menu"
      className="fixed z-[100000] bg-white dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 rounded-2xl shadow-2xl overflow-hidden"
      style={coords.up ? { left: coords.left, width: coords.width, bottom: coords.bottom } : { left: coords.left, width: coords.width, top: coords.top }}
    >
      <div className="p-2 border-b border-gray-100 dark:border-white/5">
        <div className="relative">
          <FiSearch className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={13} />
          <input
            autoFocus
            type="text"
            value={search}
            placeholder={allowCreate ? 'Buscar ou criar etiqueta...' : 'Buscar etiqueta...'}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); if (canCreate) createLabel(); else if (filtered.length === 1) toggleLabel(filtered[0]); } }}
            className="w-full pl-8 pr-3 py-1.5 bg-gray-50 dark:bg-[#0b1120] border border-gray-200 dark:border-white/5 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500/20 dark:text-gray-200"
          />
        </div>
      </div>
      <div className="max-h-64 overflow-y-auto p-2 space-y-0.5">
        {canCreate && (
          <button type="button" onClick={createLabel} className="w-full flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-bold text-blue-600 dark:text-blue-300 hover:bg-blue-500/10 cursor-pointer">
            <FiPlus size={12} /> Criar "{search.trim()}"
          </button>
        )}
        {groups.map((g) => (
          <div key={`folder-${g.id}`} data-testid={`label-multiselect-folder-${g.id}`}>
            <FolderGroupHeader
              name={g.name}
              count={g.items.length}
              collapsed={isCollapsed(g.id)}
              onToggle={() => toggle(g.id)}
              actions={(
                <button type="button" title="Marcar/desmarcar todas desta pasta" onClick={() => onChange(toggleFolderSelection(g.items, selected))} className={folderActionClass(allSelected(g.items, selected), 'blue')}>
                  Todas
                </button>
              )}
            />
            {!isCollapsed(g.id) && g.items.map((n) => renderItem(n, `f${g.id}`))}
          </div>
        ))}
        {groups.length > 0 && rest.length > 0 && (
          <FolderGroupHeader name="Sem pasta" isNoFolder count={rest.length} collapsed={isCollapsed('none')} onToggle={() => toggle('none')} />
        )}
        {!isCollapsed('none') && rest.map((n) => renderItem(n, 'none'))}
        {filtered.length === 0 && !canCreate && <p className="text-center text-xs text-gray-400 py-4">Nenhuma etiqueta encontrada</p>}
      </div>
    </div>,
    document.body
  );

  return (
    <div className="w-full" id={id}>
      <div
        ref={boxRef}
        role="button"
        tabIndex={0}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setOpen((o) => !o); } }}
        className="flex items-center justify-between gap-2 w-full min-h-[42px] py-1.5 px-3 text-sm bg-gray-50 dark:bg-[#0b1120] text-gray-900 dark:text-white border border-gray-100 dark:border-white/5 rounded-xl cursor-pointer focus-within:ring-2 focus-within:ring-blue-500/20 transition-all"
      >
        <div className="flex flex-wrap gap-1.5 min-w-0">
          {selected.length === 0 && (
            <span className="flex items-center gap-2 text-gray-400"><FiTag size={14} /> {placeholder}</span>
          )}
          {selected.map((n) => (
            <span key={n} className="bg-blue-500/10 dark:bg-blue-500/20 text-blue-600 dark:text-blue-300 px-2.5 py-1 rounded-lg text-[10px] font-black flex items-center gap-1.5 border border-blue-500/20">
              {n}
              <button type="button" title={`Remover etiqueta ${n}`} onClick={(e) => { e.stopPropagation(); toggleLabel(n); }} className="hover:text-red-500 cursor-pointer">
                <FiX size={10} />
              </button>
            </span>
          ))}
        </div>
        <FiChevronDown size={15} className={`shrink-0 text-gray-400 transition-transform ${open ? 'rotate-180' : ''}`} />
      </div>
      {menu}
    </div>
  );
}
