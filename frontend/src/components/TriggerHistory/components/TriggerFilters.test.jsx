import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { describe, it, expect, vi } from 'vitest';
import TriggerFilters from './TriggerFilters';

describe('TriggerFilters Component', () => {
  const defaultProps = {
    filterName: '',
    setFilterName: vi.fn(),
    dateRange: 'all',
    setDateRange: vi.fn(),
    filterStatus: 'all',
    setFilterStatus: vi.fn(),
    triggerType: 'all',
    setTriggerType: vi.fn(),
    customStart: '',
    setCustomStart: vi.fn(),
    customEnd: '',
    setCustomEnd: vi.fn(),
    itemsPerPage: 10,
    setItemsPerPage: vi.fn(),
    fetchHistory: vi.fn(),
    setPage: vi.fn()
  };

  it('deve renderizar campos de busca, ordenação e filtros padrão sem botões soltos de navegação', () => {
    render(
      <TriggerFilters
        {...defaultProps}
        onNavigateToBulk={vi.fn()}
        onNavigateToFunnels={vi.fn()}
        onNavigateToChat={vi.fn()}
        setShowOnlyPinned={vi.fn()}
        setShowOnlyAbTest={vi.fn()}
        setShowOnlyTemplateAborted={vi.fn()}
      />
    );
    expect(screen.getByPlaceholderText('Buscar por funil...')).toBeInTheDocument();
    expect(screen.getByText('Todo o período')).toBeInTheDocument();
    expect(screen.getByText('Todos os status')).toBeInTheDocument();
    expect(screen.getByTestId('history-extra-filters-btn')).toBeInTheDocument();
    expect(screen.getByTestId('history-more-options-btn')).toBeInTheDocument();

    // Dropdowns começam fechados (não poluem a barra)
    expect(screen.queryByText('Disparo em Massa')).not.toBeInTheDocument();
    expect(screen.queryByText('Funis')).not.toBeInTheDocument();
    expect(screen.queryByTestId('filter-ab-test-only-btn')).not.toBeInTheDocument();
  });

  it('deve abrir dropdown "Mais opções" e acionar Disparo em Massa, Funis e Chat', () => {
    const onNavigateToBulk = vi.fn();
    const onNavigateToFunnels = vi.fn();
    const onNavigateToChat = vi.fn();
    render(
      <TriggerFilters
        {...defaultProps}
        onNavigateToBulk={onNavigateToBulk}
        onNavigateToFunnels={onNavigateToFunnels}
        onNavigateToChat={onNavigateToChat}
      />
    );

    fireEvent.click(screen.getByTestId('history-more-options-btn'));
    fireEvent.click(screen.getByText('Disparo em Massa'));
    expect(onNavigateToBulk).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('history-more-options-menu')).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId('history-more-options-btn'));
    fireEvent.click(screen.getByText('Funis'));
    expect(onNavigateToFunnels).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId('history-more-options-btn'));
    fireEvent.click(screen.getByText('Chat'));
    expect(onNavigateToChat).toHaveBeenCalledTimes(1);
  });

  it('deve abrir dropdown "Filtros", exibir contagem ativa e acionar Fixados, Teste A/B e Template Abortado', () => {
    const setShowOnlyPinned = vi.fn();
    const setShowOnlyAbTest = vi.fn();
    const setShowOnlyTemplateAborted = vi.fn();
    render(
      <TriggerFilters
        {...defaultProps}
        showOnlyPinned={true}
        setShowOnlyPinned={setShowOnlyPinned}
        showOnlyAbTest={false}
        setShowOnlyAbTest={setShowOnlyAbTest}
        showOnlyTemplateAborted={true}
        setShowOnlyTemplateAborted={setShowOnlyTemplateAborted}
      />
    );

    expect(screen.getByText('Filtros (2)')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('history-extra-filters-btn'));

    fireEvent.click(screen.getByTestId('filter-pinned-only-btn'));
    expect(setShowOnlyPinned).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId('filter-ab-test-only-btn'));
    expect(setShowOnlyAbTest).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId('filter-template-aborted-only-btn'));
    expect(setShowOnlyTemplateAborted).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByText('Limpar filtros'));
    expect(setShowOnlyPinned).toHaveBeenLastCalledWith(false);
    expect(setShowOnlyAbTest).toHaveBeenLastCalledWith(false);
    expect(setShowOnlyTemplateAborted).toHaveBeenLastCalledWith(false);
  });

  it('fecha os dropdowns com ESC e ao clicar fora', () => {
    render(
      <TriggerFilters
        {...defaultProps}
        onNavigateToBulk={vi.fn()}
        setShowOnlyAbTest={vi.fn()}
      />
    );

    fireEvent.click(screen.getByTestId('history-extra-filters-btn'));
    expect(screen.getByTestId('history-extra-filters-menu')).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByTestId('history-extra-filters-menu')).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId('history-more-options-btn'));
    expect(screen.getByTestId('history-more-options-menu')).toBeInTheDocument();
    fireEvent.click(document.querySelector('.fixed.inset-0'));
    expect(screen.queryByTestId('history-more-options-menu')).not.toBeInTheDocument();
  });
});
