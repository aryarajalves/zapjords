import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { FiMoreHorizontal } from 'react-icons/fi';

const MENU_WIDTH = 200;

/**
 * Menu "Ver mais configurações" (dropdown ⋯) reutilizável.
 * Recebe uma lista de itens { key, id, label, icon, onClick, className, title, disabled } para
 * crescer verticalmente (e não para a direita) quando novas ações forem criadas.
 * Renderizado via portal para não ser cortado por containers com overflow.
 * Props opcionais (id, title, heading, triggerLabel, buttonClassName) permitem reuso
 * fora da tabela de integrações sem alterar o visual padrão.
 */
export default function IntegrationActionsMenu({
  items,
  id,
  title = 'Ver mais configurações',
  heading = 'Mais configurações',
  triggerLabel,
  buttonClassName,
}) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState({ top: 0, left: 0 });
  const buttonRef = useRef(null);
  const menuRef = useRef(null);

  const updatePosition = () => {
    const rect = buttonRef.current?.getBoundingClientRect();
    if (!rect) return;
    const menuHeight = menuRef.current?.offsetHeight || 0;
    const fitsBelow = rect.bottom + 6 + menuHeight <= window.innerHeight;
    setPosition({
      top: fitsBelow ? rect.bottom + 6 : Math.max(8, rect.top - 6 - menuHeight),
      left: Math.max(8, rect.right - MENU_WIDTH),
    });
  };

  useLayoutEffect(() => {
    if (open) updatePosition();
  }, [open]);

  useEffect(() => {
    if (!open) return undefined;
    const handleOutside = (e) => {
      if (menuRef.current?.contains(e.target) || buttonRef.current?.contains(e.target)) return;
      setOpen(false);
    };
    const handleKey = (e) => { if (e.key === 'Escape') setOpen(false); };
    const close = () => setOpen(false);
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleKey);
    window.addEventListener('resize', close);
    window.addEventListener('scroll', close, true);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleKey);
      window.removeEventListener('resize', close);
      window.removeEventListener('scroll', close, true);
    };
  }, [open]);

  return (
    <>
      <button
        ref={buttonRef}
        id={id}
        type="button"
        onMouseDown={(e) => e.stopPropagation()}
        onClick={(e) => { e.stopPropagation(); setOpen((v) => !v); }}
        title={title}
        aria-label={title}
        aria-haspopup="menu"
        aria-expanded={open}
        className={buttonClassName ? buttonClassName(open) : `shrink-0 p-1.5 rounded-md transition-all active:scale-90 cursor-pointer ${
          open
            ? 'bg-blue-500 text-white'
            : 'text-gray-400 bg-white/5 hover:bg-blue-500/10 hover:text-blue-500'
        }`}
      >
        <FiMoreHorizontal size={14} />
        {triggerLabel && <span>{triggerLabel}</span>}
      </button>

      {open && createPortal(
        <div
          ref={menuRef}
          role="menu"
          style={{ top: position.top, left: position.left, width: MENU_WIDTH }}
          className="fixed z-[9999] py-1.5 rounded-xl border border-gray-200 dark:border-white/10 bg-white/95 dark:bg-gray-900/95 backdrop-blur-xl shadow-2xl shadow-black/40"
        >
          <p className="px-3 pt-1 pb-1.5 text-[9px] font-black uppercase tracking-[0.2em] text-gray-400 dark:text-gray-500">
            {heading}
          </p>
          {items.map((item) => (
            <button
              key={item.key}
              id={item.id}
              type="button"
              disabled={item.disabled}
              role="menuitem"
              title={item.title || item.label}
              onClick={(e) => {
                e.stopPropagation();
                setOpen(false);
                item.onClick();
              }}
              className={`w-full flex items-center gap-2 px-3 py-2 text-xs font-bold text-left transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${
                item.className || 'text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-white/5'
              }`}
            >
              {item.icon}
              {item.label}
            </button>
          ))}
        </div>,
        document.body
      )}
    </>
  );
}
