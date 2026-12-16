import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';

const fetchWithAuth = vi.fn();
vi.mock('../../../AuthContext', () => ({ fetchWithAuth: (...a) => fetchWithAuth(...a) }));
vi.mock('../../../contexts/ClientContext', () => ({ useClient: () => ({ activeClient: { id: 1 } }) }));
vi.mock('../../../config', () => ({ API_URL: 'http://api' }));
vi.mock('react-hot-toast', () => ({ toast: { error: vi.fn(), success: vi.fn() } }));

import StressAbReportPanel from './StressAbReportPanel';

const REPORT = {
  ab_mappings_count: 1,
  total_stress_triggers: 10,
  without_ab: 0,
  mappings: [{
    mapping_id: 7, event_type: 'lead_registered', product_name: null, total: 10,
    variants: [
      { key: 'A', template_name: 'tpl_a', expected_pct: 50, real_pct: 60, diff_pct: 10, count: 6, completed: 6, pending: 0, failed: 0, cancelled: 0, delivered: 5, read: 4, interactions: 1, variant_status: 'active' },
      { key: 'B', template_name: 'tpl_b', expected_pct: 50, real_pct: 40, diff_pct: -10, count: 4, completed: 4, pending: 0, failed: 0, cancelled: 0, delivered: 4, read: 3, interactions: 0, variant_status: 'active' },
    ],
  }],
};

describe('StressAbReportPanel', () => {
  beforeEach(() => fetchWithAuth.mockReset());

  it('mostra a distribuição real x esperada por variante', async () => {
    fetchWithAuth.mockResolvedValue({ ok: true, json: async () => REPORT });
    render(<StressAbReportPanel integrationId="abc" startedAt="2026-12-16T00:00:00Z" isRunning={false} />);
    await waitFor(() => expect(screen.getByTestId('ab-variant-A')).toBeTruthy());
    expect(screen.getByTestId('ab-variant-A').textContent).toContain('60%');
    expect(screen.getByTestId('ab-variant-B').textContent).toContain('tpl_b');
    expect(fetchWithAuth.mock.calls[0][0]).toContain('/webhook-integrations/abc/stress-ab-report?since=');
  });

  it('avisa quando nenhum gatilho tem A/B ativo', async () => {
    fetchWithAuth.mockResolvedValue({ ok: true, json: async () => ({ ab_mappings_count: 0, mappings: [], total_stress_triggers: 0 }) });
    render(<StressAbReportPanel integrationId="abc" startedAt="2026-12-16T00:00:00Z" isRunning={false} />);
    await waitFor(() => expect(screen.getByText(/Nenhum gatilho desta integração/)).toBeTruthy());
  });

  it('não renderiza sem rodada iniciada', () => {
    const { container } = render(<StressAbReportPanel integrationId={null} startedAt={null} isRunning={false} />);
    expect(container.innerHTML).toBe('');
  });
});
