import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import HistoryControls from './HistoryControls';

describe('HistoryControls Component', () => {
  const defaultProps = {
    webhookHistoryLength: 5,
    selectedHistoryIdsLength: 0,
    handleSelectAll: vi.fn(),
    webhookHistorySearch: '',
    setWebhookHistorySearch: vi.fn(),
    setHistoryCurrentPage: vi.fn(),
    fetchHistory: vi.fn(),
    integrationId: 'test-integration-123',
    webhookHistoryStatusFilter: '',
    handleSyncAllHistory: vi.fn(),
    isSyncingAll: false,
    setWebhookHistoryStatusFilter: vi.fn(),
    webhookHistoryMappingFilter: '',
    setWebhookHistoryMappingFilter: vi.fn(),
    webhookHistory: [
      { id: 1, event_type: 'purchase_approved' },
      { id: 2, event_type: 'cart_abandoned' },
    ],
    stressTestFilter: false,
    setStressTestFilter: vi.fn(),
    webhookHistoryManychatFilter: '',
    setWebhookHistoryManychatFilter: vi.fn(),
    handleRetryManychat: vi.fn(),
    isRetryingManychat: false,
    selectedHistoryIds: [],
  };

  it('renderiza os controles e a barra de pesquisa mesmo se webhookHistoryLength for 0', () => {
    render(<HistoryControls {...defaultProps} webhookHistoryLength={0} webhookHistorySearch="5511987654322" />);
    const searchInput = screen.getByPlaceholderText('Buscar por nome, telefone ou payload...');
    expect(searchInput).toBeInTheDocument();
    expect(searchInput).toHaveValue('5511987654322');
  });

  it('renderiza a barra de pesquisa ampla com placeholder correto', () => {
    render(<HistoryControls {...defaultProps} />);
    const searchInput = screen.getByPlaceholderText('Buscar por nome, telefone ou payload...');
    expect(searchInput).toBeInTheDocument();
    expect(searchInput).toHaveValue('');
  });

  it('atualiza o input de busca ao digitar e dispara fetchHistory', () => {
    render(<HistoryControls {...defaultProps} />);
    const searchInput = screen.getByPlaceholderText('Buscar por nome, telefone ou payload...');
    
    fireEvent.change(searchInput, { target: { value: 'João' } });
    
    expect(defaultProps.setWebhookHistorySearch).toHaveBeenCalledWith('João');
    expect(defaultProps.setHistoryCurrentPage).toHaveBeenCalledWith(1);
    expect(defaultProps.fetchHistory).toHaveBeenCalledWith('test-integration-123', '', 'João');
  });

  it('exibe o botão de limpar busca quando há texto e limpa ao clicar', () => {
    render(<HistoryControls {...defaultProps} webhookHistorySearch="teste123" />);
    
    const clearBtn = screen.getByTitle('Limpar busca');
    expect(clearBtn).toBeInTheDocument();
    
    fireEvent.click(clearBtn);
    expect(defaultProps.setWebhookHistorySearch).toHaveBeenCalledWith('');
    expect(defaultProps.setHistoryCurrentPage).toHaveBeenCalledWith(1);
    expect(defaultProps.fetchHistory).toHaveBeenCalledWith('test-integration-123', '', '');
  });

  it('renderiza botões de ação (ATUALIZAR, SINCRONIZAR TUDO e TESTE DE ESCALA)', () => {
    render(<HistoryControls {...defaultProps} />);
    
    expect(screen.getByText('ATUALIZAR')).toBeInTheDocument();
    expect(screen.getByText('SINCRONIZAR TUDO')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /MAIS CONFIGURAÇÕES/i }));
    expect(screen.getByText('TESTE DE ESCALA')).toBeInTheDocument();
  });

  it('chama fetchHistory ao clicar em ATUALIZAR', () => {
    render(<HistoryControls {...defaultProps} />);
    const refreshBtn = screen.getByText('ATUALIZAR');
    fireEvent.click(refreshBtn);
    expect(defaultProps.fetchHistory).toHaveBeenCalled();
  });

  it('chama handleSyncAllHistory ao clicar em SINCRONIZAR TUDO', () => {
    render(<HistoryControls {...defaultProps} />);
    const syncBtn = screen.getByText('SINCRONIZAR TUDO');
    fireEvent.click(syncBtn);
    expect(defaultProps.handleSyncAllHistory).toHaveBeenCalledWith('test-integration-123');
  });

  it('permite alternar o filtro de Mapeamento', () => {
    render(<HistoryControls {...defaultProps} />);
    fireEvent.click(screen.getByRole('button', { name: /MAIS CONFIGURAÇÕES/i }));
    const select = screen.getByDisplayValue('TODOS');
    fireEvent.change(select, { target: { value: 'mapped' } });
    expect(defaultProps.setWebhookHistoryMappingFilter).toHaveBeenCalledWith('mapped');
  });

  it('abre dropdown pesquisável do ManyChat em portal e filtra por COM ERRO', () => {
    render(<HistoryControls {...defaultProps} />);
    fireEvent.click(screen.getByRole('button', { name: /MAIS CONFIGURAÇÕES/i }));
    const trigger = screen.getByLabelText('Filtrar por status do ManyChat');
    fireEvent.click(trigger);

    const searchBox = screen.getByPlaceholderText('Filtrar status ManyChat...');
    fireEvent.change(searchBox, { target: { value: 'erro' } });

    const errorOption = screen.getByRole('option', { name: 'COM ERRO' });
    fireEvent.click(errorOption);

    expect(defaultProps.setWebhookHistoryManychatFilter).toHaveBeenCalledWith('failed');
    expect(defaultProps.setHistoryCurrentPage).toHaveBeenCalledWith(1);
  });

  it('permite filtrar apenas erros do ManyChat exceto falta de número', () => {
    render(<HistoryControls {...defaultProps} />);
    fireEvent.click(screen.getByRole('button', { name: /MAIS CONFIGURAÇÕES/i }));
    const trigger = screen.getByLabelText('Filtrar por status do ManyChat');
    fireEvent.click(trigger);

    const searchBox = screen.getByPlaceholderText('Filtrar status ManyChat...');
    fireEvent.change(searchBox, { target: { value: 'falta' } });

    const option = screen.getByRole('option', { name: 'ERRO (SEM FALTA DE Nº)' });
    fireEvent.click(option);

    expect(defaultProps.setWebhookHistoryManychatFilter).toHaveBeenCalledWith('failed_other');
    expect(defaultProps.setHistoryCurrentPage).toHaveBeenCalledWith(1);
  });

  it('fecha o dropdown do ManyChat ao pressionar ESC', () => {
    render(<HistoryControls {...defaultProps} />);
    fireEvent.click(screen.getByRole('button', { name: /MAIS CONFIGURAÇÕES/i }));
    const trigger = screen.getByLabelText('Filtrar por status do ManyChat');
    fireEvent.click(trigger);

    expect(screen.getByRole('listbox', { name: 'Filtrar por status do ManyChat' })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByRole('listbox', { name: 'Filtrar por status do ManyChat' })).not.toBeInTheDocument();
  });

  it('chama handleRetryManychat ao clicar no botão dedicado RE-TENTAR MANYCHAT', () => {
    render(<HistoryControls {...defaultProps} />);
    const retryBtn = screen.getByText('RE-TENTAR MANYCHAT');
    fireEvent.click(retryBtn);
    expect(defaultProps.handleRetryManychat).toHaveBeenCalledWith('test-integration-123', []);
  });

  it('exibe contador no botão RE-TENTAR MANYCHAT quando há registros selecionados', () => {
    render(
      <HistoryControls
        {...defaultProps}
        selectedHistoryIdsLength={2}
        selectedHistoryIds={[10, 20]}
      />
    );
    const retryBtn = screen.getByText('RE-TENTAR MANYCHAT (2)');
    fireEvent.click(retryBtn);
    expect(defaultProps.handleRetryManychat).toHaveBeenCalledWith('test-integration-123', [10, 20]);
  });

  it('permite filtrar por período de datas (De e Até) e exibe total filtrado no botão quando selectAllFiltered está ativo', () => {
    const setDateStart = vi.fn();
    const setDateEnd = vi.fn();
    render(
      <HistoryControls
        {...defaultProps}
        webhookHistoryDateFilter=""
        setWebhookHistoryDateFilter={setDateStart}
        webhookHistoryDateEndFilter=""
        setWebhookHistoryDateEndFilter={setDateEnd}
        selectAllFiltered={true}
        totalFilteredCount={340}
      />
    );

    fireEvent.click(screen.getByRole('button', { name: /MAIS CONFIGURAÇÕES/i }));
    const startInput = screen.getByLabelText('Filtrar por data inicial');
    const endInput = screen.getByLabelText('Filtrar por data final');
    fireEvent.change(startInput, { target: { value: '2026-12-20' } });
    fireEvent.change(endInput, { target: { value: '2026-12-22' } });

    expect(setDateStart).toHaveBeenCalledWith('2026-12-20');
    expect(setDateEnd).toHaveBeenCalledWith('2026-12-22');
    expect(screen.getByText('RE-TENTAR MANYCHAT (340)')).toBeInTheDocument();
  });
});
