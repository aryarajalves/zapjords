import React, { useState, useRef, useEffect, useMemo } from 'react';
import { FiChevronDown, FiCheck, FiX, FiSearch, FiPackage, FiRefreshCw } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';

export const parseProductFilterToArray = (val) => {
  if (!val) return [];
  if (Array.isArray(val)) {
    return Array.from(new Set(val.map((x) => String(x || '').trim()).filter(Boolean)));
  }
  const s = String(val).trim();
  if (!s) return [];
  if (s.startsWith('[')) {
    try {
      const parsed = JSON.parse(s);
      if (Array.isArray(parsed)) {
        return Array.from(new Set(parsed.map((x) => String(x || '').trim()).filter(Boolean)));
      }
    } catch {
      // fallback como nome único
    }
  }
  return [s];
};

export const serializeProductFilterArray = (arr) => {
  const clean = Array.from(new Set((arr || []).map((x) => String(x || '').trim()).filter(Boolean)));
  if (clean.length === 0) return null;
  if (clean.length === 1) return clean[0];
  return JSON.stringify(clean);
};

export const formatProductFilterDisplay = (val) => {
  const arr = parseProductFilterToArray(val);
  if (arr.length === 0) return 'Todos os Produtos / Grupos';
  if (arr.length === 1) return arr[0];
  return arr.join(' ou ');
};

export default function ProductFilterMultiSelect({ value, onChange, products = [], integrationId = null }) {
  const [isOpen, setIsOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [localProducts, setLocalProducts] = useState(products || []);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const containerRef = useRef(null);

  useEffect(() => {
    setLocalProducts(products || []);
  }, [products]);

  const selectedArray = useMemo(() => parseProductFilterToArray(value), [value]);

  const allOptions = useMemo(() => {
    const merged = [...(localProducts || []), ...selectedArray]
      .map((x) => String(x || '').trim())
      .filter(Boolean);
    return Array.from(new Set(merged));
  }, [localProducts, selectedArray]);

  const handleDiscoverProducts = async () => {
    if (!integrationId || isRefreshing) return;
    setIsRefreshing(true);
    try {
      const res = await fetchWithAuth(
        `${API_URL}/webhook-integrations/${integrationId}/discover-products`,
        { method: 'POST' }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Não foi possível atualizar a lista de produtos.');
      }
      const discovered = Array.isArray(data.discovered_products) ? data.discovered_products : [];
      setLocalProducts(discovered);
      toast.success(`Lista atualizada: ${discovered.length} produto(s) encontrado(s).`);
    } catch (err) {
      toast.error(err.message || 'Erro ao atualizar produtos.');
    } finally {
      setIsRefreshing(false);
    }
  };

  const filteredOptions = useMemo(() => {
    const term = searchTerm.trim().toLowerCase();
    if (!term) return allOptions;
    return allOptions.filter((prod) => prod.toLowerCase().includes(term));
  }, [allOptions, searchTerm]);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };
    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [isOpen]);

  const toggleProduct = (prodName) => {
    const exists = selectedArray.includes(prodName);
    const next = exists
      ? selectedArray.filter((p) => p !== prodName)
      : [...selectedArray, prodName];
    onChange(serializeProductFilterArray(next));
  };

  const handleClearAll = () => {
    onChange(null);
    setIsOpen(false);
  };

  const summaryLabel =
    selectedArray.length === 0
      ? 'Todos os Produtos / Grupos'
      : selectedArray.length === 1
        ? selectedArray[0]
        : `${selectedArray.length} produtos selecionados (OU)`;

  return (
    <div ref={containerRef} className="relative space-y-2">
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        className="w-full flex items-center justify-between gap-2 bg-white dark:bg-[#0b1120] border border-gray-200 dark:border-white/10 rounded-xl px-3.5 py-2.5 text-xs font-bold text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500/20 transition-all outline-none shadow-inner cursor-pointer text-left"
      >
        <span className="truncate">{summaryLabel}</span>
        <FiChevronDown
          size={15}
          className={`shrink-0 text-gray-400 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`}
        />
      </button>

      {selectedArray.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {selectedArray.map((prod) => (
            <span
              key={prod}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg text-[10px] font-bold bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20"
            >
              <FiPackage size={10} className="shrink-0" />
              <span className="max-w-[180px] truncate">{prod}</span>
              <button
                type="button"
                aria-label={`Remover ${prod}`}
                onClick={() => toggleProduct(prod)}
                className="hover:text-red-500 dark:hover:text-red-400 transition-colors cursor-pointer"
              >
                <FiX size={11} />
              </button>
            </span>
          ))}
        </div>
      )}

      {isOpen && (
        <div className="absolute z-50 left-0 right-0 mt-1 bg-white dark:bg-[#0f172a] border border-gray-200 dark:border-white/10 rounded-xl shadow-2xl overflow-hidden">
          <div className="p-2 border-b border-gray-100 dark:border-white/10 space-y-1.5">
            <div className="relative">
              <FiSearch size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-400" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Filtrar produtos..."
                className="w-full pl-8 pr-3 py-1.5 bg-gray-50 dark:bg-[#0b1120] border border-gray-200 dark:border-white/10 rounded-lg text-xs text-gray-900 dark:text-white placeholder-gray-400 outline-none focus:border-blue-500/50"
              />
            </div>
            {integrationId && (
              <button
                type="button"
                onClick={handleDiscoverProducts}
                disabled={isRefreshing}
                className="w-full flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[10px] font-bold uppercase tracking-wider text-blue-600 dark:text-blue-400 bg-blue-500/10 hover:bg-blue-500/15 transition-colors disabled:opacity-50 cursor-pointer"
              >
                <FiRefreshCw size={11} className={isRefreshing ? 'animate-spin' : ''} />
                <span>{isRefreshing ? 'Atualizando produtos...' : 'Atualizar lista do histórico'}</span>
              </button>
            )}
          </div>

          <div role="listbox" className="max-h-56 overflow-y-auto overflow-x-hidden no-scrollbar p-1.5 space-y-0.5">
            <button
              type="button"
              onClick={handleClearAll}
              className={`w-full flex items-center justify-between px-2.5 py-2 rounded-lg text-xs font-bold transition-colors text-left ${
                selectedArray.length === 0
                  ? 'bg-blue-500/15 text-blue-600 dark:text-blue-400'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-white/5'
              }`}
            >
              <span>Todos os Produtos / Grupos</span>
              {selectedArray.length === 0 && <FiCheck size={14} />}
            </button>

            {filteredOptions.length === 0 ? (
              <div className="px-3 py-3 text-[11px] text-gray-500 text-center">
                Nenhum produto encontrado.
              </div>
            ) : (
              filteredOptions.map((prod) => {
                const isSelected = selectedArray.includes(prod);
                return (
                  <button
                    key={prod}
                    type="button"
                    onClick={() => toggleProduct(prod)}
                    className={`w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-xs font-semibold transition-colors text-left ${
                      isSelected
                        ? 'bg-blue-500/10 text-blue-600 dark:text-blue-300'
                        : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-white/5'
                    }`}
                  >
                    <span
                      className={`w-4 h-4 rounded flex items-center justify-center border shrink-0 transition-colors ${
                        isSelected
                          ? 'bg-blue-600 border-blue-600 text-white'
                          : 'border-gray-300 dark:border-white/20 bg-transparent'
                      }`}
                    >
                      {isSelected && <FiCheck size={11} />}
                    </span>
                    <span className="truncate">{prod}</span>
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
