import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import LucroAdsSection from './LucroAdsSection';

describe('LucroAdsSection', () => {
  it('renderiza o card com o toggle desligado por padrão e sem aviso expandido', () => {
    const updateMapping = vi.fn();
    render(
      <LucroAdsSection
        mapping={{ lucroads_active: false }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    expect(screen.getByText(/Encaminhar para LucroAds/i)).toBeInTheDocument();
    const toggle = screen.getByRole('checkbox', { name: /Ativar encaminhamento para LucroAds/i });
    expect(toggle).not.toBeChecked();
    expect(screen.queryByText(/LUCROADS_WEBHOOK_URL/i)).not.toBeInTheDocument();
  });

  it('chama updateMapping ao ativar o toggle do LucroAds', () => {
    const updateMapping = vi.fn();
    render(
      <LucroAdsSection
        mapping={{ lucroads_active: false }}
        mIndex={2}
        updateMapping={updateMapping}
      />
    );

    const toggle = screen.getByRole('checkbox', { name: /Ativar encaminhamento para LucroAds/i });
    fireEvent.click(toggle);

    expect(updateMapping).toHaveBeenCalledTimes(1);
    expect(updateMapping).toHaveBeenCalledWith(2, 'lucroads_active', true);
  });

  it('exibe o bloco informativo quando lucroads_active está ativo', () => {
    const updateMapping = vi.fn();
    render(
      <LucroAdsSection
        mapping={{ lucroads_active: true }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    const toggle = screen.getByRole('checkbox', { name: /Ativar encaminhamento para LucroAds/i });
    expect(toggle).toBeChecked();
    expect(screen.getByText(/Configurações → Avançado → LucroAds/i)).toBeInTheDocument();
  });
});
