import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AutoTagRulesModal from './index';

const mockToastSuccess = vi.fn();
const mockToastError = vi.fn();

vi.mock('react-hot-toast', () => ({
  toast: {
    success: (...args) => mockToastSuccess(...args),
    error: (...args) => mockToastError(...args),
  },
}));

describe('AutoTagRulesModal (Regras Automáticas de Etiquetagem)', () => {
  const sampleRules = [
    {
      id: 1,
      name: 'Interesse Bússola',
      keywords: ['Bussola Astrologica'],
      match_type: 'contains',
      trigger_scope: 'any_message',
      conversation_labels: ['lead_bussola'],
      contact_tags: ['interesse_bussola'],
      assign_user_id: 7,
      assign_user_name: 'Carla',
      assign_only_if_unassigned: true,
      is_active: true,
      triggered_count: 4,
    },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ items: sampleRules, total: 1, page: 1, limit: 50, total_pages: 1 }),
    });
  });

  it('lista regras cadastradas e permite criar nova regra com frase gatilho, etiqueta e atendente', async () => {
    render(
      <AutoTagRulesModal
        isOpen={true}
        onClose={vi.fn()}
        activeClient={{ id: 14, name: 'Crassus' }}
        availableAgents={[{ id: 7, full_name: 'Carla', email: 'carla@teste.com' }]}
        availableLabels={['lead_bussola']}
        onApplied={vi.fn()}
      />
    );

    await waitFor(() => expect(screen.getByText('Interesse Bússola')).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /Nova Regra/i }));
    fireEvent.change(screen.getByPlaceholderText('Ex: Interesse Bússola'), {
      target: { value: 'Comprou Curso' },
    });
    fireEvent.change(screen.getByPlaceholderText('Ex: Bussola Astrologica'), {
      target: { value: 'Comprei o curso' },
    });
    fireEvent.change(screen.getByPlaceholderText('Ex: lead_bussola'), {
      target: { value: 'aluno_novo' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Criar Regra/i }));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/chat/auto-tag-rules'),
        expect.objectContaining({ method: 'POST' })
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Regra criada!');
    });
  });

  it('dispara aplicação retroativa ao clicar em Aplicar nas abertas', async () => {
    const onApplied = vi.fn();
    global.fetch = vi.fn((url, opts) => {
      if (String(url).includes('/apply-retroactive') && opts?.method === 'POST') {
        return Promise.resolve({
          ok: true,
          json: async () => ({ scanned_conversations: 10, matched_conversations: 3, updated_conversations: 3 }),
        });
      }
      return Promise.resolve({
        ok: true,
        json: async () => ({ items: sampleRules, total: 1, page: 1, limit: 50, total_pages: 1 }),
      });
    });

    render(
      <AutoTagRulesModal
        isOpen={true}
        onClose={vi.fn()}
        activeClient={{ id: 14, name: 'Crassus' }}
        availableAgents={[]}
        availableLabels={[]}
        onApplied={onApplied}
      />
    );

    await waitFor(() => expect(screen.getByText('Aplicar nas abertas')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /Aplicar nas abertas/i }));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/chat/auto-tag-rules/1/apply-retroactive'),
        expect.objectContaining({ method: 'POST' })
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Aplicado! 3 conversa(s) atualizada(s) de 10 analisadas.');
      expect(onApplied).toHaveBeenCalled();
    });
  });

  it('exibe popup de confirmação centralizado ao excluir regra e executa DELETE ao confirmar', async () => {
    render(
      <AutoTagRulesModal
        isOpen={true}
        onClose={vi.fn()}
        activeClient={{ id: 14, name: 'Crassus' }}
        availableAgents={[]}
        availableLabels={[]}
        onApplied={vi.fn()}
      />
    );

    await waitFor(() => expect(screen.getByLabelText('Excluir regra Interesse Bússola')).toBeInTheDocument());
    fireEvent.click(screen.getByLabelText('Excluir regra Interesse Bússola'));

    expect(screen.getByText('Excluir Regra Automática')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /^Excluir$/i }));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/chat/auto-tag-rules/1'),
        expect.objectContaining({ method: 'DELETE' })
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Regra excluída!');
    });
  });

  it('exibe risco no meio (line-through) e badge Desativada quando a regra está inativa', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        items: [{ ...sampleRules[0], is_active: false }],
        total: 1,
        page: 1,
        limit: 10,
        total_pages: 1,
      }),
    });

    render(
      <AutoTagRulesModal
        isOpen={true}
        onClose={vi.fn()}
        activeClient={{ id: 14, name: 'Crassus' }}
        availableAgents={[]}
        availableLabels={[]}
        onApplied={vi.fn()}
      />
    );

    const ruleName = await screen.findByText('Interesse Bússola');
    expect(ruleName).toHaveClass('line-through');
    expect(screen.getByText('Desativada')).toBeInTheDocument();
  });

  it('permite navegar entre páginas usando os controles de paginação (Próxima / Anterior)', async () => {
    global.fetch = vi.fn((url) => {
      const isPage2 = String(url).includes('page=2');
      return Promise.resolve({
        ok: true,
        json: async () => ({
          items: [
            {
              ...sampleRules[0],
              id: isPage2 ? 2 : 1,
              name: isPage2 ? 'Regra Página 2' : 'Regra Página 1',
            },
          ],
          total: 12,
          page: isPage2 ? 2 : 1,
          limit: 10,
          total_pages: 2,
        }),
      });
    });

    render(
      <AutoTagRulesModal
        isOpen={true}
        onClose={vi.fn()}
        activeClient={{ id: 14, name: 'Crassus' }}
        availableAgents={[]}
        availableLabels={[]}
        onApplied={vi.fn()}
      />
    );

    await waitFor(() => expect(screen.getByText('Regra Página 1')).toBeInTheDocument());
    expect(screen.getByText('Página 1 de 2')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Próxima/i }));

    await waitFor(() => {
      expect(screen.getByText('Regra Página 2')).toBeInTheDocument();
      expect(screen.getByText('Página 2 de 2')).toBeInTheDocument();
    });
  });
});
