import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import LabelCard from './LabelCard';
import DeleteLabelModal from './DeleteLabelModal';
import LabelUsageModal from './LabelUsageModal';

const label = {
    id: 3,
    name: 'Cliente VIP',
    color: '#EF4444',
    contact_count: 228,
    used_in: [
        { place: 'Integração webhook', title: 'Hotmart → Compra Aprovada', field: 'Etiquetas na conversa', view: 'integrations' },
        { place: 'Funil', title: 'Boas-vindas', field: 'Nó Condição', view: 'funnels' },
        { place: 'Configurações do WhatsApp', title: 'Etiqueta de atendimento humano', field: 'Configuração', view: 'settings' },
    ],
};

describe('Uso das etiquetas no cadastro único', () => {
    it('card mostra contatos e quantos lugares usam a etiqueta', () => {
        const onShowUsage = vi.fn();
        render(<LabelCard label={label} onEdit={vi.fn()} onDelete={vi.fn()} onShowUsage={onShowUsage} />);
        expect(screen.getByText(/228 contatos/)).toBeInTheDocument();
        fireEvent.click(screen.getByText('usada em 3 lugares'));
        expect(onShowUsage).toHaveBeenCalledWith(label);
    });

    it('pop-up lista os lugares e o botão Abrir navega para a tela', () => {
        const events = [];
        const listener = (e) => events.push([e.type, e.detail]);
        window.addEventListener('navigate-view', listener);
        window.addEventListener('close-settings', listener);
        render(<LabelUsageModal label={label} onClose={vi.fn()} />);
        expect(screen.getByText('Hotmart → Compra Aprovada')).toBeInTheDocument();
        fireEvent.click(screen.getAllByText('Abrir')[0]);
        expect(events).toContainEqual(['close-settings', null]);
        expect(events.some(([t, d]) => t === 'navigate-view' && ['integrations', 'funnels'].includes(d))).toBe(true);
        window.removeEventListener('navigate-view', listener);
        window.removeEventListener('close-settings', listener);
    });

    it('excluir etiqueta em uso avisa e pede confirmação', () => {
        const onConfirm = vi.fn();
        render(<DeleteLabelModal labelToDelete={label} onClose={vi.fn()} onConfirm={onConfirm} deletingId={null} />);
        expect(screen.getByText(/está em uso em 3 lugares/)).toBeInTheDocument();
        fireEvent.click(screen.getByText('Excluir mesmo assim'));
        expect(onConfirm).toHaveBeenCalled();
    });

    it('excluir etiqueta sem uso mostra a confirmação simples', () => {
        render(<DeleteLabelModal labelToDelete={{ ...label, used_in: [] }} onClose={vi.fn()} onConfirm={vi.fn()} deletingId={null} />);
        expect(screen.queryByText(/está em uso/)).toBeNull();
        expect(screen.getByText('Excluir')).toBeInTheDocument();
    });
});
