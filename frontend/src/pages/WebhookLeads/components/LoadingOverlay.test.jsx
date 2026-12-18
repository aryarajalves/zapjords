import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import LoadingOverlay from './LoadingOverlay';

describe('LoadingOverlay (WebhookLeads)', () => {
  it('não renderiza quando loading é false', () => {
    render(<LoadingOverlay loading={false} />);
    expect(screen.queryByTestId('webhook-leads-loading-overlay')).toBeNull();
  });

  it('renderiza via portal diretamente em document.body cobrindo toda a tela', () => {
    const { container } = render(
      <div className="max-w-7xl animate-in">
        <LoadingOverlay loading={true} />
      </div>
    );

    const overlay = screen.getByTestId('webhook-leads-loading-overlay');
    expect(overlay.parentElement).toBe(document.body);
    expect(container.querySelector('[data-testid="webhook-leads-loading-overlay"]')).toBeNull();
    expect(overlay.className).toContain('fixed');
    expect(overlay.className).toContain('inset-0');
    expect(screen.getByText('Sincronizando Contatos')).toBeInTheDocument();
  });
});
