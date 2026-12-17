import React, { useState, useRef, useEffect, useLayoutEffect } from 'react';
import { createPortal } from 'react-dom';
import { FiDatabase, FiEdit2, FiSlash, FiLock, FiUnlock, FiTrash2, FiMoreVertical } from 'react-icons/fi';
import { toast } from 'react-hot-toast';

const MENU_WIDTH = 236;

const itemClass =
  'w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold rounded-lg transition-colors cursor-pointer text-left disabled:opacity-50 disabled:cursor-not-allowed';

export default function LeadRowActions({
  lead,
  togglingLock,
  onOpenVariables,
  onEdit,
  onOpenBlockModal,
  onUnblockSingle,
  onToggleLock,
  onDelete
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [menuPos, setMenuPos] = useState(null);
  const triggerRef = useRef(null);
  const menuRef = useRef(null);

  const isBlockedOrResting = Boolean(lead.is_really_blocked || lead.resting_expires_at);
  const hasVariables = Boolean(lead.variables && Object.keys(lead.variables).length > 0);

  const closeMenu = () => setMenuOpen(false);

  // Posiciona o menu por cima de tudo (portal + fixed), abrindo para cima se faltar espaço
  useLayoutEffect(() => {
    if (!menuOpen || !triggerRef.current) return;
    const rect = triggerRef.current.getBoundingClientRect();
    const menuHeight = menuRef.current?.offsetHeight || 200;
    const spaceBelow = window.innerHeight - rect.bottom;
    const top = spaceBelow < menuHeight + 12 ? Math.max(8, rect.top - menuHeight - 6) : rect.bottom + 6;
    const left = Math.max(8, Math.min(rect.right - MENU_WIDTH, window.innerWidth - MENU_WIDTH - 8));
    setMenuPos({ top, left });
  }, [menuOpen]);

  useEffect(() => {
    if (!menuOpen) return undefined;
    const handleClickOutside = (e) => {
      if (menuRef.current?.contains(e.target) || triggerRef.current?.contains(e.target)) return;
      closeMenu();
    };
    const handleEscape = (e) => {
      if (e.key === 'Escape') closeMenu();
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEscape);
    window.addEventListener('scroll', closeMenu, true);
    window.addEventListener('resize', closeMenu);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEscape);
      window.removeEventListener('scroll', closeMenu, true);
      window.removeEventListener('resize', closeMenu);
    };
  }, [menuOpen]);

  const runAndClose = (fn) => () => {
    closeMenu();
    fn();
  };

  const handleBlockClick = () => {
    if (isBlockedOrResting && onUnblockSingle) {
      onUnblockSingle(lead);
    } else {
      onOpenBlockModal(lead);
    }
  };

  const handleDeleteClick = () => {
    if (lead.is_locked) {
      toast.error('Não é possível deletar um contato protegido.');
    } else {
      onDelete(lead);
    }
  };

  const blockLabel = lead.is_really_blocked
    ? 'Desbloquear contato'
    : lead.resting_expires_at
    ? 'Remover do repouso'
    : 'Bloquear ou colocar em repouso';

  const menu = menuOpen
    ? createPortal(
        <div
          ref={menuRef}
          role="menu"
          data-testid="lead-row-actions-menu"
          style={{ top: menuPos?.top ?? -9999, left: menuPos?.left ?? -9999, width: MENU_WIDTH }}
          className="fixed z-[9999] p-1.5 rounded-xl border border-gray-200 dark:border-white/10 bg-white/95 dark:bg-[#0f172a]/95 backdrop-blur-xl shadow-2xl shadow-black/20 flex flex-col gap-0.5"
        >
          {hasVariables && (
            <button
              type="button"
              role="menuitem"
              onClick={runAndClose(() => onOpenVariables(lead))}
              className={`${itemClass} text-gray-700 dark:text-gray-200 hover:bg-blue-50 dark:hover:bg-blue-900/20 hover:text-blue-600`}
            >
              <FiDatabase size={14} /> Ver dados / colunas IA
            </button>
          )}
          <button
            type="button"
            role="menuitem"
            onClick={runAndClose(handleBlockClick)}
            className={`${itemClass} ${
              isBlockedOrResting
                ? 'text-emerald-600 dark:text-emerald-400 hover:bg-emerald-50 dark:hover:bg-emerald-900/20'
                : 'text-gray-700 dark:text-gray-200 hover:bg-rose-50 dark:hover:bg-rose-900/20 hover:text-rose-600'
            }`}
          >
            <FiSlash size={14} /> {blockLabel}
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={runAndClose(() => onToggleLock(lead))}
            disabled={togglingLock === lead.id}
            className={`${itemClass} text-gray-700 dark:text-gray-200 hover:bg-amber-50 dark:hover:bg-amber-900/20 hover:text-amber-600`}
          >
            {lead.is_locked ? <FiUnlock size={14} /> : <FiLock size={14} />}
            {lead.is_locked ? 'Remover proteção' : 'Proteger contato'}
          </button>
          <div className="my-1 h-px bg-gray-100 dark:bg-white/5" />
          <button
            type="button"
            role="menuitem"
            onClick={runAndClose(handleDeleteClick)}
            title={lead.is_locked ? 'Contato protegido — remova a proteção para excluir' : undefined}
            className={`${itemClass} ${
              lead.is_locked
                ? 'text-red-400/50'
                : 'text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20 hover:text-red-600'
            }`}
          >
            <FiTrash2 size={14} /> Excluir contato
          </button>
        </div>,
        document.body
      )
    : null;

  return (
    <div className="flex items-center justify-end gap-1.5 pr-2">
      <button
        type="button"
        onClick={() => onEdit(lead)}
        className="p-1.5 text-gray-400 hover:text-blue-500 hover:bg-blue-50 dark:hover:bg-blue-900/20 rounded-lg transition-colors cursor-pointer"
        title="Editar Lead"
      >
        <FiEdit2 size={15} />
      </button>
      <button
        type="button"
        ref={triggerRef}
        onClick={() => setMenuOpen((prev) => !prev)}
        aria-haspopup="menu"
        aria-expanded={menuOpen}
        className={`relative p-1.5 rounded-lg transition-colors cursor-pointer ${
          menuOpen
            ? 'text-blue-500 bg-blue-50 dark:bg-blue-900/20'
            : 'text-gray-400 hover:text-blue-500 hover:bg-blue-50 dark:hover:bg-blue-900/20'
        }`}
        title="Mais opções"
      >
        <FiMoreVertical size={15} />
        {(isBlockedOrResting || lead.is_locked) && !menuOpen && (
          <span
            className={`absolute top-0.5 right-0.5 w-1.5 h-1.5 rounded-full ${
              lead.is_really_blocked ? 'bg-rose-500' : lead.resting_expires_at ? 'bg-amber-500' : 'bg-amber-400'
            }`}
          />
        )}
      </button>
      {menu}
    </div>
  );
}
