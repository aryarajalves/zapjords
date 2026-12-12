import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import PlatformAudit from './index';
import { isSafeButtonToClick } from './utils/uiAuditRunner';

const mockToastSuccess = vi.fn();
const mockToastError = vi.fn();
const mockRunBackgroundUiAudit = vi.fn();

vi.mock('react-hot-toast', () => ({
  toast: {
    success: (...args) => mockToastSuccess(...args),
    error: (...args) => mockToastError(...args),
  },
}));

vi.mock('./utils/uiAuditRunner', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    runBackgroundUiAudit: (...args) => mockRunBackgroundUiAudit(...args),
  };
});

describe('PlatformAudit (Auditoria de Plataforma)', () => {
  const sampleAudit = {
    id: 2,
    trigger_type: 'manual',
    status: 'warning',
    duration_ms: 6101,
    error_count: 0,
    warning_count: 1,
    avg_db_query_ms: 0.37,
    max_db_query_ms: 0.53,
    total_sql_queries: 10,
    created_at: '2026-12-12T02:35:27Z',
    issues: [
      {
        severity: 'warning',
        category: 'Integração',
        section: 'Alertas de Infraestrutura (Webhook)',
        message: 'Nenhuma URL de webhook configurada para alertas de RAM, CPU e Banco.',
        recommendation: 'Acesse Servidor e Logs > Infraestrutura > Configurações de Alertas e informe uma URL.',
      },
    ],
    perf_metrics: {
      integrations: [
        { name: 'Banco de Dados (POSTGRESQL)', status: 'ok', detail: 'Conectado e respondendo em 0.35 ms.' },
      ],
      sql_modules: [
        { name: 'Usuários e Perfis', records: 2, queries: 1, duration_ms: 1.42, speed: 'fast' },
      ],
      ui_audit: {
        duration_ms: 1200,
        total_screens: 2,
        total_buttons_tested: 5,
        screens: [
          { id: 'task_board', label: 'Quadro de Tarefas', status: 'ok', buttons_tested: 3, duration_ms: 500, errors: [] },
          { id: 'users', label: 'Gestão de Usuários', status: 'ok', buttons_tested: 2, duration_ms: 700, errors: [] },
        ],
      },
    },
  };

  beforeEach(() => {
    vi.clearAllMocks();
    Object.assign(navigator, {
      clipboard: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
    global.fetch = vi.fn(async (url, opts) => {
      if (String(url).includes('/system-audit/run') && opts?.method === 'POST') {
        return { ok: true, json: async () => ({ ...sampleAudit, id: 3 }) };
      }
      if (String(url).includes('/ui-audit') && opts?.method === 'PATCH') {
        return { ok: true, json: async () => ({ ...sampleAudit, id: 3 }) };
      }
      if (String(url).includes('/system-audit/history/2') && opts?.method === 'DELETE') {
        return { ok: true, json: async () => ({ status: 'deleted', id: 2 }) };
      }
      return {
        ok: true,
        json: async () => ({ items: [sampleAudit], total: 1, page: 1, total_pages: 1 }),
      };
    });
  });

  it('isSafeButtonToClick bloqueia botões destrutivos/mutação e libera abas e filtros seguros', () => {
    const makeBtn = (text, attrs = {}) => {
      const btn = document.createElement('button');
      btn.textContent = text;
      Object.entries(attrs).forEach(([k, v]) => {
        if (k === 'disabled') btn.disabled = Boolean(v);
        else btn.setAttribute(k, v);
      });
      return btn;
    };

    expect(isSafeButtonToClick(makeBtn('Excluir'))).toBe(false);
    expect(isSafeButtonToClick(makeBtn('Arquivar Funil'))).toBe(false);
    expect(isSafeButtonToClick(makeBtn('Duplicar'))).toBe(false);
    expect(isSafeButtonToClick(makeBtn('Salvar Alterações'))).toBe(false);
    expect(isSafeButtonToClick(makeBtn('Enviar Mensagem'))).toBe(false);
    expect(isSafeButtonToClick(makeBtn('Executar Auditoria Completa'))).toBe(false);
    expect(isSafeButtonToClick(makeBtn('Filtrar', { type: 'submit' }))).toBe(false);
    expect(isSafeButtonToClick(makeBtn('Aba', { disabled: true }))).toBe(false);
    expect(isSafeButtonToClick(makeBtn('Aba', { 'data-audit-ignore': 'true' }))).toBe(false);

    expect(isSafeButtonToClick(makeBtn('Todos (1)', { type: 'button' }))).toBe(true);
    expect(isSafeButtonToClick(makeBtn('Infraestrutura', { role: 'tab' }))).toBe(true);
  });

  it('abre modal centralizado com cronômetro ao executar auditoria completa e fecha automaticamente ao concluir', async () => {
    let resolveUi;
    mockRunBackgroundUiAudit.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveUi = resolve;
        })
    );

    render(<PlatformAudit />);
    await waitFor(() => expect(screen.getByText('Auditoria de Plataforma')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('run-platform-audit-btn'));

    // Modal centralizado com cronômetro deve aparecer
    expect(await screen.findByTestId('audit-progress-modal')).toBeInTheDocument();
    expect(screen.getByTestId('audit-progress-timer')).toBeInTheDocument();

    // Concluir varredura UI
    resolveUi({
      duration_ms: 900,
      total_screens: 1,
      total_buttons_tested: 2,
      screens: [{ id: 'users', label: 'Gestão de Usuários', status: 'ok', buttons_tested: 2, duration_ms: 900, errors: [] }],
    });

    await waitFor(() => {
      expect(screen.queryByTestId('audit-progress-modal')).not.toBeInTheDocument();
      expect(mockToastSuccess).toHaveBeenCalledWith('Auditoria #3 concluída!');
    });
  });

  it('copia relatório completo e problemas detectados com feedback visual e toast', async () => {
    render(<PlatformAudit />);
    const copyReportBtn = await screen.findByTestId('copy-ui-audit-report-btn');

    fireEvent.click(copyReportBtn);
    await waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalledWith(
        expect.stringContaining('RELATÓRIO DE AUDITORIA DE PLATAFORMA #2')
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Relatório completo copiado!');
    });

    fireEvent.click(screen.getByTestId('copy-issues-btn'));
    await waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalledWith(
        expect.stringContaining('Alertas de Infraestrutura (Webhook)')
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Problemas copiados!');
    });
  });

  it('exige confirmação em popup centralizado ao excluir registro do histórico', async () => {
    render(<PlatformAudit />);
    await waitFor(() => expect(screen.getAllByText('#2').length).toBeGreaterThanOrEqual(1));

    fireEvent.click(screen.getByRole('button', { name: /Excluir/i }));
    expect(screen.getByTestId('audit-delete-confirm-modal')).toBeInTheDocument();

    const modal = screen.getByTestId('audit-delete-confirm-modal');
    const confirmBtn = Array.from(modal.querySelectorAll('button')).find((b) => b.textContent === 'Excluir');
    fireEvent.click(confirmBtn);

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/system-audit/history/2'),
        expect.objectContaining({ method: 'DELETE' })
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Auditoria #2 excluída.');
    });
  });
});
