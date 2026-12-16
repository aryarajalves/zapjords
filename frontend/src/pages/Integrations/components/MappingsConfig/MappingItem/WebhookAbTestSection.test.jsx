import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import WebhookAbTestSection from './WebhookAbTestSection';

const mockFetchWithAuth = vi.fn();

vi.mock('../../../../../AuthContext', () => ({
  fetchWithAuth: (...args) => mockFetchWithAuth(...args),
}));

vi.mock('../../../../../config', () => ({
  API_URL: 'http://localhost:8000',
}));

vi.mock('../../../../../contexts/ClientContext', () => ({
  useClient: () => ({ activeClient: { id: 1, name: 'Cliente Teste' } }),
}));

vi.mock('react-hot-toast', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

const MOCK_TEMPLATES = [
  { id: 1, name: 'tpl_a', language: 'pt_BR', category: 'UTILITY', components: [{ type: 'BODY', text: 'Oi {{1}}' }] },
  { id: 2, name: 'tpl_b', language: 'pt_BR', category: 'UTILITY', components: [{ type: 'BODY', text: 'Olá {{1}}' }] },
];

describe('WebhookAbTestSection & WebhookAbStatsModal', () => {
  beforeEach(() => {
    mockFetchWithAuth.mockReset();
    mockFetchWithAuth.mockResolvedValue({
      ok: true,
      json: async () => ({
        enabled: true,
        mapping_id: 42,
        days: 30,
        winner_variant: 'B',
        total_rescued_contacts: 2,
        failover_events: [{ variant_key: 'A', reason: '(#132015) Pausado', remaining_active: ['B'] }],
        variants: [
          {
            key: 'A',
            template_name: 'tpl_a',
            weight: 50,
            status: 'blocked',
            blocked_reason: '(#132015) Pausado',
            sent: 10,
            delivered: 10,
            read: 7,
            interactions: 4,
            failed: 1,
            cost_brl: 3.5,
            delivery_rate: 100,
            read_rate: 70,
            interaction_rate: 40,
            rescued_from: 2,
            rescued_to: 0,
          },
          {
            key: 'B',
            template_name: 'tpl_b',
            weight: 50,
            status: 'active',
            sent: 12,
            delivered: 12,
            read: 9,
            interactions: 5,
            failed: 0,
            cost_brl: 4.2,
            delivery_rate: 100,
            read_rate: 75,
            interaction_rate: 41.7,
            rescued_from: 0,
            rescued_to: 2,
          },
        ],
      }),
    });
  });

  it('ativa o Teste A/B e alterna a Proteção Utilidade -> Marketing', () => {
    const updateMapping = vi.fn();
    const { rerender } = render(
      <WebhookAbTestSection
        mapping={{ id: 42, template_name: 'tpl_a', ab_test_config: null, abort_on_utility_to_marketing: true }}
        mIndex={0}
        updateMapping={updateMapping}
        templates={MOCK_TEMPLATES}
      />
    );

    fireEvent.click(screen.getByTestId('webhook-ab-toggle-btn'));
    expect(updateMapping).toHaveBeenCalledWith(
      0,
      'ab_test_config',
      expect.objectContaining({ enabled: true, variants: expect.any(Array) })
    );

    rerender(
      <WebhookAbTestSection
        mapping={{
          id: 42,
          template_name: 'tpl_a',
          abort_on_utility_to_marketing: true,
          ab_test_config: {
            enabled: true,
            variants: [
              { key: 'A', template_name: 'tpl_a', language: 'pt_BR', weight: 50 },
              { key: 'B', template_name: 'tpl_b', language: 'pt_BR', weight: 50 },
            ],
          },
        }}
        mIndex={0}
        updateMapping={updateMapping}
        templates={MOCK_TEMPLATES}
      />
    );

    fireEvent.click(screen.getByTestId('webhook-utility-guard-toggle-btn'));
    expect(updateMapping).toHaveBeenCalledWith(0, 'abort_on_utility_to_marketing', false);
  });

  it('abre o modal de Placar A/B, não fecha ao clicar fora e fecha com ESC', async () => {
    const updateMapping = vi.fn();
    render(
      <WebhookAbTestSection
        mapping={{
          id: 42,
          template_name: 'tpl_a',
          abort_on_utility_to_marketing: true,
          ab_test_config: {
            enabled: true,
            variants: [
              { key: 'A', template_name: 'tpl_a', language: 'pt_BR', weight: 50 },
              { key: 'B', template_name: 'tpl_b', language: 'pt_BR', weight: 50 },
            ],
          },
        }}
        mIndex={0}
        updateMapping={updateMapping}
        templates={MOCK_TEMPLATES}
      />
    );

    fireEvent.click(screen.getByTestId('webhook-ab-open-stats-btn'));

    await waitFor(() => {
      expect(screen.getByTestId('webhook-ab-stats-modal')).toBeInTheDocument();
      expect(screen.getByText(/Placar A\/B do Gatilho #42/i)).toBeInTheDocument();
      expect(screen.getByText(/Melhor Interação/i)).toBeInTheDocument();
    });

    // Clicar no backdrop escuro NÃO fecha o modal
    fireEvent.click(screen.getByTestId('webhook-ab-stats-modal'));
    expect(screen.getByTestId('webhook-ab-stats-modal')).toBeInTheDocument();

    // Pressionar ESC fecha o modal
    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => {
      expect(screen.queryByTestId('webhook-ab-stats-modal')).not.toBeInTheDocument();
    });
  });
});
