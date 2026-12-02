import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ColumnDealsList } from '../pages/SalesKanban/components/ColumnDealsList';
import UserTable from '../pages/Users/components/UserTable';
import InvitationTable from '../pages/Users/components/InvitationTable';

vi.mock('../pages/SalesKanban/components/KanbanCard', () => ({
  KanbanCard: ({ deal }) => <div data-testid={`deal-card-${deal.id}`}>{deal.contact_name}</div>
}));

describe('Fase 3 de Paginação - Componentes Frontend', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('Kanban ColumnDealsList + KanbanColumnLoadMore', () => {
    it('exibe botão Carregar mais leads quando has_more=true e concatena página 2 sem duplicar', async () => {
      global.fetch = vi.fn().mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          items: [
            { id: 1, contact_name: 'Lead 1 (dup)' },
            { id: 2, contact_name: 'Lead 2' }
          ],
          total: 2,
          page: 2,
          limit: 50,
          total_pages: 2,
          has_more: false
        })
      });

      const stage = {
        id: 77,
        client_id: 1,
        has_more: true,
        deals: [{ id: 1, contact_name: 'Lead 1' }]
      };

      render(
        <ColumnDealsList
          stage={stage}
          currentTime={new Date()}
          onEditDeal={vi.fn()}
          onDeleteDeal={vi.fn()}
          onOpenChat={vi.fn()}
          onOpenHistory={vi.fn()}
          onSendTemplate={vi.fn()}
          selectedDealIds={[]}
          onToggleSelectDeal={vi.fn()}
        />
      );

      expect(screen.getByTestId('deal-card-1')).toBeInTheDocument();
      const loadMoreBtn = screen.getByRole('button', { name: /Carregar mais leads/i });
      fireEvent.click(loadMoreBtn);

      expect(await screen.findByTestId('deal-card-2')).toBeInTheDocument();
      expect(screen.getAllByTestId('deal-card-1')).toHaveLength(1);
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/crm/stages/77/deals?page=2&limit=50'),
        expect.any(Object)
      );

      await waitFor(() => {
        expect(screen.queryByRole('button', { name: /Carregar mais leads/i })).not.toBeInTheDocument();
      });
    });
  });

  describe('UserTable e InvitationTable sem .slice()', () => {
    it('UserTable renderiza todos os itens recebidos do servidor e usa totalItems na paginação', () => {
      const users = Array.from({ length: 2 }, (_, idx) => ({
        id: idx + 1,
        full_name: `Usuário ${idx + 1}`,
        email: `u${idx + 1}@teste.com`,
        role: 'admin',
        is_active: true,
        created_at: '2026-11-30T10:00:00Z'
      }));

      render(
        <UserTable
          users={users}
          handleOpenEditModal={vi.fn()}
          confirmDeleteUser={vi.fn()}
          currentPage={1}
          setCurrentPage={vi.fn()}
          itemsPerPage={5}
          setItemsPerPage={vi.fn()}
          totalItems={12}
        />
      );

      expect(screen.getByText('Usuário 1')).toBeInTheDocument();
      expect(screen.getByText('Usuário 2')).toBeInTheDocument();
      expect(screen.getByText('12')).toBeInTheDocument();
    });

    it('InvitationTable renderiza convites recebidos do servidor com totalItems server-side', () => {
      const invitations = [
        {
          id: 1,
          token: 'tok-abc-1',
          role: 'admin',
          is_used: false,
          client_ids: [],
          created_at: '2026-11-30T10:00:00Z'
        }
      ];

      render(
        <InvitationTable
          invitations={invitations}
          clients={[]}
          confirmDeleteInvitation={vi.fn()}
          currentPage={1}
          setCurrentPage={vi.fn()}
          itemsPerPage={5}
          setItemsPerPage={vi.fn()}
          totalItems={9}
        />
      );

      expect(screen.getByText('admin')).toBeInTheDocument();
      expect(screen.getByText('Sem Expiração')).toBeInTheDocument();
      expect(screen.getByText('9')).toBeInTheDocument();
    });
  });
});
