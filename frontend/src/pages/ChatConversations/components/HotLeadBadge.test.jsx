import React from 'react';
import { render, screen, act } from '@testing-library/react';
import { describe, it, expect, beforeEach } from 'vitest';

import HotLeadBadge from './HotLeadBadge';
import { applyHotLeadEvent, resetHotLeadsStore, setHotLeadPriority } from '../hooks/hotLeadsStore';

describe('HotLeadBadge', () => {
    beforeEach(() => act(() => resetHotLeadsStore()));

    it('não aparece quando o contato não é lead quente', () => {
        render(<HotLeadBadge phone="5511999999999" />);
        expect(screen.queryByTestId('hot-lead-badge')).toBeNull();
    });

    it('mostra a prioridade e casa o telefone só pelos dígitos', () => {
        act(() => setHotLeadPriority('5511999999999', 'Alta'));
        render(<HotLeadBadge phone="+55 (11) 99999-9999" />);
        expect(screen.getByTestId('hot-lead-badge').textContent).toContain('Lead Quente · Alta');
    });

    it('versão compacta mostra só a prioridade', () => {
        act(() => setHotLeadPriority('5511999999999', 'Baixa'));
        render(<HotLeadBadge phone="5511999999999" compact />);
        expect(screen.getByTestId('hot-lead-badge').textContent).toContain('Baixa');
        expect(screen.getByTestId('hot-lead-badge').textContent).not.toContain('Lead Quente');
    });

    it('atualiza em tempo real com os eventos de criar, alterar e remover', () => {
        render(<HotLeadBadge phone="5511999999999" />);
        act(() => applyHotLeadEvent('new_hot_lead', { contact_phone: '5511999999999', priority: 'Média' }));
        expect(screen.getByTestId('hot-lead-badge').textContent).toContain('Média');
        act(() => applyHotLeadEvent('hot_lead_updated', { contact_phone: '5511999999999', priority: 'Alta' }));
        expect(screen.getByTestId('hot-lead-badge').textContent).toContain('Alta');
        act(() => applyHotLeadEvent('hot_lead_deleted', { contact_phone: '5511999999999' }));
        expect(screen.queryByTestId('hot-lead-badge')).toBeNull();
    });
});
