import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import HistoryControls from './HistoryControls';

const baseProps = {
  webhookHistoryLength: 5,
  selectedHistoryIdsLength: 0,
  selectedHistoryIds: [],
  handleSelectAll: vi.fn(),
  webhookHistorySearch: '',
  setWebhookHistorySearch: vi.fn(),
  setHistoryCurrentPage: vi.fn(),
  fetchHistory: vi.fn(),
  integrationId: 'integ-123',
  webhookHistoryStatusFilter: '',
  handleSyncAllHistory: vi.fn(),
  isSyncingAll: false,
  handleRetryManychat: vi.fn(),
  isRetryingManychat: false,
  handleSyncLucroAds: vi.fn(),
  isSyncingLucroAds: false,
  setWebhookHistoryStatusFilter: vi.fn(),
  webhookHistoryMappingFilter: '',
  setWebhookHistoryMappingFilter: vi.fn(),
  webhookHistory: [],
  stressTestFilter: false,
  setStressTestFilter: vi.fn(),
  setWebhookHistoryDeliveryFilter: vi.fn(),
  setWebhookHistoryManychatFilter: vi.fn(),
  setWebhookHistoryDateFilter: vi.fn(),
  setWebhookHistoryDateEndFilter: vi.fn(),
};

describe('HistoryControls - Botão Enviar LucroAds', () => {
  it('chama handleSyncLucroAds ao clicar no botão com itens selecionados', () => {
    const handleSyncLucroAds = vi.fn();
    render(
      <HistoryControls
        {...baseProps}
        selectedHistoryIds={[10, 20, 30]}
        selectedHistoryIdsLength={3}
        handleSyncLucroAds={handleSyncLucroAds}
      />
    );

    const btn = screen.getByRole('button', { name: /ENVIAR LUCROADS \(3\)/i });
    fireEvent.click(btn);

    expect(handleSyncLucroAds).toHaveBeenCalledTimes(1);
    expect(handleSyncLucroAds).toHaveBeenCalledWith('integ-123', [10, 20, 30]);
  });

  it('desabilita o botão e exibe loading enquanto está enviando', () => {
    render(<HistoryControls {...baseProps} isSyncingLucroAds={true} />);

    const btn = screen.getByRole('button', { name: /ENVIANDO LUCROADS/i });
    expect(btn).toBeDisabled();
  });

  it('oculta filtros secundários por padrão e exibe ao clicar em Mais Configurações', () => {
    render(<HistoryControls {...baseProps} />);

    expect(screen.queryByText(/Selecionar Todos os Registros/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/TESTE DE ESCALA/i)).not.toBeInTheDocument();

    const moreBtn = screen.getByRole('button', { name: /MAIS CONFIGURAÇÕES/i });
    expect(moreBtn).toHaveAttribute('aria-expanded', 'false');

    fireEvent.click(moreBtn);
    expect(moreBtn).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText(/Selecionar Todos os Registros/i)).toBeInTheDocument();
    expect(screen.getByText(/TESTE DE ESCALA/i)).toBeInTheDocument();

    fireEvent.click(moreBtn);
    expect(screen.queryByText(/Selecionar Todos os Registros/i)).not.toBeInTheDocument();
  });
});
