import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { renderHook, act } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('../../../AuthContext', () => ({ fetchWithAuth: vi.fn() }));
vi.mock('react-hot-toast', () => ({ toast: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn() }) }));

import { fetchWithAuth } from '../../../AuthContext';
import HotLeadMenuItem from './HotLeadMenuItem';
import { useConversationHotLead } from '../hooks/useConversationHotLead';

const okJson = (body) => Promise.resolve({ ok: true, json: () => Promise.resolve(body) });

describe('HotLeadMenuItem', () => {
    it('mostra "Marcar como Lead Quente" e as 3 prioridades ao expandir', () => {
        const onSelect = vi.fn();
        render(<HotLeadMenuItem lead={null} canRemove onSelectPriority={onSelect} onRequestRemove={() => {}} />);
        fireEvent.click(screen.getByText('Marcar como Lead Quente'));
        ['Baixa', 'Média', 'Alta'].forEach(p => expect(screen.getByText(p)).toBeTruthy());
        expect(screen.queryByText('Remover dos Leads Quentes')).toBeNull();
        fireEvent.click(screen.getByText('Alta'));
        expect(onSelect).toHaveBeenCalledWith('Alta');
    });

    it('quando já é lead mostra a prioridade atual e a opção de remover', () => {
        const onRemove = vi.fn();
        render(<HotLeadMenuItem lead={{ id: 1, priority: 'Média' }} canRemove onSelectPriority={() => {}} onRequestRemove={onRemove} />);
        fireEvent.click(screen.getByText('Lead Quente · Média'));
        expect(screen.getByText('Média').closest('button').disabled).toBe(true);
        fireEvent.click(screen.getByText('Remover dos Leads Quentes'));
        expect(onRemove).toHaveBeenCalled();
    });

    it('vendedor não vê a opção de remover', () => {
        render(<HotLeadMenuItem lead={{ id: 1, priority: 'Alta' }} canRemove={false} onSelectPriority={() => {}} onRequestRemove={() => {}} />);
        fireEvent.click(screen.getByText('Lead Quente · Alta'));
        expect(screen.queryByText('Remover dos Leads Quentes')).toBeNull();
    });
});

describe('useConversationHotLead', () => {
    beforeEach(() => fetchWithAuth.mockReset());

    it('só consulta quando o menu está aberto e marca com a prioridade escolhida', async () => {
        fetchWithAuth.mockImplementation((url) => String(url || '').includes('by-phone')
            ? okJson({ lead: null })
            : okJson({ lead: { id: 9, priority: 'Baixa' }, created: true }));

        const { result, rerender } = renderHook((props) => useConversationHotLead(props), {
            initialProps: { phone: '5511999999999', contactName: 'Fulano', clientId: 14, enabled: false },
        });
        expect(fetchWithAuth).not.toHaveBeenCalled();

        rerender({ phone: '5511999999999', contactName: 'Fulano', clientId: 14, enabled: true });
        await waitFor(() => expect(fetchWithAuth).toHaveBeenCalled());
        expect(fetchWithAuth.mock.calls[0][0]).toContain('/hot-leads/by-phone?phone=5511999999999');

        await act(async () => { await result.current.markAsHotLead('Baixa'); });
        const [url, opts] = fetchWithAuth.mock.calls.find(c => String(c[0]).includes('/hot-leads/manual'));
        expect(url).toContain('/hot-leads/manual');
        expect(JSON.parse(opts.body)).toEqual({ contact_phone: '5511999999999', contact_name: 'Fulano', priority: 'Baixa' });
        expect(opts.headers['X-Client-ID']).toBe(14);
        expect(result.current.lead).toEqual({ id: 9, priority: 'Baixa' });
    });
});
