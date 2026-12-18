import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Header from './Header';

describe('WebhookLeads Header', () => {
  const buildProps = (overrides = {}) => ({
    selectedLeads: [],
    selectAllPages: false,
    total: 100,
    setIsDeleteModalOpen: vi.fn(),
    setLeadToDelete: vi.fn(),
    setIsBulkTagModalOpen: vi.fn(),
    onOpenBlockModal: vi.fn(),
    onUnblockSelected: vi.fn(),
    setIsCleanConfirmOpen: vi.fn(),
    isCleaningTags: false,
    setIsCreateModalOpen: vi.fn(),
    setIsImportModalOpen: vi.fn(),
    handleExport: vi.fn(),
    fetchLeads: vi.fn(),
    fetchFilters: vi.fn(),
    loading: false,
    onNavigateToImportHistory: vi.fn(),
    onNavigateToIntegrations: vi.fn(),
    onNavigateToBulk: vi.fn(),
    onNavigateToDispatchHistory: vi.fn(),
    onNavigateToChat: vi.fn(),
    ...overrides
  });

  it('exibe os botões principais na barra superior e agrupa os demais em Mais opções', () => {
    const props = buildProps();
    render(<Header {...props} />);

    expect(screen.getByText('Sincronizar')).toBeInTheDocument();
    expect(screen.getByText('Novo Contato')).toBeInTheDocument();
    expect(screen.getByText('Importar')).toBeInTheDocument();
    expect(screen.getByText('Atualizar')).toBeInTheDocument();
    expect(screen.getByText('Mais opções')).toBeInTheDocument();

    // Itens agrupados não devem aparecer antes de abrir o dropdown
    expect(screen.queryByText('Exportar CSV')).not.toBeInTheDocument();
    expect(screen.queryByText('Integrações')).not.toBeInTheDocument();

    fireEvent.click(screen.getByText('Mais opções'));

    expect(screen.getByText('Exportar CSV')).toBeInTheDocument();
    expect(screen.getByText('Integrações')).toBeInTheDocument();
    expect(screen.getByText('Disparo em Massa')).toBeInTheDocument();
    expect(screen.getByText('Hist. de Disparos')).toBeInTheDocument();
    expect(screen.getByText('Atendimento')).toBeInTheDocument();
    expect(screen.getByText('Histórico de Importação')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Integrações'));
    expect(props.onNavigateToIntegrations).toHaveBeenCalledTimes(1);
    expect(screen.queryByText('Exportar CSV')).not.toBeInTheDocument();
  });

  it('fecha o dropdown Mais opções ao pressionar ESC e exibe ações em massa quando há seleção', () => {
    const props = buildProps({ selectedLeads: [1, 2] });
    render(<Header {...props} />);

    expect(screen.getByText('Etiquetar (2)')).toBeInTheDocument();
    expect(screen.getByText('Excluir (2)')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Mais opções'));
    expect(screen.getByText('Exportar CSV')).toBeInTheDocument();

    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByText('Exportar CSV')).not.toBeInTheDocument();
  });
});
