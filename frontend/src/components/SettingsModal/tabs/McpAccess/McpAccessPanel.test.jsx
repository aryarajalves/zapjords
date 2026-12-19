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
  if (u.includes('/settings')) return { ok: true, json: async () => ({ WEBHOOK_BASE_URL: 'https://api.aryaraj.shop' }) };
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

  it('organiza em sub-abas: conexão, chaves e registro de uso', async () => {
    globalThis.fetch = mockFetch();
    render(<McpAccessPanel user={{ id: 1, client_id: 3 }} activeClient={{ id: 3 }} />);

    // Aba inicial: Conexão (URL pública via WEBHOOK_BASE_URL + exemplo de configuração)
    expect(screen.getByRole('tab', { name: /Conexão/ })).toHaveAttribute('aria-selected', 'true');
    await waitFor(() => {
      expect(screen.getByTestId('mcp-url').textContent).toBe('https://api.aryaraj.shop/mcp');
    });
    expect(screen.getByTestId('mcp-config-example').textContent).toContain('https://api.aryaraj.shop/mcp');
    expect(screen.getByTestId('mcp-config-example').textContent).toContain('zv_live_SUA_CHAVE_AQUI');
    expect(screen.queryByLabelText('Nome da chave MCP')).not.toBeInTheDocument();

    // Aba Registro de uso
    fireEvent.click(screen.getByRole('tab', { name: /Registro de uso/ }));
    expect(await screen.findByText('listar_contatos')).toBeInTheDocument();
    expect(screen.queryByTestId('mcp-url')).not.toBeInTheDocument();

    // Aba Chaves
    fireEvent.click(screen.getByRole('tab', { name: /Chaves/ }));
    expect(screen.getByText('Agente IA', { selector: 'span' })).toBeInTheDocument();
    expect(screen.getByLabelText('Nome da chave MCP')).toBeInTheDocument();
  });

  it('dropdown de validade customizado abre, navega por teclado e fecha com Esc e clique fora', async () => {
    const fetchMock = mockFetch();
    globalThis.fetch = fetchMock;
    render(<McpAccessPanel user={{ id: 1, client_id: 3 }} activeClient={{ id: 3 }} />);
    fireEvent.click(screen.getByRole('tab', { name: /Chaves/ }));

    const trigger = screen.getByRole('button', { name: 'Validade da chave' });
    expect(trigger).toHaveTextContent('90 dias');
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument();

    // Abre pelo teclado e escolhe a próxima opção (180 dias)
    fireEvent.keyDown(trigger, { key: 'ArrowDown' });
    expect(screen.getByRole('listbox')).toBeInTheDocument();
    expect(screen.getByRole('option', { name: /90 dias/ })).toHaveAttribute('aria-selected', 'true');
    fireEvent.keyDown(trigger, { key: 'ArrowDown' });
    fireEvent.keyDown(trigger, { key: 'Enter' });
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument();
    expect(trigger).toHaveTextContent('180 dias');

    // Esc fecha sem alterar
    fireEvent.click(trigger);
    fireEvent.keyDown(trigger, { key: 'Escape' });
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument();

    // Clique fora fecha
    fireEvent.click(trigger);
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument();

    // Clique numa opção
    fireEvent.click(trigger);
    fireEvent.click(screen.getByRole('option', { name: /Sem expiração/ }));
    expect(trigger).toHaveTextContent('Sem expiração');

    // A validade escolhida vai no payload (sem expiração = sem expires_in_days)
    fireEvent.click(await screen.findByLabelText('contatos:ler'));
    fireEvent.change(screen.getByLabelText('Nome da chave MCP'), { target: { value: 'Nova' } });
    fireEvent.click(screen.getByRole('button', { name: /Criar chave MCP/ }));
    await screen.findByTestId('mcp-created-key');
    const post = fetchMock.mock.calls.find(([u, o]) => String(u).endsWith('/api-keys') && o?.method === 'POST');
    expect(JSON.parse(post[1].body)).toEqual({ name: 'Nova', scopes: ['contatos:ler'] });
  });

  it('cria chave com aviso de escopo sensível e mostra a chave uma única vez', async () => {
    const fetchMock = mockFetch();
    globalThis.fetch = fetchMock;
    render(<McpAccessPanel user={{ id: 1, client_id: 3 }} activeClient={{ id: 3 }} />);
    fireEvent.click(screen.getByRole('tab', { name: /Chaves/ }));

    expect(await screen.findByText('Agente IA', { selector: 'span' })).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    fireEvent.click(screen.getByLabelText('conversas:ler'));
    expect(screen.getByRole('alert').textContent).toContain('LGPD');

    fireEvent.change(screen.getByLabelText('Nome da chave MCP'), { target: { value: 'Nova' } });
    fireEvent.click(screen.getByRole('button', { name: /Criar chave MCP/ }));

    expect(await screen.findByTestId('mcp-created-key')).toHaveTextContent('zv_live_chave_de_teste');
    const post = fetchMock.mock.calls.find(([u, o]) => String(u).endsWith('/api-keys') && o?.method === 'POST');
    expect(JSON.parse(post[1].body)).toEqual({ name: 'Nova', scopes: ['conversas:ler'], expires_in_days: 90 });
    expect(post[1].headers['X-Client-ID']).toBe('3');

    fireEvent.click(screen.getByText('Já copiei, ocultar'));
    expect(screen.queryByTestId('mcp-created-key')).not.toBeInTheDocument();
  });

  it('revoga chave somente após confirmação no popup', async () => {
    const fetchMock = mockFetch();
    globalThis.fetch = fetchMock;
    render(<McpAccessPanel user={{ id: 1, client_id: 3 }} activeClient={{ id: 3 }} />);
    fireEvent.click(screen.getByRole('tab', { name: /Chaves/ }));

    fireEvent.click(await screen.findByLabelText('Revogar chave Agente IA'));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes('/revoke'))).toBe(false);

    fireEvent.click(screen.getByRole('button', { name: 'Revogar' }));
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(([u]) => String(u).includes('/api-keys/7/revoke'));
      expect(call?.[1]?.method).toBe('POST');
    });
  });

  it('dentro do <form> das Configurações, criar chave chama a API e não submete o formulário externo', async () => {
    const fetchMock = mockFetch();
    globalThis.fetch = fetchMock;
    const outerSubmit = vi.fn((e) => e.preventDefault());
    render(
      <form onSubmit={outerSubmit}>
        <McpAccessPanel user={{ id: 1, client_id: 3 }} activeClient={{ id: 3 }} />
      </form>,
    );
    fireEvent.click(screen.getByRole('tab', { name: /Chaves/ }));

    // Botão desabilitado explica o que falta
    expect(screen.getByTestId('mcp-missing-hint')).toHaveTextContent('o nome da chave e ao menos um escopo');
    fireEvent.click(await screen.findByLabelText('contatos:ler'));
    expect(screen.getByTestId('mcp-missing-hint')).toHaveTextContent('o nome da chave');
    expect(screen.getByText('Nome da chave *')).toBeInTheDocument();

    const input = screen.getByLabelText('Nome da chave MCP');
    fireEvent.change(input, { target: { value: 'Pelo botão' } });
    expect(screen.queryByTestId('mcp-missing-hint')).not.toBeInTheDocument();

    const createButton = screen.getByRole('button', { name: /Criar chave MCP/ });
    expect(createButton).toHaveAttribute('type', 'button');
    // Nenhum <form> aninhado dentro da seção
    expect(input.closest('form').parentElement.closest('form')).toBeNull();
    fireEvent.click(createButton);

    await screen.findByTestId('mcp-created-key');
    const posts = fetchMock.mock.calls.filter(([u, o]) => String(u).endsWith('/api-keys') && o?.method === 'POST');
    expect(posts).toHaveLength(1);
    expect(outerSubmit).not.toHaveBeenCalled();

    // Enter no campo de nome também cria, sem submeter o formulário externo
    fireEvent.click(screen.getByLabelText('contatos:ler'));
    fireEvent.change(screen.getByLabelText('Nome da chave MCP'), { target: { value: 'Pelo Enter' } });
    fireEvent.keyDown(screen.getByLabelText('Nome da chave MCP'), { key: 'Enter' });
    await waitFor(() => {
      expect(fetchMock.mock.calls.filter(([u, o]) => String(u).endsWith('/api-keys') && o?.method === 'POST')).toHaveLength(2);
    });
    expect(outerSubmit).not.toHaveBeenCalled();
  });
});
