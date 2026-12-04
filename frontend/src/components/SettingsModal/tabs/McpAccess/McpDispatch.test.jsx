import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import McpAccessPanel from './index';
import McpScopeSelector from './McpScopeSelector';

vi.mock('react-hot-toast', () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

const CATALOG = [
  { escopo: 'disparos:criar', grupo: 'Disparos', descricao: 'Preparar disparos', sensivel: false, escrita: true, custo: true },
  { escopo: 'contatos:ler', grupo: 'Contatos', descricao: 'Ler contatos', sensivel: false, escrita: false },
];

const KEY = {
  id: 7, name: 'Agente IA', token_prefix: 'zv_live_ab12', is_active: true, is_expired: false,
  created_at: '2026-12-01T10:00:00Z', scopes: ['disparos:criar'], expires_at: null, last_used_at: null,
  dispatch_auto_confirm: false, dispatch_max_contacts: null, dispatch_daily_max_contacts: null,
};

const DRAFT = {
  rascunho_id: 41, status: 'pending_approval', template: 'promo_natal', categoria: 'MARKETING',
  total_contatos: 120, excluidos: { invalido: 2, bloqueado: 1 }, custo_estimado_brl: 42,
  amostras: [{ nome: 'Maria Silva', telefone: '5511999990001', mensagem: 'Oi Maria, promoção!' }],
  agendar_para: null, expira_em: '2026-12-05T10:00:00Z', criado_em: '2026-12-04T10:00:00Z',
  chave: { id: 7, nome: 'Agente IA' }, publico: { tipo: 'etiquetas', etiquetas: ['vip'], modo: 'OR', excluir_etiquetas: [] },
};

const setup = () => {
  const calls = [];
  globalThis.fetch = vi.fn(async (url, opts = {}) => {
    const u = String(url);
    calls.push({ url: u, method: opts.method || 'GET', body: opts.body ? JSON.parse(opts.body) : null });
    if (u.includes('/api-keys/mcp/scopes')) return { ok: true, json: async () => CATALOG };
    if (u.includes('/mcp/dispatches/pending-count')) return { ok: true, json: async () => ({ pending: 1 }) };
    if (u.includes('/mcp/dispatches/41/approve')) return { ok: true, json: async () => ({ ...DRAFT, status: 'approved', disparo_id: 900 }) };
    if (u.includes('/mcp/dispatches/41/reject')) return { ok: true, json: async () => ({ ...DRAFT, status: 'rejected' }) };
    if (u.includes('/mcp/dispatches')) return { ok: true, json: async () => [DRAFT] };
    if (u.endsWith('/api-keys/7') && opts.method === 'PATCH') {
      const d = JSON.parse(opts.body).dispatch;
      return { ok: true, json: async () => ({ ...KEY, dispatch_auto_confirm: d.auto_confirm, dispatch_max_contacts: d.max_contacts, dispatch_daily_max_contacts: d.daily_max_contacts }) };
    }
    if (u.includes('/api-keys?kind=mcp')) return { ok: true, json: async () => [KEY] };
    return { ok: true, json: async () => [] };
  });
  render(<McpAccessPanel user={{ id: 1, client_id: 3 }} activeClient={{ id: 3 }} />);
  return calls;
};

describe('Disparos via MCP', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.setItem('token', 'fake-jwt');
  });

  it('mostra aviso de custo ao marcar disparos:criar', () => {
    const { rerender } = render(<McpScopeSelector catalog={CATALOG} selected={[]} onToggle={() => {}} />);
    expect(screen.queryByTestId('mcp-cost-warning')).toBeNull();
    rerender(<McpScopeSelector catalog={CATALOG} selected={['disparos:criar']} onToggle={() => {}} />);
    expect(screen.getByTestId('mcp-cost-warning')).toBeInTheDocument();
  });

  it('toggle da confirmação automática (no editor da chave) exige teto e salva via PATCH', async () => {
    const calls = setup();
    fireEvent.click(screen.getByRole('tab', { name: /Chaves/ }));
    expect(await screen.findByTestId('dispatch-summary-7')).toHaveTextContent('aguardam aprovação');
    fireEvent.click(screen.getByRole('button', { name: 'Editar chave Agente IA' }));

    const toggle = screen.getByRole('switch', { name: /Confirmação automática de disparos da chave Agente IA/ });
    expect(toggle).toHaveAttribute('aria-checked', 'false');

    fireEvent.click(toggle);
    expect(screen.getByTestId('dispatch-settings-problem')).toHaveTextContent('Informe o teto');
    expect(screen.getByRole('button', { name: 'Salvar alterações' })).toBeDisabled();

    fireEvent.change(screen.getByLabelText('Teto de contatos por disparo'), { target: { value: '200' } });
    fireEvent.change(screen.getByLabelText('Teto de contatos em 24 horas'), { target: { value: '100' } });
    expect(screen.getByTestId('dispatch-settings-problem')).toHaveTextContent('24h');

    fireEvent.change(screen.getByLabelText('Teto de contatos em 24 horas'), { target: { value: '1000' } });
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }));

    await waitFor(() => {
      const patch = calls.find((c) => c.url.endsWith('/api-keys/7') && c.method === 'PATCH');
      expect(patch?.body).toEqual({ dispatch: { auto_confirm: true, max_contacts: 200, daily_max_contacts: 1000 } });
    });
    expect(await screen.findByTestId('dispatch-summary-7')).toHaveTextContent('até 200 contatos por disparo, 1000 em 24h');
  });

  it('aba Aprovações mostra o pendente e aprova após confirmação', async () => {
    const calls = setup();
    const tab = await screen.findByRole('tab', { name: /Aprovações/ });
    await waitFor(() => expect(tab).toHaveTextContent('1'));
    fireEvent.click(tab);

    const card = await screen.findByTestId('mcp-draft-41');
    expect(card).toHaveTextContent('promo_natal');
    expect(card).toHaveTextContent('120 contatos');
    expect(card).toHaveTextContent('2 inválidos, 1 bloqueados');
    expect(card).toHaveTextContent('Oi Maria, promoção!');

    fireEvent.click(screen.getByRole('button', { name: /Aprovar/ }));
    expect(calls.some((c) => c.url.includes('/approve'))).toBe(false);
    expect(screen.getByRole('alert')).toHaveTextContent('120 contatos');

    fireEvent.click(screen.getByRole('button', { name: 'Confirmar envio' }));
    await waitFor(() => expect(calls.some((c) => c.url.includes('/mcp/dispatches/41/approve') && c.method === 'POST')).toBe(true));
    await waitFor(() => expect(screen.queryByTestId('mcp-draft-41')).toBeNull());
  });

  it('rejeita com motivo opcional', async () => {
    const calls = setup();
    fireEvent.click(await screen.findByRole('tab', { name: /Aprovações/ }));
    await screen.findByTestId('mcp-draft-41');

    fireEvent.click(screen.getByRole('button', { name: /Rejeitar/ }));
    fireEvent.change(screen.getByLabelText('Motivo da rejeição'), { target: { value: 'Público errado' } });
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar rejeição' }));

    await waitFor(() => {
      const reject = calls.find((c) => c.url.includes('/mcp/dispatches/41/reject'));
      expect(reject?.body).toEqual({ reason: 'Público errado' });
    });
    expect(calls.some((c) => c.url.includes('/approve'))).toBe(false);
  });
});
