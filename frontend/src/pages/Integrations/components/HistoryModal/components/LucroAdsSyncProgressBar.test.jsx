import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import LucroAdsSyncProgressBar from './LucroAdsSyncProgressBar';

describe('LucroAdsSyncProgressBar', () => {
  it('exibe progresso em tempo real enquanto a fila está rodando', () => {
    render(
      <LucroAdsSyncProgressBar
        integrationId="integ-1"
        progress={{
          integration_id: 'integ-1',
          status: 'running',
          total: 100,
          scanned: 40,
          sent: 35,
          skipped: 5,
          failed: 0,
        }}
      />
    );

    expect(screen.getByText(/Enviando fila para LucroAds: 40 \/ 100 · Faltam 60/i)).toBeInTheDocument();
    expect(screen.getByText(/35 ✓/i)).toBeInTheDocument();
    expect(screen.getByText(/5 ignorados/i)).toBeInTheDocument();
    expect(screen.getByText('40%')).toBeInTheDocument();
  });

  it('exibe estado concluído e permite fechar a barra', () => {
    const onDismiss = vi.fn();
    render(
      <LucroAdsSyncProgressBar
        integrationId="integ-1"
        onDismiss={onDismiss}
        progress={{
          integration_id: 'integ-1',
          status: 'completed',
          total: 100,
          scanned: 100,
          sent: 90,
          skipped: 10,
          failed: 0,
        }}
      />
    );

    expect(screen.getByText(/Sincronização LucroAds concluída: 100 \/ 100/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Fechar barra de progresso LucroAds/i }));
    expect(onDismiss).toHaveBeenCalledTimes(1);
  });
});
