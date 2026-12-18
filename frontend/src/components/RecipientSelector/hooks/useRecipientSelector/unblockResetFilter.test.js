import { renderHook, act, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('react-hot-toast', () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
vi.mock('../../../../contexts/ClientContext', () => ({ useClient: () => ({ activeClient: { id: 1 } }) }));
vi.mock('../../../../AuthContext', () => ({ fetchWithAuth: vi.fn() }));
vi.mock('./useKanbanRecipients', () => ({ useKanbanRecipients: () => ({}) }));
vi.mock('./useFileImport', () => ({ useFileImport: () => ({}) }));
vi.mock('./useValidation', () => ({ useValidation: () => ({}) }));
vi.mock('./useTagManagement', () => ({ useTagManagement: () => ({ selectedTags: [], loadFilters: vi.fn() }) }));

import { fetchWithAuth } from '../../../../AuthContext';
import { useRecipientSelector } from './index';

describe('useRecipientSelector - desbloqueio com filtro de bloqueados', () => {
    beforeEach(() => {
        fetchWithAuth.mockResolvedValue({ ok: true, json: async () => ({}) });
    });

    it('limpa o filtro de bloqueados quando o último bloqueado é desbloqueado', async () => {
        const { result } = renderHook(() => useRecipientSelector({ onSelect: vi.fn() }));

        act(() => {
            result.current.setContacts([
                { phone: '5511999990001', is_blocked: true, vars: {} },
                { phone: '5511999990002', is_blocked: true, vars: {} },
                { phone: '5511999990003', is_blocked: false, vars: {} },
            ]);
            result.current.setFilterBlockedOnly(true);
        });
        expect(result.current.filteredContacts).toHaveLength(2);

        await act(async () => { await result.current.unblockContact('5511999990001'); });
        expect(result.current.filterBlockedOnly).toBe(true);
        expect(result.current.filteredContacts).toHaveLength(1);

        await act(async () => { await result.current.unblockContact('5511999990002'); });
        await waitFor(() => expect(result.current.filterBlockedOnly).toBe(false));
        expect(result.current.filteredContacts).toHaveLength(3);
    });

    it('limpa o filtro "só excluídos" e restaura a visão normal quando o filtro de exclusão é limpo', async () => {
        const { result, rerender } = renderHook(
            ({ exclusionList }) => useRecipientSelector({ onSelect: vi.fn(), exclusionList }),
            { initialProps: { exclusionList: ['5511999990001'] } }
        );

        act(() => {
            result.current.setContacts([
                { phone: '5511999990001', is_blocked: false, vars: {} },
                { phone: '5511999990002', is_blocked: false, vars: {} },
            ]);
            result.current.setFilterExcludedOnly(true);
        });
        expect(result.current.filteredContacts).toHaveLength(1);

        // Simula limpar a lista de exclusão
        rerender({ exclusionList: [] });

        await waitFor(() => expect(result.current.filterExcludedOnly).toBe(false));
        expect(result.current.filteredContacts).toHaveLength(2);
    });
});
