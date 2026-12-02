import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import IntegrationsTable from './IntegrationsTable';

vi.mock('react-hot-toast', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

const MOCK_INTEGRATIONS = [
  {
    id: 'int-1',
    name: 'Hotmart - Bússola Astrológica',
    platform: 'hotmart',
    custom_slug: 'hotmart-bussola',
    mappings: [{ id: 1 }, { id: 2 }],
    history_count: 1,
    is_pinned: true,
  },
];

function renderTable() {
  return render(
    <IntegrationsTable
      loading={false}
      filteredIntegrations={MOCK_INTEGRATIONS}
      paginatedIntegrations={MOCK_INTEGRATIONS}
      listPageSize={5}
      setListPageSize={vi.fn()}
      listCurrentPage={1}
      setListCurrentPage={vi.fn()}
      safePage={1}
      totalPages={1}
      filterPlatform=""
      totalIntegrationsCount={1}
      recentUpdatedIntegrationIds={new Set()}
      onOpenHistory={vi.fn()}
      onOpenDispatchHistory={vi.fn()}
      onOpenTestModal={vi.fn()}
      onOpenEditModal={vi.fn()}
      onOpenDeleteModal={vi.fn()}
      onTogglePin={vi.fn()}
      pinningId={null}
    />
  );
}

describe('IntegrationsTable Drag-to-Scroll', () => {
  beforeEach(() => {
    Object.assign(navigator, {
      clipboard: {
        writeText: vi.fn().mockResolvedValue(undefined),
      },
    });
  });

  it('aplica cursor-grab inicialmente e rola horizontalmente ao arrastar a partir da coluna Webhook URL sem copiar acidentalmente', () => {
    renderTable();
    const container = screen.getByTestId('integrations-table-scroll-container');
    expect(container.className).toContain('cursor-grab');
    container.scrollLeft = 20;

    const urlButton = screen.getByTitle('Clique para copiar a URL do Webhook');
    fireEvent.mouseDown(urlButton, { button: 0, clientX: 300 });
    fireEvent.mouseMove(window, { clientX: 210 });

    expect(container.className).toContain('cursor-grabbing');
    expect(container.className).toContain('select-none');
    expect(container.scrollLeft).toBe(110);

    fireEvent.mouseUp(window);
    fireEvent.click(urlButton);

    expect(navigator.clipboard.writeText).not.toHaveBeenCalled();
    expect(container.className).toContain('cursor-grab');
  });

  it('mantém a cópia da URL funcionando em um clique normal sem arraste', () => {
    renderTable();
    const urlButton = screen.getByTitle('Clique para copiar a URL do Webhook');

    fireEvent.mouseDown(urlButton, { button: 0, clientX: 300 });
    fireEvent.mouseUp(window);
    fireEvent.click(urlButton);

    expect(navigator.clipboard.writeText).toHaveBeenCalledWith(
      expect.stringContaining('/api/webhooks/hotmart-bussola')
    );
  });
});
