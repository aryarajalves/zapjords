import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, act, waitFor, within } from '@testing-library/react';
import React from 'react';
import Integrations from './Integrations';
import { fetchWithAuth } from '../AuthContext';

// Timeout global de 2 minutos para lidar com a complexidade do componente
vi.setConfig({ testTimeout: 120000 });

// Mock WebSocket
global.WebSocket = vi.fn(function() {
  return {
    send: vi.fn(),
    close: vi.fn(),
    onmessage: null,
    onopen: null,
    onerror: null,
    onclose: null,
  };
});

// Mock values
const mockIntegrations = [
  {
    id: 1,
    name: 'Test Integration',
    platform: 'hotmart',
    mappings: [
      {
        ui_id: 'mapping-1',
        event_type: 'compra_aprovada',
        delay_minutes: 0,
        delay_seconds: 0,
      },
    ],
  },
];

// Comprehensive mocks
vi.mock('../AuthContext', () => ({
  fetchWithAuth: vi.fn(),
}));

const mockActiveClient = { id: 1, name: 'Test Client' };
vi.mock('../contexts/ClientContext', () => ({
  useClient: () => ({ activeClient: mockActiveClient }),
}));

vi.mock('../config', () => ({ API_URL: '/api', WS_URL: 'ws://localhost/api/ws', WEBHOOK_BASE_URL: 'http://localhost' }));
vi.mock('react-hot-toast', () => ({ toast: { success: vi.fn(), error: vi.fn(), loading: vi.fn(() => 'mock-toast-id'), dismiss: vi.fn() } }));
vi.mock('../components/ConfirmModal', () => ({
  default: ({ isOpen, onConfirm, title, confirmText = 'Confirmar' }) => {
    if (!isOpen) return null;
    return (
      <div>
        <h3>{title}</h3>
        <button onClick={onConfirm}>{confirmText}</button>
      </div>
    );
  }
}));
vi.mock('react-icons/fi', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    FiEdit2: () => <span data-testid="edit-icon" />,
  };
});

describe('Integrations Page Interactions', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    
    // Default mock behavior
    vi.mocked(fetchWithAuth).mockImplementation((url) => {
      if (url.includes('dispatches')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ items: [], total: 0 }),
        });
      }
      return Promise.resolve({
        ok: true,
        json: async () => mockIntegrations,
      });
    });
  });

  it('renderiza a página e lista integrações', async () => {
    await act(async () => {
      render(<Integrations />);
    });

    // Removido runOnlyPendingTimers para usar real timers

    await waitFor(() => expect(screen.getByText('Test Integration')).toBeInTheDocument(), { timeout: 20000 });
  });

  it('seleciona todos os registros do histórico e dispara o reenvio em massa', async () => {
    // Mock do histórico
    const mockHistory = [
      { id: 101, event_type: 'compra_aprovada', status: 'processed', created_at: new Date().toISOString(), payload: {} },
      { id: 102, event_type: 'pix_gerado', status: 'processed', created_at: new Date().toISOString(), payload: {} },
    ];

    vi.mocked(fetchWithAuth).mockImplementation((url) => {
      if (url.includes('history')) {
        return Promise.resolve({
          ok: true,
          json: async () => mockHistory,
        });
      }
      return Promise.resolve({
        ok: true,
        json: async () => mockIntegrations,
      });
    });

    await act(async () => {
      render(<Integrations />);
    });

    // Removido runOnlyPendingTimers para usar real timers

    await waitFor(() => expect(screen.getByText('Test Integration')).toBeInTheDocument(), { timeout: 20000 });

    // Abrir histórico
    const integrationRow = screen.getByText('Test Integration').closest('tr');
    const historicoBtn = within(integrationRow).getByText(/Histórico/i);
    fireEvent.click(historicoBtn);

    await waitFor(() => expect(screen.getByRole('button', { name: /^Mais Configurações$/i })).toBeInTheDocument(), { timeout: 20000 });
    fireEvent.click(screen.getByRole('button', { name: /^Mais Configurações$/i }));

    await waitFor(() => expect(screen.getByText(/Selecionar Todos os Registros/i)).toBeInTheDocument(), { timeout: 20000 });

    // Clicar em Selecionar Todos
    const selectAllBtn = screen.getByText(/Selecionar Todos os Registros/i);
    fireEvent.click(selectAllBtn);

    // Verificar se o botão de reenvio em massa apareceu com a contagem correta
    await waitFor(() => expect(screen.getByText(/Reenviar Selecionados \(2\)/i)).toBeInTheDocument(), { timeout: 20000 });

    // Clicar em Reenviar
    const resendBulkBtn = screen.getByText(/Reenviar Selecionados \(2\)/i);
    fireEvent.click(resendBulkBtn);

    // Verificar se o modal premium apareceu
    await waitFor(() => expect(screen.getByText(/Reenviar Webhooks/i)).toBeInTheDocument(), { timeout: 20000 });

    // Confirmar reenvio
    const confirmBtn = screen.getByText(/Confirmar/i);
    fireEvent.click(confirmBtn);

    // Verificar se a API foi chamada
    await waitFor(() => {
        const fetchCalls = vi.mocked(fetchWithAuth).mock.calls;
        const bulkResendCall = fetchCalls.find(call => call[0].includes('bulk-resend'));
        expect(bulkResendCall).toBeDefined();
        expect(JSON.parse(bulkResendCall[1].body)).toEqual([101, 102]);
    }, { timeout: 20000 });
  });

  it('filtra o histórico de webhooks por mapeamento (com/sem mapeamento)', async () => {
    const mockHistory = [
      { id: 101, event_type: 'compra_aprovada', status: 'processed', created_at: new Date().toISOString(), payload: {}, processed_data: { raw_status: 'approved' } },
      { id: 102, event_type: 'evento_desconhecido', status: 'skipped', error_message: 'Nenhum mapeamento encontrado para o evento: evento_desconhecido', created_at: new Date().toISOString(), payload: {}, processed_data: { raw_status: 'unknown' } },
    ];

    vi.mocked(fetchWithAuth).mockImplementation((url) => {
      if (url.includes('/history')) {
        if (url.includes('mapping=mapped')) {
          return Promise.resolve({ ok: true, json: async () => [mockHistory[0]] });
        }
        if (url.includes('mapping=unmapped')) {
          return Promise.resolve({ ok: true, json: async () => [mockHistory[1]] });
        }
        return Promise.resolve({ ok: true, json: async () => mockHistory });
      }
      return Promise.resolve({ ok: true, json: async () => mockIntegrations });
    });

    await act(async () => {
      render(<Integrations />);
    });

    await waitFor(() => expect(screen.getByText('Test Integration')).toBeInTheDocument(), { timeout: 20000 });

    const integrationRow = screen.getByText('Test Integration').closest('tr');
    const historicoBtn = within(integrationRow).getByRole('button', { name: /Histórico/i });
    fireEvent.click(historicoBtn);

    await waitFor(() => expect(screen.getByRole('button', { name: /^Mais Configurações$/i })).toBeInTheDocument(), { timeout: 20000 });
    fireEvent.click(screen.getByRole('button', { name: /^Mais Configurações$/i }));

    await waitFor(() => expect(screen.getByText(/Mapeamento:/i)).toBeInTheDocument(), { timeout: 20000 });


    const selects = screen.getAllByRole('combobox');
    const mappingDropdown = selects.find(select => {
      return Array.from(select.options).some(opt => opt.text.includes('COM MAPEAMENTO'));
    });
    expect(mappingDropdown).toBeDefined();

    await waitFor(() => {
      expect(screen.getAllByText(/compra_aprovada|compra aprovada/i).length).toBeGreaterThan(1);
      expect(screen.getAllByText(/evento_desconhecido|evento não detectado/i).length).toBeGreaterThan(1);
    }, { timeout: 20000 });

    fireEvent.change(mappingDropdown, { target: { value: 'mapped' } });

    await waitFor(() => {
      expect(screen.getAllByText(/compra_aprovada|compra aprovada/i).length).toBeGreaterThanOrEqual(1);
      expect(screen.queryAllByText(/evento_desconhecido|evento não detectado/i).length).toBe(0);
    });

    fireEvent.change(mappingDropdown, { target: { value: 'unmapped' } });

    await waitFor(() => {
      expect(screen.queryAllByText(/compra_aprovada|compra aprovada/i).length).toBe(0);
      expect(screen.getAllByText(/evento_desconhecido|evento não detectado/i).length).toBeGreaterThanOrEqual(1);
    });

  });
});
