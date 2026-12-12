import React, { useEffect, useState } from 'react';
import { FiDatabase, FiServer, FiShield, FiTerminal, FiZap } from 'react-icons/fi';
import Infrastructure from '../Infrastructure';
import BackupDatabase from '../BackupDatabase';
import LogViewer from '../LogViewer';
import PlatformAudit from './PlatformAudit';
import StressTest from '../StressTest';

const TABS = [
  {
    id: 'log_viewer',
    label: 'Servidor de Logs',
    icon: FiTerminal,
    description: 'Monitoramento e filtros de logs em tempo real',
  },
  {
    id: 'backup_db',
    label: 'Backup Banco',
    icon: FiDatabase,
    description: 'Backups, agendamentos e restauração',
  },
  {
    id: 'infrastructure',
    label: 'Infraestrutura',
    icon: FiServer,
    description: 'CPU, RAM, conexões do banco e alertas',
  },
  {
    id: 'platform_audit',
    label: 'Auditoria de Plataforma',
    icon: FiShield,
    description: 'Saúde do banco, Profiler SQL, integrações e varredura de telas',
    auditIgnore: true,
  },
  {
    id: 'stress_test',
    label: 'Teste de Escala',
    icon: FiZap,
    description: 'Simulação de carga, disparos e webhooks em alta escala',
  },
];

export default function ServerAndLogs({
  initialTab = 'infrastructure',
  onNavigateToHistory,
  onNavigateToIntegrations,
  onNavigateToContacts,
}) {
  const validInitial = TABS.some((t) => t.id === initialTab) ? initialTab : 'infrastructure';
  const [activeTab, setActiveTab] = useState(validInitial);

  useEffect(() => {
    if (TABS.some((t) => t.id === initialTab)) {
      setActiveTab(initialTab);
    }
  }, [initialTab]);

  return (
    <div className="space-y-6">
      <div className="bg-white dark:bg-[#1e293b]/80 backdrop-blur-md border border-gray-200 dark:border-white/10 rounded-2xl p-2 shadow-sm">
        <div
          role="tablist"
          aria-label="Abas de Servidor e Logs"
          className="flex flex-wrap items-center gap-2"
        >
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                data-testid={`server-logs-tab-${tab.id}`}
                data-audit-ignore={tab.auditIgnore ? 'true' : undefined}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-2.5 px-4 py-2.5 rounded-xl text-sm font-semibold transition-all duration-200 cursor-pointer ${
                  isActive
                    ? 'bg-blue-600 text-white shadow-md shadow-blue-600/20'
                    : 'text-gray-600 dark:text-slate-300 hover:bg-gray-100 dark:hover:bg-slate-800/80 hover:text-gray-900 dark:hover:text-white'
                }`}
              >
                <Icon size={16} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div data-testid={`server-logs-panel-${activeTab}`}>
        {activeTab === 'infrastructure' && <Infrastructure />}
        {activeTab === 'backup_db' && <BackupDatabase />}
        {activeTab === 'log_viewer' && <LogViewer />}
        {activeTab === 'platform_audit' && <PlatformAudit />}
        {activeTab === 'stress_test' && (
          <StressTest
            onStartSuccess={onNavigateToHistory}
            onNavigateToHistory={onNavigateToHistory}
            onNavigateToIntegrations={onNavigateToIntegrations}
            onNavigateToContacts={onNavigateToContacts}
          />
        )}
      </div>
    </div>
  );
}
