import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import McpAccessPanel from './index';

vi.mock('react-hot-toast', () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

const CATALOG = [
  {
    escopo: 'conversas:ler', grupo: 'Conversas', nome: 'Ler conversas', descricao: 'Ler conversas', sensivel: true, escrita: false,
    detalhe: 'Deixa a IA ler as conversas do Chat.', ferramentas: ['listar_conversas', 'ver_conversa'], avisos: ['Dados pessoais (LGPD).'],
  },
  {
    escopo: 'templates:ler', grupo: 'Templates', nome: 'Ler templates', descricao: 'Listar templates', sensivel: false, escrita: false,
    detalhe: 'Deixa a IA ver os templates do WhatsApp.', ferramentas: ['listar_templates'], avisos: [],
  },
  {
    escopo: 'disparos:criar', grupo: 'Disparos', nome: 'Criar disparos em massa', descricao: 'Preparar disparos', sensivel: false, escrita: true, custo: true,
    detalhe: 'Deixa a IA preparar disparos.', ferramentas: ['preparar_disparo'], avisos: ['Envio real para contatos e custo na Meta depois de aprovado.'],
  },
];

const KEY = {
  id: 9, name: 'Chave Teste', token_prefix: 'zv_live_cd34', is_active: true, is_expired: false,
  created_at: '2026-12-01T10:00:00Z', scopes: ['templates:ler', 'disparos:criar'], expires_at: '2027-03-01T10:00:00Z', last_used_at: null,
  dispatch_auto_confirm: true, dispatch_max_contacts: 50, dispatch_daily_max_contacts: null,
};

const setup = () => {
  const calls = [];
  globalThis.fetch = vi.fn(async (url, opts = {}) => {
    const u = String(url);
    calls.push({ url: u, method: opts.method || 'GET', body: opts.body ? JSON.parse(opts.body) : null });
    if (u.includes('/api-keys/mcp/scopes')) return { ok: true, json: async () => CATALOG };
    if (u.includes('/mcp/dispatches/pending-count')) return { ok: true, json: async () => ({ pending: 0 }) };
    if (u.endsWith('/api-keys/9') && opts.method === 'PATCH') {
      const body = JSON.parse(opts.body);
      return {
        ok: true,
        json: async () => ({
          ...KEY, name: body.name || KEY.name, scopes: body.scopes || KEY.scopes, expires_at: body.remove_expiration ? null : KEY.expires_at,
          dispatch_auto_confirm: false, dispatch_max_contacts: null,
        }),
      };
    }
    if (u.includes('/api-keys?kind=mcp')) return { ok: true, json: async () => [KEY] };
    return { ok: true, json: async () => [] };
  });
  render(<McpAccessPanel user={{ id: 1, client_id: 3 }} activeClient={{ id: 3 }} />);
  fireEvent.click(screen.getByRole('tab', { name: /Chaves/ }));
  return calls;
};

describe('Editar chave MCP e tooltip dos escopos', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.setItem('token', 'fake-jwt');
  });

  it('abre o editor, troca nome/escopos/validade e salva via PATCH', async () => {
    const calls = setup();
    fireEvent.click(await screen.findByRole('button', { name: 'Editar chave Chave Teste' }));
    const editor = screen.getByRole('group', { name: 'Editar chave Chave Teste' });

    // Sem mudanças, não salva
    expect(within(editor).getByRole('button', { name: 'Salvar alterações' })).toBeDisabled();

    fireEvent.change(within(editor).getByLabelText('Novo nome da chave MCP'), { target: { value: 'Agente comercial' } });
    fireEvent.click(within(editor).getByLabelText('conversas:ler'));
    fireEvent.click(within(editor).getByLabelText('disparos:criar'));
    expect(within(editor).getByText(/confirmação automática de disparos será desligada/)).toBeInTheDocument();
    expect(within(editor).queryByRole('switch')).toBeNull();

    fireEvent.click(within(editor).getByRole('button', { name: 'Nova validade da chave' }));
    fireEvent.click(screen.getByRole('option', { name: 'Sem expiração' }));

    fireEvent.click(within(editor).getByRole('button', { name: 'Salvar alterações' }));
    await waitFor(() => {
      const patch = calls.find((c) => c.url.endsWith('/api-keys/9') && c.method === 'PATCH');
      expect(patch?.body).toEqual({
        name: 'Agente comercial', scopes: ['templates:ler', 'conversas:ler'], remove_expiration: true,
      });
    });
    await waitFor(() => expect(screen.queryByRole('group', { name: /Editar chave/ })).toBeNull());
    expect(screen.getByText('Agente comercial')).toBeInTheDocument();
  });

  it('não deixa salvar sem nenhum escopo', async () => {
    setup();
    fireEvent.click(await screen.findByRole('button', { name: 'Editar chave Chave Teste' }));
    const editor = screen.getByRole('group', { name: 'Editar chave Chave Teste' });
    fireEvent.click(within(editor).getByLabelText('templates:ler'));
    fireEvent.click(within(editor).getByLabelText('disparos:criar'));
    expect(within(editor).getByTestId('mcp-edit-missing')).toHaveTextContent('ao menos um escopo');
    expect(within(editor).getByRole('button', { name: 'Salvar alterações' })).toBeDisabled();
  });

  it('mostra o tooltip detalhado da etiqueta com hover e com foco de teclado', async () => {
    setup();
    const chip = await screen.findByTestId('scope-chip-9-disparos:criar');

    fireEvent.mouseEnter(chip.parentElement);
    const tip = await screen.findByRole('tooltip');
    expect(tip).toHaveTextContent('Criar disparos em massa');
    expect(tip).toHaveTextContent('preparar_disparo');
    expect(tip).toHaveTextContent('escrita');
    expect(tip).toHaveTextContent('custo na Meta');
    expect(tip.parentElement).toBe(document.body); // portal: não é cortado pelo modal
    fireEvent.mouseLeave(chip.parentElement);
    expect(screen.queryByRole('tooltip')).toBeNull();

    fireEvent.focus(screen.getByTestId('scope-chip-9-templates:ler'));
    expect(await screen.findByRole('tooltip')).toHaveTextContent('Deixa a IA ver os templates do WhatsApp.');
    fireEvent.blur(screen.getByTestId('scope-chip-9-templates:ler'));
    expect(screen.queryByRole('tooltip')).toBeNull();
  });

  it('mostra o tooltip também na grade de escopos ao focar o checkbox', async () => {
    setup();
    await screen.findByText('Chave Teste');
    const createForm = screen.getByRole('group', { name: 'Criar chave MCP' });
    fireEvent.focus(within(createForm).getByLabelText('conversas:ler'));
    const tip = await screen.findByRole('tooltip');
    expect(tip).toHaveTextContent('LGPD');
    expect(tip).toHaveTextContent('listar_conversas');
  });
});
