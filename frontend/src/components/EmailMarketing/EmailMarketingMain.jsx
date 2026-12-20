import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  FiZap,
  FiFileText,
  FiShield,
  FiClock,
  FiMail,
  FiMessageSquare,
  FiFilter,
  FiChevronDown,
  FiCheck,
} from 'react-icons/fi';
import EmailConfigTab from './EmailConfigTab';
import EmailTemplatesTab from './EmailTemplatesTab';
import EmailBulkTab from './EmailBulkTab';
import EmailHistoryTab from './EmailHistoryTab';
import EmailInboundTab from './EmailInboundTab';
import EmailFunnelsTab from './EmailFunnels';

const PRIMARY_TABS = [
  { id: 'bulk', label: 'Disparo em Massa', icon: FiZap },
  { id: 'funnels', label: 'Funis de E-mail', icon: FiFilter },
  { id: 'inbound', label: 'Respostas Recebidas', icon: FiMessageSquare },
];

const MORE_TABS = [
  { id: 'templates', label: 'Templates', icon: FiFileText },
  { id: 'config', label: 'Provedores / SMTP', icon: FiShield },
  { id: 'history', label: 'Histórico', icon: FiClock },
];

export default function EmailMarketingMain() {
  const [activeTab, setActiveTab] = useState('bulk');
  const [moreOpen, setMoreOpen] = useState(false);
  const [menuPos, setMenuPos] = useState({ top: 0, left: 0 });
  const moreBtnRef = useRef(null);
  const menuRef = useRef(null);

  const activeMoreTab = MORE_TABS.find((t) => t.id === activeTab);

  const updateMenuPosition = () => {
    if (!moreBtnRef.current) return;
    const rect = moreBtnRef.current.getBoundingClientRect();
    const menuWidth = 210;
    const left = Math.max(8, Math.min(rect.left, window.innerWidth - menuWidth - 8));
    setMenuPos({ top: rect.bottom + 6, left });
  };

  useEffect(() => {
    if (!moreOpen) return;
    updateMenuPosition();

    const handleOutside = (e) => {
      if (
        moreBtnRef.current?.contains(e.target) ||
        menuRef.current?.contains(e.target)
      ) {
        return;
      }
      setMoreOpen(false);
    };
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') setMoreOpen(false);
    };
    const handleReposition = () => updateMenuPosition();

    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleKeyDown);
    window.addEventListener('resize', handleReposition);
    window.addEventListener('scroll', handleReposition, true);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('resize', handleReposition);
      window.removeEventListener('scroll', handleReposition, true);
    };
  }, [moreOpen]);

  return (
    <div className="space-y-6">
      {/* Cabeçalho */}
      <div className="flex flex-col gap-4 bg-white dark:bg-slate-800/80 backdrop-blur-md p-6 rounded-2xl border border-gray-100 dark:border-white/10 shadow-md">
        <div>
          <h1 className="text-2xl font-black text-gray-800 dark:text-white flex items-center gap-3">
            <div className="p-2.5 bg-blue-600/10 text-blue-600 dark:text-blue-400 rounded-xl">
              <FiMail size={24} />
            </div>
            E-mail Marketing
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
            Envie e-mails corporativos em massa via Brevo, Amazon SES, Resend ou SMTP utilizando as etiquetas dos seus contatos e leads do Kanban.
          </p>
        </div>

        {/* Abas Internas (3 principais + Mais Opções) */}
        <div className="flex flex-wrap items-center gap-2 bg-gray-100 dark:bg-slate-900 p-1.5 rounded-xl border border-gray-200 dark:border-gray-800 self-start">
          {PRIMARY_TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                setActiveTab(id);
                setMoreOpen(false);
              }}
              className={`px-4 py-2 rounded-lg text-xs font-bold transition-all flex items-center gap-1.5 whitespace-nowrap cursor-pointer ${
                activeTab === id
                  ? 'bg-white dark:bg-slate-800 text-blue-600 dark:text-blue-400 shadow-sm'
                  : 'text-gray-600 dark:text-gray-400 hover:text-gray-800 dark:hover:text-white'
              }`}
            >
              <Icon /> {label}
            </button>
          ))}

          <button
            ref={moreBtnRef}
            type="button"
            data-testid="email-tabs-more-btn"
            aria-haspopup="menu"
            aria-expanded={moreOpen}
            onClick={() => setMoreOpen((prev) => !prev)}
            className={`px-4 py-2 rounded-lg text-xs font-bold transition-all flex items-center gap-1.5 whitespace-nowrap cursor-pointer ${
              activeMoreTab
                ? 'bg-white dark:bg-slate-800 text-blue-600 dark:text-blue-400 shadow-sm'
                : 'text-gray-600 dark:text-gray-400 hover:text-gray-800 dark:hover:text-white'
            }`}
          >
            <span>{activeMoreTab ? `Mais Opções · ${activeMoreTab.label}` : 'Mais Opções'}</span>
            <FiChevronDown className={`transition-transform duration-150 ${moreOpen ? 'rotate-180' : ''}`} />
          </button>
        </div>
      </div>

      {moreOpen &&
        createPortal(
          <div
            ref={menuRef}
            role="menu"
            data-testid="email-tabs-more-menu"
            style={{ top: menuPos.top, left: menuPos.left }}
            className="fixed z-[9999] w-[210px] rounded-xl border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-2xl p-1.5 space-y-0.5"
          >
            {MORE_TABS.map(({ id, label, icon: Icon }) => {
              const isSelected = activeTab === id;
              return (
                <button
                  key={id}
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setActiveTab(id);
                    setMoreOpen(false);
                  }}
                  className={`w-full flex items-center justify-between gap-2 px-3 py-2 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                    isSelected
                      ? 'bg-blue-50 dark:bg-blue-500/15 text-blue-600 dark:text-blue-400'
                      : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-slate-800'
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <Icon size={14} /> {label}
                  </span>
                  {isSelected && <FiCheck size={14} />}
                </button>
              );
            })}
          </div>,
          document.body
        )}

      {/* Conteúdo da Aba Ativa */}
      <div>
        {activeTab === 'bulk' && <EmailBulkTab onNavigateHistory={() => setActiveTab('history')} />}
        {activeTab === 'funnels' && <EmailFunnelsTab />}
        {activeTab === 'inbound' && <EmailInboundTab />}
        {activeTab === 'templates' && <EmailTemplatesTab />}
        {activeTab === 'config' && <EmailConfigTab />}
        {activeTab === 'history' && <EmailHistoryTab />}
      </div>
    </div>
  );
}
