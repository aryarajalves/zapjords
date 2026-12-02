import React, { useState, useRef, useEffect } from 'react';

const DEFAULT_VARIABLES = [
  { token: '{{name}}', label: 'Nome completo' },
  { token: '{{first_name}}', label: 'Primeiro nome' },
  { token: '{{email}}', label: 'E-mail' },
  { token: '{{phone}}', label: 'Telefone / WhatsApp' },
  { token: '{{product_name}}', label: 'Nome do produto' },
  { token: '{{nascimento_data}}', label: 'Data de nascimento' },
  { token: '{{senha_compartilhada}}', label: 'Senha única (Comunidade + Bússola)' },
];

export default function McpVariablePickerButton({ onSelect, customFieldsMapping = {}, extraVariables = [], fieldLabel }) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef(null);

  useEffect(() => {
    if (!open) return;
    const handleOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, [open]);

  const customVars = Object.keys(customFieldsMapping || {}).map((key) => ({
    token: `{{${key}}}`,
    label: `Personalizado: ${key}`,
  }));

  const allVars = [...DEFAULT_VARIABLES, ...extraVariables, ...customVars];

  return (
    <div ref={containerRef} className="relative shrink-0">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label={`Inserir variável em ${fieldLabel}`}
        title="Inserir variável dinâmica"
        className="h-[30px] px-2 rounded-lg bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-400 border border-indigo-500/20 text-[10px] font-mono font-bold cursor-pointer"
      >
        {'{ }'}
      </button>

      {open && (
        <div
          role="menu"
          className="absolute right-0 top-full mt-1 w-56 max-h-56 overflow-y-auto rounded-xl bg-slate-900 border border-white/15 shadow-2xl p-1.5 z-50 space-y-0.5"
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
      )}
    </div>
  );
}
