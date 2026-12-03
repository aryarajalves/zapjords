import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import McpServersTab from './McpServersTab';

vi.mock('../../../AuthContext', () => ({
  fetchWithAuth: vi.fn(async (url) => {
    if (String(url).includes('/mcp-presets')) {
      return {
        ok: true,
        json: async () => ({
          items: [{ id: 1, name: 'Combo Teste', description: 'Combo 1 ano', mcp_actions: [] }],
        }),
      };
    }
    return { ok: true, json: async () => [] };
  }),
  useAuth: () => ({ user: { id: 1, role: 'admin' } }),
}));

vi.mock('react-hot-toast', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

describe('McpServersTab', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.setItem('token', 'fake-jwt');
  });

  it('lista servidores, sincroniza ferramentas e exige confirmação em popup que não fecha ao clicar fora', async () => {
    const serverItem = {
      id: 1,
      name: 'Área de Membros',
      url: 'https://aulas.exemplo.com/mcp',
      auth_type: 'api_key',
      auth_header: 'X-API-Key',
      token_preview: '****1234',
      timeout_seconds: 15,
      is_active: true,
      cached_tools: [],
      last_error: null,
    };

    const fetchMock = vi.fn(async (url, opts = {}) => {
      if (String(url).includes('/mcp-servers/1/sync') && opts.method === 'POST') {
        serverItem.cached_tools = [{ name: 'criar_conta', description: 'Cria conta do aluno' }];
        return {
          ok: true,
          json: async () => ({ server: serverItem, tools: serverItem.cached_tools }),
        };
      }
      if (String(url).includes('/mcp-servers/1') && opts.method === 'DELETE') {
        return { ok: true, json: async () => ({ status: 'success' }) };
      }
      return {
        ok: true,
        json: async () => ({ items: [serverItem], total: 1, page: 1, limit: 50, total_pages: 1 }),
      };
    });
    global.fetch = fetchMock;

    render(<McpServersTab user={{ client_id: 1 }} activeClient={{ id: 1 }} />);

    expect(await screen.findByText('Área de Membros')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Sincronizar Ferramentas'));
    expect(await screen.findByText('criar_conta')).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText('Excluir Área de Membros'));
    const dialog = screen.getByRole('dialog', { name: 'Confirmar exclusão de servidor MCP' });
    expect(dialog).toBeInTheDocument();

    // Clicar no backdrop não deve fechar o popup
    fireEvent.click(dialog.parentElement);
    expect(screen.getByRole('dialog', { name: 'Confirmar exclusão de servidor MCP' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Excluir' }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('/mcp-servers/1'),
        expect.objectContaining({ method: 'DELETE' })
      );
    });
  });

  it('exibe sub-aba Presets / Combos de Ações e carrega os presets salvos', async () => {
    global.fetch = vi.fn(async () => ({
      ok: true,
      json: async () => ({ items: [], total: 0, page: 1, limit: 50, total_pages: 1 }),
    }));

    render(<McpServersTab user={{ client_id: 1 }} activeClient={{ id: 1 }} />);

    const presetsTab = screen.getByRole('tab', { name: /Presets \/ Combos de Ações/i });
    fireEvent.click(presetsTab);

    expect(await screen.findByText('Combo Teste')).toBeInTheDocument();
  });

  it('clicar em Salvar Preset dentro do SettingsModal (<form> pai) não dispara o submit do formulário pai', async () => {
    global.fetch = vi.fn(async () => ({
      ok: true,
      json: async () => ({ items: [], total: 0, page: 1, limit: 50, total_pages: 1 }),
    }));

    const parentSubmit = vi.fn((e) => e.preventDefault());
    render(
      <form onSubmit={parentSubmit}>
        <McpServersTab user={{ client_id: 1 }} activeClient={{ id: 1 }} />
      </form>
    );

    fireEvent.click(screen.getByRole('tab', { name: /Presets \/ Combos de Ações/i }));
    expect(await screen.findByText('Combo Teste')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Novo Preset/i }));
    fireEvent.click(screen.getByRole('button', { name: /Salvar Preset/i }));

    expect(parentSubmit).not.toHaveBeenCalled();
  });
});
