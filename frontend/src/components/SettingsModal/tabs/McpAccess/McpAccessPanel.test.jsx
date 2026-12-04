import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import McpAccessPanel from './index';
import { buildMcpUrl, buildConfigExample, groupScopes } from './mcpAccessUtils';

vi.mock('react-hot-toast', () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

const CATALOG = [
  { escopo: 'conversas:ler', grupo: 'Conversas', descricao: 'Ler conversas', sensivel: true, escrita: false },
  { escopo: 'contatos:ler', grupo: 'Contatos', descricao: 'Ler contatos', sensivel: false, escrita: false },
  { escopo: 'funis:criar', grupo: 'Funis', descricao: 'Criar funis', sensivel: false, escrita: true },
];

const KEY = {
  id: 7, name: 'Agente IA', token_prefix: 'zv_live_ab12', is_active: true, is_expired: false,
  created_at: '2026-12-01T10:00:00Z', scopes: ['contatos:ler'], expires_at: '2027-03-01T10:00:00Z', last_used_at: null,
};

const USAGE = [
  { id: 1, key_id: 7, key_name: 'Agente IA', tool: 'listar_contatos', success: true, error: null, ip: '10.0.0.1', created_at: '2026-12-02T10:00:00Z' },
];

const mockFetch = () => vi.fn(async (url, opts = {}) => {
  const u = String(url);
  if (u.includes('/api-keys/mcp/scopes')) return { ok: true, json: async () => CATALOG };
  if (u.includes('/api-keys/usage')) return { ok: true, json: async () => USAGE };
  if (u.includes('/api-keys/7/revoke')) return { ok: true, json: async () => ({ status: 'success' }) };
  if (u.endsWith('/api-keys') && opts.method === 'POST') {
    return { ok: true, json: async () => ({ id: 8, name: 'Nova', api_key: 'zv_live_chave_de_teste', scopes: ['conversas:ler'] }) };
  }
  if (u.includes('/api-keys?kind=mcp')) return { ok: true, json: async () => [KEY] };
  return { ok: true, json: async () => [] };
});

describe('mcpAccessUtils', () => {
  it('monta a URL do MCP a partir da URL da API', () => {
    expect(buildMcpUrl('https://zap.exemplo.com/api')).toBe('https://zap.exemplo.com/mcp');
    expect(buildMcpUrl('https://zap.exemplo.com/api/')).toBe('https://zap.exemplo.com/mcp');
  });

  it('agrupa escopos e gera exemplo de configuração com Bearer', () => {
    expect(groupScopes(CATALOG).map((g) => g.name)).toEqual(['Conversas', 'Contatos', 'Funis']);
    const cfg = JSON.parse(buildConfigExample('https://x/mcp', 'zv_live_x'));
    expect(cfg.mcpServers.zapvoice.headers.Authorization).toBe('Bearer zv_live_x');
    expect(cfg.mcpServers.zapvoice.url).toBe('https://x/mcp');
  });
});

describe('McpAccessPanel', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.setItem('token', 'fake-jwt');
  });

  it('lista chaves e uso, avisa sobre escopo sensível e mostra a chave criada uma vez', async () => {
    const fetchMock = mockFetch();
    globalThis.fetch = fetchMock;
    render(<McpAccessPanel user={{ id: 1, client_id: 3 }} activeClient={{ id: 3 }} />);

    expect(await screen.findByText('Agente IA', { selector: 'span' })).toBeInTheDocument();
    expect(screen.getByText('listar_contatos')).toBeInTheDocument();
    expect(screen.getByTestId('mcp-url').textContent).toMatch(/\/mcp$/);
    expect(screen.getByTestId('mcp-config-example').textContent).toContain('zv_live_SUA_CHAVE_AQUI');

    // Sem escopo sensível marcado: sem aviso LGPD
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    fireEvent.click(screen.getByLabelText('conversas:ler'));
    expect(screen.getByRole('alert').textContent).toContain('LGPD');

    fireEvent.change(screen.getByLabelText('Nome da chave MCP'), { target: { value: 'Nova' } });
    fireEvent.click(screen.getByRole('button', { name: /Criar chave MCP/ }));

    expect(await screen.findByTestId('mcp-created-key')).toHaveTextContent('zv_live_chave_de_teste');
    const post = fetchMock.mock.calls.find(([u, o]) => String(u).endsWith('/api-keys') && o?.method === 'POST');
    const body = JSON.parse(post[1].body);
    expect(body).toEqual({ name: 'Nova', scopes: ['conversas:ler'], expires_in_days: 90 });
    expect(post[1].headers['X-Client-ID']).toBe('3');

    fireEvent.click(screen.getByText('Já copiei, ocultar'));
    expect(screen.queryByTestId('mcp-created-key')).not.toBeInTheDocument();
  });

  it('revoga chave somente após confirmação no popup', async () => {
    const fetchMock = mockFetch();
    globalThis.fetch = fetchMock;
    render(<McpAccessPanel user={{ id: 1, client_id: 3 }} activeClient={{ id: 3 }} />);

    fireEvent.click(await screen.findByLabelText('Revogar chave Agente IA'));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes('/revoke'))).toBe(false);

    fireEvent.click(screen.getByRole('button', { name: 'Revogar' }));
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(([u]) => String(u).includes('/api-keys/7/revoke'));
      expect(call?.[1]?.method).toBe('POST');
    });
  });
});
