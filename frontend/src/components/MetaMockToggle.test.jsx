import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import MetaMockToggle from './MetaMockToggle';

vi.mock('../AuthContext', () => ({
  fetchWithAuth: vi.fn(),
}));

vi.mock('react-hot-toast', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

import { fetchWithAuth } from '../AuthContext';

describe('MetaMockToggle', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('não renderiza quando available for false (produção)', async () => {
    fetchWithAuth.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ available: false, enabled: false }),
    });

    const { container } = render(<MetaMockToggle />);
    await waitFor(() => {
      expect(fetchWithAuth).toHaveBeenCalledTimes(1);
    });
    expect(container.firstChild).toBeNull();
  });

  it('renderiza e alterna entre OFF e ON quando available for true', async () => {
    fetchWithAuth
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ available: true, enabled: false }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ available: true, enabled: true }),
      });

    render(<MetaMockToggle />);

    const btn = await screen.findByTestId('meta-mock-toggle-btn');
    expect(btn).toHaveTextContent('Mock Meta: OFF');

    fireEvent.click(btn);

    await waitFor(() => {
      expect(btn).toHaveTextContent('Mock Meta: ON');
    });

    expect(fetchWithAuth).toHaveBeenLastCalledWith(
      expect.stringContaining('/whatsapp/mock-mode'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ enabled: true }),
      })
    );
  });
});
