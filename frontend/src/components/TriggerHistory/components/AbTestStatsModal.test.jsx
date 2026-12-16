import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AbTestStatsModal from './AbTestStatsModal';

vi.mock('../../../contexts/ClientContext', () => ({
    useClient: () => ({ activeClient: { id: 1, name: 'Cliente Teste' } }),
}));

vi.mock('../../../AuthContext', () => ({
    fetchWithAuth: vi.fn(),
}));

import { fetchWithAuth } from '../../../AuthContext';

const MOCK_AB_STATS = {
    enabled: true,
    trigger_id: 42,
    winner_variant: 'B',
    winner_metric: 'interaction_rate',
    total_rescued_contacts: 3,
    failover_events: [
        {
            variant: 'A',
            reason: '(#132015) Template paused',
            timestamp: '2026-12-15T23:45:00-03:00',
            remaining_active: ['B'],
        },
    ],
    variants: [
        {
            key: 'A',
            template_name: 'tpl_alpha',
            weight: 50,
            status: 'blocked',
            blocked_reason: '(#132015) Template paused',
            sent: 10,
            delivered: 10,
            read: 5,
            interactions: 1,
            failed: 0,
            cost_brl: 3.5,
            delivery_rate: 100,
            read_rate: 50,
            interaction_rate: 10,
            rescued_from: 3,
            rescued_to: 0,
        },
        {
            key: 'B',
            template_name: 'tpl_beta',
            weight: 50,
            status: 'active',
            blocked_reason: null,
            sent: 13,
            delivered: 13,
            read: 10,
            interactions: 5,
            failed: 0,
            cost_brl: 4.55,
            delivery_rate: 100,
            read_rate: 76.9,
            interaction_rate: 38.5,
            rescued_from: 0,
            rescued_to: 3,
        },
    ],
};

describe('AbTestStatsModal', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        fetchWithAuth.mockResolvedValue({
            ok: true,
            json: async () => MOCK_AB_STATS,
        });
    });

    it('renders comparison metrics, failover banner and winner badge', async () => {
        render(<AbTestStatsModal isOpen={true} onClose={vi.fn()} triggerId={42} />);

        await waitFor(() => {
            expect(screen.getByText(/tpl_alpha/i)).toBeTruthy();
        });

        expect(screen.getByText(/tpl_beta/i)).toBeTruthy();
        expect(screen.getByText(/Failover Automático Acionado/i)).toBeTruthy();
        expect(screen.getByText(/Melhor Interação/i)).toBeTruthy();
        expect(screen.getByText(/Bloqueado/i)).toBeTruthy();
        expect(screen.getByTestId('ab-live-indicator')).toBeTruthy();
    });

    it('does not close when clicking backdrop, but closes on ESC and Close button', async () => {
        const onClose = vi.fn();
        render(<AbTestStatsModal isOpen={true} onClose={onClose} triggerId={42} />);

        await waitFor(() => {
            expect(screen.getByTestId('ab-test-stats-modal')).toBeTruthy();
        });

        // Clique fora (backdrop) NÃO deve fechar
        fireEvent.click(screen.getByTestId('ab-test-stats-modal'));
        expect(onClose).not.toHaveBeenCalled();

        // Tecla ESC DEVE fechar
        fireEvent.keyDown(window, { key: 'Escape' });
        expect(onClose).toHaveBeenCalledTimes(1);

        // Botão Fechar DEVE fechar
        fireEvent.click(screen.getByText('Fechar'));
        expect(onClose).toHaveBeenCalledTimes(2);
    });
});
