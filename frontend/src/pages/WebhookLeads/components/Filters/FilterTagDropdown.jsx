import React, { useState, useRef, useEffect } from 'react';
import { FiTag, FiChevronDown, FiSearch, FiX } from 'react-icons/fi';

import useLabelFolderGroups from '../../../../hooks/useLabelFolderGroups';
import { groupNamesByFolder, allSelected, toggleFolderSelection } from '../../../../utils/labelFolders';
import { FolderGroupHeader, folderActionClass, useCollapsedGroups } from '../../../../components/LabelFolderGroups';

export default function FilterTagDropdown({
  selectedTags = [],
  setSelectedTags,
  tagMode = 'OR',
  setTagMode,
  excludedTags = [],
  setExcludedTags,
  availableTags = [],
  tagCounts = {},
  compact = false,
  buttonId = 'contacts-tag-filter-btn'
}) {
  const [tagDropdownOpen, setTagDropdownOpen] = useState(false);
  const [tagSearch, setTagSearch] = useState('');
  const tagDropdownRef = useRef(null);
  const tagSearchRef = useRef(null);
  const folders = useLabelFolderGroups(undefined, tagDropdownOpen);
  const { isCollapsed, toggle: toggleGroup } = useCollapsedGroups();

  // Fecha o dropdown de etiquetas ao clicar fora
  useEffect(() => {
    function handleTagClickOutside(e) {
      if (tagDropdownRef.current && !tagDropdownRef.current.contains(e.target)) {
        setTagDropdownOpen(false);
        setTagSearch('');
      }
    }
    if (tagDropdownOpen) {
      document.addEventListener('mousedown', handleTagClickOutside);
    }
    return () => document.removeEventListener('mousedown', handleTagClickOutside);
  }, [tagDropdownOpen]);

  const handleToggleIncludeTag = (tag) => {
    setExcludedTags(prev => prev.filter(t => t !== tag));
    setSelectedTags(prev =>
      prev.includes(tag) ? prev.filter(t => t !== tag) : [...prev, tag]
    );
  };

  const handleToggleExcludeTag = (tag) => {
    setSelectedTags(prev => prev.filter(t => t !== tag));
    setExcludedTags(prev =>
      prev.includes(tag) ? prev.filter(t => t !== tag) : [...prev, tag]
    );
  };

  const totalActiveTagFilters = selectedTags.length + excludedTags.length;

  // Pasta inteira: "+ Ter" inclui todas (ou tira, se já estavam); "- Não ter" exclui todas
  const handleIncludeFolder = (items) => {
    const lower = new Set(items.map(t => t.toLowerCase()));
    setExcludedTags(prev => prev.filter(t => !lower.has(t.toLowerCase())));
    setSelectedTags(prev => toggleFolderSelection(items, prev));
  };

  const handleExcludeFolder = (items) => {
    const lower = new Set(items.map(t => t.toLowerCase()));
    setSelectedTags(prev => prev.filter(t => !lower.has(t.toLowerCase())));
    setExcludedTags(prev => toggleFolderSelection(items, prev));
  };

  const filteredTags = (availableTags || []).filter(tag =>
    !tagSearch || tag.toLowerCase().includes(tagSearch.toLowerCase())
  );
  const { groups: folderGroups, rest: tagsWithoutFolder } = groupNamesByFolder(filteredTags, folders);

  const renderTag = (tag, keyPrefix) => {
                const isIncluded = selectedTags.includes(tag);
                const isExcluded = excludedTags.includes(tag);
                return (
                  <div
                    key={`${keyPrefix}-${tag}`}
                    className={`flex items-center justify-between gap-2 px-3 py-1.5 rounded-xl transition-all ${
                      isIncluded
                        ? 'bg-purple-50 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-800/40'
                        : isExcluded
                        ? 'bg-rose-50 dark:bg-rose-900/30 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800/40'
                        : 'hover:bg-gray-50 dark:hover:bg-gray-700/50 text-gray-700 dark:text-gray-300'
                    }`}
                  >
                    <span className="truncate text-xs font-bold" title={tag}>
                      {tag}
                      {typeof tagCounts[tag] === 'number' && (
                        <span className="ml-1 font-medium text-gray-400">({tagCounts[tag]})</span>
                      )}
                    </span>
                    
                    <div className="flex items-center gap-1 flex-shrink-0">
                      <button
                        type="button"
                        title="Precisa Ter (Incluir)"
                        onClick={() => handleToggleIncludeTag(tag)}
                        className={`px-2 py-0.5 rounded-lg text-[10px] font-black uppercase transition-all cursor-pointer ${
                          isIncluded
                            ? 'bg-purple-600 text-white shadow-sm'
                            : 'bg-gray-200/60 dark:bg-gray-700 text-gray-500 hover:bg-purple-100 hover:text-purple-600'
                        }`}
                      >
                        {isIncluded ? '✓ Ter' : '+ Ter'}
                      </button>
                      <button
                        type="button"
                        title="Não Pode Ter (Excluir)"
                        onClick={() => handleToggleExcludeTag(tag)}
                        className={`px-2 py-0.5 rounded-lg text-[10px] font-black uppercase transition-all cursor-pointer ${
                          isExcluded
                            ? 'bg-rose-600 text-white shadow-sm'
                            : 'bg-gray-200/60 dark:bg-gray-700 text-gray-500 hover:bg-rose-100 hover:text-rose-600'
                        }`}
                      >
                        {isExcluded ? '✕ Não Ter' : '- Não Ter'}
                      </button>
                    </div>
                  </div>
                );
  };

  return (
    <div className="relative" ref={tagDropdownRef}>
      <button
        id={buttonId}
        type="button"
        onClick={() => setTagDropdownOpen(o => !o)}
        className={`w-full flex items-center justify-between gap-2 ${compact ? 'px-2 py-1.5 rounded-lg text-xs' : 'px-4 py-2.5 rounded-xl text-sm'} font-medium border transition-all outline-none cursor-pointer
          ${totalActiveTagFilters > 0
            ? 'bg-purple-600 text-white border-purple-600 shadow-md shadow-purple-200 dark:shadow-purple-900/40 font-semibold'
            : 'bg-gray-50 dark:bg-gray-900 border-gray-200 dark:border-gray-700 text-gray-600 dark:text-gray-300 hover:border-purple-400'
          }`}
      >
        <span className="flex items-center gap-2 truncate">
          <FiTag size={15} className="flex-shrink-0" />
          <span className="truncate">
            {totalActiveTagFilters > 0
              ? `${selectedTags.length > 0 ? `+${selectedTags.length}${selectedTags.length >= 2 ? ` (${tagMode === 'AND' ? 'E' : 'OU'})` : ''}` : ''} ${excludedTags.length > 0 ? `-${excludedTags.length}` : ''}`
              : 'Todas as Etiquetas'
            }
          </span>
        </span>
        <FiChevronDown
          size={15}
          className={`flex-shrink-0 transition-transform duration-200 ${tagDropdownOpen ? 'rotate-180' : ''}`}
        />
      </button>

      {tagDropdownOpen && (
        <div
          className={`absolute top-full ${compact ? 'left-0' : 'left-0 right-0'} mt-2 z-50 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-2xl shadow-2xl overflow-hidden`}
          style={{ minWidth: '280px' }}
        >
          <div className="p-3 border-b border-gray-100 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/50">
            <div className="relative">
              <FiSearch className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={13} />
              <input
                ref={tagSearchRef}
                id="contacts-tag-search-input"
                type="text"
                placeholder="Buscar etiqueta..."
                value={tagSearch}
                onChange={(e) => setTagSearch(e.target.value)}
                className="w-full pl-8 pr-3 py-1.5 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg text-sm focus:ring-2 focus:ring-purple-500 outline-none transition-all dark:text-gray-200"
              />
              {tagSearch && (
                <button
                  type="button"
                  onClick={() => setTagSearch('')}
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 cursor-pointer"
                >
                  <FiX size={12} />
                </button>
              )}
            </div>
          </div>

          {/* Seletor de Modo de Combinação de Etiquetas (E / OU) */}
          {selectedTags.length >= 2 && (
            <div className="p-2.5 bg-purple-50/70 dark:bg-purple-950/40 border-b border-purple-100 dark:border-purple-900/50">
              <div className="flex items-center justify-between gap-1 mb-1.5 px-0.5">
                <span className="text-[11px] font-bold uppercase tracking-wider text-purple-700 dark:text-purple-300">
                  Regra de Filtro:
                </span>
                <span className="text-[10px] text-gray-500 dark:text-gray-400">
                  {tagMode === 'AND' ? 'Exige todas as etiquetas juntas' : 'Soma contatos de cada etiqueta'}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-1.5 p-1 bg-white/80 dark:bg-gray-900/80 rounded-xl border border-purple-100 dark:border-purple-900/40 shadow-inner">
                <button
                  id="tag-mode-or-btn"
                  type="button"
                  onClick={() => setTagMode?.('OR')}
                  className={`py-1 px-2 rounded-lg text-xs font-bold transition-all flex items-center justify-center gap-1 cursor-pointer ${
                    tagMode === 'OR'
                      ? 'bg-purple-600 text-white shadow-sm shadow-purple-600/30'
                      : 'text-gray-600 dark:text-gray-400 hover:text-purple-600 dark:hover:text-purple-300 hover:bg-purple-50/50 dark:hover:bg-purple-900/20'
                  }`}
                >
                  <span>Qualquer (OU)</span>
                </button>

                <button
                  id="tag-mode-and-btn"
                  type="button"
                  onClick={() => setTagMode?.('AND')}
                  className={`py-1 px-2 rounded-lg text-xs font-bold transition-all flex items-center justify-center gap-1 cursor-pointer ${
                    tagMode === 'AND'
                      ? 'bg-purple-600 text-white shadow-sm shadow-purple-600/30'
                      : 'text-gray-600 dark:text-gray-400 hover:text-purple-600 dark:hover:text-purple-300 hover:bg-purple-50/50 dark:hover:bg-purple-900/20'
                  }`}
                >
                  <span>Todas (E)</span>
                </button>
              </div>
            </div>
          )}

          <div className="max-h-60 overflow-y-auto p-2 space-y-1">
            <button
              id="contacts-tag-option-all"
              type="button"
              onClick={() => { setSelectedTags([]); setExcludedTags([]); setTagDropdownOpen(false); setTagSearch(''); }}
              className={`w-full text-left px-3 py-2 rounded-lg text-sm font-medium transition-colors cursor-pointer
                ${totalActiveTagFilters === 0
                  ? 'bg-purple-600 text-white'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-purple-50 dark:hover:bg-purple-900/20 hover:text-purple-700'
                }`}
            >
              Todas as Etiquetas
            </button>

            {filteredTags.length > 0 && (
              <div className="mx-1 my-1 border-t border-dashed border-gray-100 dark:border-gray-700" />
            )}

            {folderGroups.map(group => (
              <div key={`folder-${group.id}`} data-testid={`tag-filter-folder-${group.id}`}>
                <FolderGroupHeader
                  name={group.name}
                  count={group.items.length}
                  collapsed={isCollapsed(group.id)}
                  onToggle={() => toggleGroup(group.id)}
                  actions={(
                    <>
                      <button
                        type="button"
                        title="Precisa ter alguma etiqueta desta pasta"
                        onClick={() => handleIncludeFolder(group.items)}
                        className={folderActionClass(allSelected(group.items, selectedTags), 'purple')}
                      >
                        + Ter
                      </button>
                      <button
                        type="button"
                        title="Não pode ter nenhuma etiqueta desta pasta"
                        onClick={() => handleExcludeFolder(group.items)}
                        className={folderActionClass(allSelected(group.items, excludedTags), 'rose')}
                      >
                        - Não ter
                      </button>
                    </>
                  )}
                />
                {!isCollapsed(group.id) && group.items.map(tag => renderTag(tag, `f${group.id}`))}
              </div>
            ))}

            {folderGroups.length > 0 && tagsWithoutFolder.length > 0 && (
              <FolderGroupHeader
                name="Sem pasta"
                isNoFolder
                count={tagsWithoutFolder.length}
                collapsed={isCollapsed('none')}
                onToggle={() => toggleGroup('none')}
              />
            )}
            {!isCollapsed('none') && tagsWithoutFolder.map(tag => renderTag(tag, 'none'))}

            {tagSearch && availableTags?.filter(tag =>
              tag.toLowerCase().includes(tagSearch.toLowerCase())
            ).length === 0 && (
              <p className="text-center text-xs text-gray-400 py-4">
                Nenhuma etiqueta encontrada
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
