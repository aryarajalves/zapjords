import React, { useState, useRef, useEffect, useCallback } from 'react';
import { createPortal } from 'react-dom';

const DEFAULT_VARIABLES = [
  { token: '{{name}}', label: 'Nome completo' },
  { token: '{{first_name}}', label: 'Primeiro nome' },
  { token: '{{email}}', label: 'E-mail' },
  { token: '{{phone}}', label: 'Telefone / WhatsApp' },
  { token: '{{product_name}}', label: 'Nome do produto' },
  { token: '{{nascimento_data}}', label: 'Data de nascimento' },
  { token: '{{senha_compartilhada}}', label: 'Senha única (Comunidade + Bússola)' },
];

const MENU_WIDTH = 256;
const MENU_EST_HEIGHT = 248;

export default function McpVariablePickerButton({ onSelect, customFieldsMapping = {}, extraVariables = [], fieldLabel }) {
  const [open, setOpen] = useState(false);
  const [menuPos, setMenuPos] = useState({ left: 0, top: 0, bottom: undefined });
  const containerRef = useRef(null);
  const buttonRef = useRef(null);
  const menuRef = useRef(null);

  const updatePosition = useCallback(() => {
    if (!buttonRef.current) return;
    const rect = buttonRef.current.getBoundingClientRect();
    const left = Math.max(8, Math.min(rect.right - MENU_WIDTH, window.innerWidth - MENU_WIDTH - 8));
    const spaceBelow = window.innerHeight - rect.bottom;
    if (spaceBelow < MENU_EST_HEIGHT && rect.top > MENU_EST_HEIGHT) {
      setMenuPos({
        left,
        top: undefined,
        bottom: window.innerHeight - rect.top + 6,
      });
    } else {
      setMenuPos({
        left,
        top: rect.bottom + 6,
        bottom: undefined,
      });
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    updatePosition();

    const handleOutside = (e) => {
      const inContainer = containerRef.current && containerRef.current.contains(e.target);
      const inMenu = menuRef.current && menuRef.current.contains(e.target);
      if (!inContainer && !inMenu) {
        setOpen(false);
      }
    };
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') setOpen(false);
    };

    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleKeyDown);
    window.addEventListener('scroll', updatePosition, true);
    window.addEventListener('resize', updatePosition);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('scroll', updatePosition, true);
      window.removeEventListener('resize', updatePosition);
    };
  }, [open, updatePosition]);

  const customVars = Object.keys(customFieldsMapping || {}).map((key) => ({
    token: `{{${key}}}`,
    label: `Personalizado: ${key}`,
  }));

  const allVars = [...DEFAULT_VARIABLES, ...extraVariables, ...customVars];

  const menuContent = open ? (
    <div
      ref={menuRef}
      role="menu"
      style={{
        position: 'fixed',
        left: menuPos.left,
        top: menuPos.top,
        bottom: menuPos.bottom,
        zIndex: 99999,
        scrollbarWidth: 'none',
        msOverflowStyle: 'none',
      }}
      className="w-64 max-h-60 overflow-y-auto overflow-x-hidden no-scrollbar rounded-xl bg-slate-900 border border-white/15 shadow-2xl p-1.5 space-y-0.5"
    >
      <div className="px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-gray-400">
        Variáveis do Webhook
      </div>
      {allVars.map((item) => (
        <button
          key={item.token}
          type="button"
          onClick={() => {
            onSelect(item.token);
            setOpen(false);
          }}
          className="w-full text-left px-2 py-1.5 rounded-lg hover:bg-indigo-600/20 flex items-center justify-between gap-2 text-[11px] text-gray-200 cursor-pointer"
        >
          <span className="truncate">{item.label}</span>
          <span className="font-mono text-[10px] text-indigo-400 shrink-0">{item.token}</span>
        </button>
      ))}
    </div>
  ) : null;

  return (
    <div ref={containerRef} className="relative shrink-0">
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label={`Inserir variável em ${fieldLabel}`}
        title="Inserir variável dinâmica"
        className="h-[30px] px-2 rounded-lg bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-400 border border-indigo-500/20 text-[10px] font-mono font-bold cursor-pointer"
      >
        {'{ }'}
      </button>

      {menuContent && (typeof document !== 'undefined' ? createPortal(menuContent, document.body) : menuContent)}
    </div>
  );
}
