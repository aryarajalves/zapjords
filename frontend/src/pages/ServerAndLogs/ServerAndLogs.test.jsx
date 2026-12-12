import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import ServerAndLogs from './index';

vi.mock('../Infrastructure', () => ({
  default: () => <div data-testid="mock-infrastructure-panel">Painel Infraestrutura</div>,
}));

vi.mock('../BackupDatabase', () => ({
  default: () => <div data-testid="mock-backup-panel">Painel Backup Banco</div>,
}));

vi.mock('../LogViewer', () => ({
  default: () => <div data-testid="mock-log-viewer-panel">Painel Servidor de Logs</div>,
}));

vi.mock('./PlatformAudit', () => ({
  default: () => <div data-testid="mock-platform-audit-panel">Painel Auditoria de Plataforma</div>,
}));

vi.mock('../StressTest', () => ({
  default: () => <div data-testid="mock-stress-test-panel">Painel Teste de Escala</div>,
}));

describe('ServerAndLogs (Servidor e Logs)', () => {
  it('renderiza as 5 abas e inicia em Infraestrutura por padrão', () => {
    render(<ServerAndLogs />);

    expect(screen.getByRole('tab', { name: 'Infraestrutura' })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tab', { name: 'Backup Banco' })).toHaveAttribute('aria-selected', 'false');
    expect(screen.getByRole('tab', { name: 'Servidor de Logs' })).toHaveAttribute('aria-selected', 'false');
    expect(screen.getByRole('tab', { name: 'Auditoria de Plataforma' })).toHaveAttribute('aria-selected', 'false');
    expect(screen.getByRole('tab', { name: 'Teste de Escala' })).toHaveAttribute('aria-selected', 'false');
    expect(screen.getByTestId('mock-infrastructure-panel')).toBeInTheDocument();
  });

  it('alterna entre Infraestrutura, Backup Banco, Servidor de Logs, Auditoria de Plataforma e Teste de Escala', () => {
    render(<ServerAndLogs />);

    fireEvent.click(screen.getByRole('tab', { name: 'Backup Banco' }));
    expect(screen.getByTestId('mock-backup-panel')).toBeInTheDocument();
    expect(screen.queryByTestId('mock-infrastructure-panel')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: 'Servidor de Logs' }));
    expect(screen.getByTestId('mock-log-viewer-panel')).toBeInTheDocument();
    expect(screen.queryByTestId('mock-backup-panel')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: 'Auditoria de Plataforma' }));
    expect(screen.getByTestId('mock-platform-audit-panel')).toBeInTheDocument();
    expect(screen.queryByTestId('mock-log-viewer-panel')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: 'Teste de Escala' }));
    expect(screen.getByTestId('mock-stress-test-panel')).toBeInTheDocument();
    expect(screen.queryByTestId('mock-platform-audit-panel')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: 'Infraestrutura' }));
    expect(screen.getByTestId('mock-infrastructure-panel')).toBeInTheDocument();
  });

  it('respeita initialTab quando aberto diretamente em Backup Banco, Servidor de Logs ou Teste de Escala', () => {
    const { rerender } = render(<ServerAndLogs initialTab="backup_db" />);
    expect(screen.getByTestId('mock-backup-panel')).toBeInTheDocument();

    rerender(<ServerAndLogs initialTab="log_viewer" />);
    expect(screen.getByTestId('mock-log-viewer-panel')).toBeInTheDocument();

    rerender(<ServerAndLogs initialTab="stress_test" />);
    expect(screen.getByTestId('mock-stress-test-panel')).toBeInTheDocument();
  });
});
