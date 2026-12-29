import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import LucroAdsSettingsSection from './LucroAdsSettingsSection';

vi.mock('../../../../contexts/ClientContext', () => ({
  useClient: () => ({ activeClient: { id: 1, name: 'Cliente A' } }),
}));

describe('LucroAdsSettingsSection', () => {
  it('renderiza campos de URL Base e Segredo por cliente com preview do endpoint final', () => {
    const handleChange = vi.fn();
    render(
      <LucroAdsSettingsSection
        formData={{
          LUCROADS_WEBHOOK_URL: 'https://lucroads.clientea.com.br',
          LUCROADS_WEBHOOK_SECRET: 'segredo123',
        }}
        handleChange={handleChange}
        visibleFields={{}}
      />
    );

    expect(screen.getByText(/LucroAds \(Encaminhamento de Vendas\)/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Endpoint final: https:\/\/lucroads\.clientea\.com\.br\/api\/webhooks\/zapjords/i)
    ).toBeInTheDocument();
  });

  it('não duplica /api/webhooks/zapjords quando o usuário cola a URL completa', () => {
    render(
      <LucroAdsSettingsSection
        formData={{
          LUCROADS_WEBHOOK_URL: 'https://lucroads.clientea.com.br/api/webhooks/zapjords',
          LUCROADS_WEBHOOK_SECRET: '',
        }}
        handleChange={vi.fn()}
        visibleFields={{}}
      />
    );

    expect(
      screen.getByText(/Endpoint final: https:\/\/lucroads\.clientea\.com\.br\/api\/webhooks\/zapjords/i)
    ).toBeInTheDocument();
  });

  it('dispara handleChange ao digitar a URL Base e alterna visibilidade do segredo', () => {
    const handleChange = vi.fn();
    render(
      <LucroAdsSettingsSection
        formData={{ LUCROADS_WEBHOOK_URL: '', LUCROADS_WEBHOOK_SECRET: 'abc' }}
        handleChange={handleChange}
        visibleFields={{}}
      />
    );

    const urlInput = screen.getByPlaceholderText(/https:\/\/lucroads\.seudominio\.com\.br/i);
    fireEvent.change(urlInput, { target: { name: 'LUCROADS_WEBHOOK_URL', value: 'https://app.teste.com' } });
    expect(handleChange).toHaveBeenCalled();

    const toggleEye = screen.getByRole('button', { name: /Mostrar segredo/i });
    fireEvent.click(toggleEye);
    expect(screen.getByRole('button', { name: /Ocultar segredo/i })).toBeInTheDocument();
  });
});
