import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import HotLeadsPagination from '../pages/HotLeads/HotLeadsPagination';
import { LeadHistoryModal } from '../pages/SalesKanban/components/LeadHistoryModal';
import EmailInboundTable from '../components/EmailMarketing/EmailInbound/EmailInboundTable';

describe('Fase 2 de Paginação - Componentes Frontend', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('HotLeadsPagination', () => {
    it('renderiza contagem, desabilita Anterior na página 1 e navega para próxima página', () => {
      const onPageChange = vi.fn();

      render(
        <HotLeadsPagination
          page={1}
          totalPages={3}
          total={45}
          limit={20}
          visibleCount={20}
          onPageChange={onPageChange}
        />
      );

      expect(screen.getByText((_, node) => node.textContent === 'Página 1 de 3')).toBeInTheDocument();
      expect(screen.getByText('45')).toBeInTheDocument();

      const prevBtn = screen.getByRole('button', { name: /Anterior/i });
      const nextBtn = screen.getByRole('button', { name: /Próxima|Próximo/i });
      expect(prevBtn).toBeDisabled();
      expect(nextBtn).not.toBeDisabled();

      fireEvent.click(nextBtn);
      expect(onPageChange).toHaveBeenCalledWith(2);
    });
  });

  describe('LeadHistoryModal', () => {
    it('carrega página 1 com limit=50 e concatena página 2 ao clicar em Carregar mais atividades', async () => {
      global.fetch = vi
        .fn()
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({
            deal_id: 10,
            contact_name: 'Maria Lead',
            timeline: [
              {
                id: 1,
                action_type: 'created',
                title: 'Lead criado',
                description: 'Origem LP',
                created_at: '2026-11-30T10:00:00Z'
              }
            ],
            total: 2,
            page: 1,
            limit: 50,
            total_pages: 2,
            has_more: true
          })
        })
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({
            deal_id: 10,
            contact_name: 'Maria Lead',
            timeline: [
              {
                id: 2,
                action_type: 'stage_changed',
                title: 'Movido para Proposta',
                description: 'Avanço manual',
                created_at: '2026-11-30T11:00:00Z'
              }
            ],
            total: 2,
            page: 2,
            limit: 50,
            total_pages: 2,
            has_more: false
          })
        });

      render(
        <LeadHistoryModal
          isOpen={true}
          onClose={vi.fn()}
          deal={{ id: 10, contact_name: 'Maria Lead', phone: '5511999999999' }}
          clientId={1}
        />
      );

      expect(await screen.findByText('Lead criado')).toBeInTheDocument();
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/crm/deals/10/history?page=1&limit=50'),
        expect.any(Object)
      );

      const loadMoreBtn = screen.getByRole('button', { name: /Carregar mais atividades/i });
      fireEvent.click(loadMoreBtn);

      expect(await screen.findByText('Movido para Proposta')).toBeInTheDocument();
      expect(screen.getByText('Lead criado')).toBeInTheDocument();
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/crm/deals/10/history?page=2&limit=50'),
        expect.any(Object)
      );

      await waitFor(() => {
        expect(screen.queryByRole('button', { name: /Carregar mais atividades/i })).not.toBeInTheDocument();
      });
    });
  });

  describe('EmailInboundTable', () => {
    it('renderiza barra de paginação sem opção 200 e dispara callbacks de página e limite', () => {
      const setPage = vi.fn();
      const setPageSize = vi.fn();

      render(
        <EmailInboundTable
          inbounds={[
            {
              id: 1,
              from_name: 'Carlos',
              from_email: 'carlos@teste.com',
              subject: 'Dúvida',
              is_read: false,
              created_at: '2026-11-30T12:00:00Z'
            }
          ]}
          loading={false}
          search=""
          setSearch={vi.fn()}
          page={1}
          setPage={setPage}
          pageSize={20}
          setPageSize={setPageSize}
          total={35}
          totalPages={2}
          onRefresh={vi.fn()}
          onOpenInbound={vi.fn()}
        />
      );

      expect(screen.getByText(/Página 1 de 2/i)).toBeInTheDocument();
      expect(screen.getByText('35')).toBeInTheDocument();

      const nextBtn = screen.getByRole('button', { name: /Próximo/i });
      fireEvent.click(nextBtn);
      expect(setPage).toHaveBeenCalledTimes(1);

      const select = screen.getByLabelText('Itens por página');
      expect(select.querySelector('option[value="200"]')).toBeNull();
      fireEvent.change(select, { target: { value: '50' } });
      expect(setPageSize).toHaveBeenCalledWith(50);
      expect(setPage).toHaveBeenCalledWith(1);
    });
  });
});
