import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent, act } from '@testing-library/react';
import React from 'react';
import TeamPerformance from './index';

vi.mock('../../utils/tokenUtils', () => ({
  isTokenExpired: () => false,
  handleSessionExpired: vi.fn(),
}));

const mockFetchWithAuth = vi.fn();
vi.mock('../../AuthContext', () => ({
  fetchWithAuth: (...args) => mockFetchWithAuth(...args),
}));

vi.mock('../../contexts/ClientContext', () => ({
  useClient: () => ({ activeClient: { id: 1, name: 'Empresa Teste' } }),
}));

vi.mock('../../config', () => ({
  API_URL: 'http://localhost:8000/api',
  WS_URL: 'ws://localhost:8000',
}));

let mockWsInstance;
global.WebSocket = vi.fn(function () {
  mockWsInstance = {
    send: vi.fn(),
    close: vi.fn(),
    onopen: null,
    onmessage: null,
    onerror: null,
    onclose: null,
  };
  return mockWsInstance;
});

describe('TeamPerformance Component', () => {
  const mockSellers = [
    { id: 1, full_name: 'Admin Principal', email: 'admin@empresa.com', role: 'super_admin' },
    { id: 10, full_name: 'Carlos Vendedor', email: 'carlos@empresa.com', role: 'vendedor' },
    { id: 11, full_name: 'Mariana Atendente', email: 'mariana@empresa.com', role: 'vendedor' },
  ];

  const mockSummary = {
    period: 'today',
    metrics: {
      selected_period: {
        unique_contacts: 8,
        total_messages: 24,
        avg_response_seconds: 95,
        first_response_seconds: 18,
        max_response_seconds: 600,
        response_samples: 12,
      },
    },
    response_comparison: {
      ai: { avg_response_seconds: 12 },
      human: { avg_response_seconds: 180 },
    },
    sellers_breakdown: [
      {
        actor_key: 'user:10',
        actor_type: 'human',
        is_ai: false,
        seller_id: 10,
        name: 'Carlos Vendedor',
        email: 'carlos@empresa.com',
        role: 'vendedor',
        unique_contacts: 5,
        total_messages: 15,
        avg_response_seconds: 180,
        first_response_seconds: 60,
        max_response_seconds: 600,
        last_message_at: '2026-11-02T10:00:00Z',
      },
      {
        actor_key: 'ai',
        actor_type: 'ai',
        is_ai: true,
        seller_id: null,
        name: 'Agente IA',
        email: 'Etiqueta: agente_ia',
        role: 'ia',
        unique_contacts: 3,
        total_messages: 9,
        avg_response_seconds: 12,
        first_response_seconds: 8,
        max_response_seconds: 20,
        last_message_at: '2026-11-02T09:45:00Z',
      },
    ],
  };

  const mockContacts = {
    total: 2,
    total_pages: 1,
    page: 1,
    items: [
      {
        conversation_id: 101,
        contact_name: 'Cliente João Silva',
        phone: '5511998877665',
        seller_id: 10,
        seller_name: 'Carlos Vendedor',
        is_ai: false,
        messages_count: 4,
        avg_response_seconds: 180,
        first_response_seconds: 60,
        max_response_seconds: 600,
        last_message_at: '2026-11-02T10:00:00Z',
      },
      {
        conversation_id: 102,
        contact_name: 'Cliente Maria Souza',
        phone: '5511991122334',
        seller_id: null,
        seller_name: 'Agente IA',
        is_ai: true,
        messages_count: 2,
        avg_response_seconds: 12,
        first_response_seconds: 8,
        max_response_seconds: 20,
        last_message_at: '2026-11-02T09:45:00Z',
      },
    ],
  };

  beforeEach(() => {
    vi.clearAllMocks();
    mockFetchWithAuth.mockImplementation((url) => {
      if (url.includes('/team-performance/sellers')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ sellers: mockSellers }),
        });
      }
      if (url.includes('/team-performance/ai-config')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ ai_label: 'agente_ia', available_labels: ['agente_ia', 'suporte', 'lead_bussola'] }),
        });
      }
      if (url.includes('/team-performance/summary')) {
        return Promise.resolve({
          ok: true,
          json: async () => mockSummary,
        });
      }
      if (url.includes('/team-performance/contacts')) {
        return Promise.resolve({
          ok: true,
          json: async () => mockContacts,
        });
      }
      return Promise.reject(new Error(`Rota desconhecida: ${url}`));
    });
  });

  it('deve renderizar os 4 cartões principais do período ativo', async () => {
    render(<TeamPerformance onNavigateToChat={vi.fn()} />);

    expect(screen.getByText('Desempenho da Equipe')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('8 contatos')).toBeInTheDocument();
      expect(screen.getByText('1m 35s')).toBeInTheDocument();
      expect(screen.getByText('18s')).toBeInTheDocument();
      expect(screen.getAllByText('10m').length).toBeGreaterThanOrEqual(1);
    });
  });

  it('deve filtrar etiquetas digitando no dropdown de Etiqueta IA', async () => {
    render(<TeamPerformance onNavigateToChat={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByTestId('ai-label-select')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId('ai-label-select'));
    const searchInput = screen.getByTestId('ai-label-select-search');
    fireEvent.change(searchInput, { target: { value: 'bussola' } });

    expect(screen.getByText('lead_bussola')).toBeInTheDocument();
    expect(screen.queryByText('suporte')).toBeNull();
  });

  it('deve exibir estado vazio unificado quando não houver atividade no período', async () => {
    mockFetchWithAuth.mockImplementation((url) => {
      if (url.includes('/team-performance/sellers')) {
        return Promise.resolve({ ok: true, json: async () => ({ sellers: mockSellers }) });
      }
      if (url.includes('/team-performance/ai-config')) {
        return Promise.resolve({ ok: true, json: async () => ({ ai_label: null, available_labels: [] }) });
      }
      if (url.includes('/team-performance/summary')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ period: 'today', metrics: { selected_period: {} }, sellers_breakdown: [] }),
        });
      }
      if (url.includes('/team-performance/contacts')) {
        return Promise.resolve({ ok: true, json: async () => ({ total: 0, total_pages: 1, items: [] }) });
      }
      return Promise.reject(new Error(`Rota desconhecida: ${url}`));
    });

    render(<TeamPerformance onNavigateToChat={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByTestId('team-perf-empty-state')).toBeInTheDocument();
    });
  });

  it('deve listar os vendedores no ranking e os contatos na tabela', async () => {
    render(<TeamPerformance onNavigateToChat={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getAllByText(/Carlos Vendedor/).length).toBeGreaterThanOrEqual(1);
      expect(screen.getAllByText(/Agente IA/).length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText('Cliente João Silva')).toBeInTheDocument();
      expect(screen.getByText('Cliente Maria Souza')).toBeInTheDocument();
    });
  });

  it('deve acionar onNavigateToChat com o ID correto da conversa ao clicar em Abrir no Chat', async () => {
    const mockNavigate = vi.fn();
    render(<TeamPerformance onNavigateToChat={mockNavigate} />);

    await waitFor(() => {
      expect(screen.getByTestId('open-chat-btn-101')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId('open-chat-btn-101'));
    expect(mockNavigate).toHaveBeenCalledWith(101);
  });

  it('deve permitir alterar o período para 7 dias', async () => {
    render(<TeamPerformance onNavigateToChat={vi.fn()} />);

    fireEvent.click(screen.getByTestId('period-btn-7days'));

    await waitFor(() => {
      expect(mockFetchWithAuth).toHaveBeenCalledWith(
        expect.stringContaining('period=7days'),
        expect.anything(),
        1
      );
    });
  });

  it('deve exibir o badge de conexão WebSocket e assinar o cliente ativo', async () => {
    render(<TeamPerformance onNavigateToChat={vi.fn()} />);

    expect(screen.getByTestId('ws-status-badge')).toBeInTheDocument();
    act(() => {
      mockWsInstance?.onopen?.();
    });

    await waitFor(() => {
      expect(screen.getByText('Tempo Real Ativo')).toBeInTheDocument();
    });
  });
});
