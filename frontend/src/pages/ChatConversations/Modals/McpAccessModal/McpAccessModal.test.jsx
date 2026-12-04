import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';

import McpAccessModal from './index';
import { fetchWithAuth, useAuth } from '../../../../AuthContext';

vi.mock('../../../../AuthContext', () => ({
  fetchWithAuth: vi.fn(),
  useAuth: vi.fn(),
}));

vi.mock('react-hot-toast', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

describe('McpAccessModal', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuth.mockReturnValue({ user: { id: 1, role: 'admin' } });
    fetchWithAuth.mockImplementation(async (url, opts) => {
      if (String(url).includes('/mcp-presets/execute-chat/')) {
        const parsed = JSON.parse(opts.body);
        return {
          ok: true,
          json: async () => ({
            success: true,
            created_credentials: {
              email: parsed.contact_email,
              password: 'Senha_Forte123',
            },
            delivery_status:
              parsed.delivery_mode === 'free_message' ? 'message_prepared' : 'template_sent',
            rendered_message:
              parsed.delivery_mode === 'free_message'
                ? `Olá! E-mail: ${parsed.contact_email} | Senha: Senha_Forte123`
                : null,
          }),
        };
      }
      if (String(url).includes('/mcp-presets')) {
        return {
          ok: true,
          json: async () => ({
            items: [
              {
                id: 5,
                name: 'Combo Bússola + Comunidade',
                default_delivery_mode: 'template',
                template_name: 'compra_aprovada_appbussola',
                template_variables: ['E-mail: {{create_student.email}}', 'Senha: {{create_student.password}}'],
                save_private_note: true,
              },
            ],
          }),
        };
      }
      if (String(url).includes('/whatsapp/templates')) {
        return {
          ok: true,
          json: async () => [{ id: 1, name: 'compra_aprovada_appbussola', status: 'APPROVED' }],
        };
      }
      return { ok: true, json: async () => ({ items: [] }) };
    });
  });

  it('oculta botão Gerenciar Presets para vendedor e exibe para admin', async () => {
    useAuth.mockReturnValue({ user: { id: 2, role: 'vendedor' } });
    const { rerender } = render(
      <McpAccessModal
        isOpen={true}
        onClose={vi.fn()}
        selectedConvo={{ id: 1662, contact_name: 'Vanessa', phone: '5521997933910' }}
        activeClient={{ id: 14 }}
        timeLeft24h="Janela Fechada"
      />
    );

    await waitFor(() => expect(screen.getByLabelText('Selecionar Preset MCP')).toBeInTheDocument());
    expect(screen.queryByRole('button', { name: /Gerenciar Presets/i })).not.toBeInTheDocument();

    useAuth.mockReturnValue({ user: { id: 1, role: 'admin' } });
    rerender(
      <McpAccessModal
        isOpen={true}
        onClose={vi.fn()}
        selectedConvo={{ id: 1662, contact_name: 'Vanessa', phone: '5521997933910' }}
        activeClient={{ id: 14 }}
        timeLeft24h="Janela Fechada"
      />
    );
    expect(screen.getByRole('button', { name: /Gerenciar Presets/i })).toBeInTheDocument();
  });

  it('seleciona preset, executa criação MCP com template e exibe credenciais geradas', async () => {
    const onRefreshMessages = vi.fn();
    render(
      <McpAccessModal
        isOpen={true}
        onClose={vi.fn()}
        selectedConvo={{ id: 1662, contact_name: 'Vanessa', phone: '5521997933910' }}
        activeClient={{ id: 14 }}
        timeLeft24h="Janela Fechada"
        onRefreshMessages={onRefreshMessages}
      />
    );

    const presetSelect = await screen.findByLabelText('Selecionar Preset MCP');
    await waitFor(() => expect(screen.getAllByText('Combo Bússola + Comunidade').length).toBeGreaterThan(0));
    fireEvent.change(presetSelect, { target: { value: '5' } });

    const emailInput = screen.getByPlaceholderText('aluno@email.com');
    fireEvent.change(emailInput, { target: { value: 'vanessa@teste.com' } });

    fireEvent.click(screen.getByRole('button', { name: /Criar Acessos e Executar/i }));

    expect(await screen.findByText('Senha_Forte123')).toBeInTheDocument();
    expect(screen.getByText('vanessa@teste.com')).toBeInTheDocument();
    expect(onRefreshMessages).toHaveBeenCalled();
  });

  it('preenche campo de mensagem do chat quando janela 24h está aberta e modo é Preencher no Chat', async () => {
    const onFillChatInput = vi.fn();
    render(
      <McpAccessModal
        isOpen={true}
        onClose={vi.fn()}
        selectedConvo={{ id: 1662, contact_name: 'Vanessa', phone: '5521997933910' }}
        activeClient={{ id: 14 }}
        timeLeft24h="22h 10m"
        onFillChatInput={onFillChatInput}
      />
    );

    const presetSelect = await screen.findByLabelText('Selecionar Preset MCP');
    await waitFor(() => expect(screen.getAllByText('Combo Bússola + Comunidade').length).toBeGreaterThan(0));
    fireEvent.change(presetSelect, { target: { value: '5' } });

    fireEvent.change(screen.getByPlaceholderText('aluno@email.com'), {
      target: { value: 'vanessa@teste.com' },
    });

    const freeBtn = screen.getByRole('button', { name: /Preencher no Chat/i });
    expect(freeBtn).not.toBeDisabled();
    fireEvent.click(freeBtn);

    fireEvent.click(screen.getByRole('button', { name: /Criar Acessos e Executar/i }));

    await waitFor(() =>
      expect(onFillChatInput).toHaveBeenCalledWith(
        'Olá! E-mail: vanessa@teste.com | Senha: Senha_Forte123'
      )
    );
  });
});
