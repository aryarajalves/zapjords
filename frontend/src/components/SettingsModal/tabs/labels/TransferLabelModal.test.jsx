import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import TransferLabelModal from './TransferLabelModal';

const usedIn = [
    { place: 'Integração webhook', title: 'kiwify → compra_aprovada', field: 'Etiquetas na conversa', view: 'integrations' },
];
const labels = [
    { id: 1, name: 'origem', color: '#EF4444', contact_count: 3, used_in: usedIn },
    { id: 2, name: 'destino', color: '#3B82F6', contact_count: 0, used_in: [] },
];

describe('TransferLabelModal - lugares onde a etiqueta é usada', () => {
    it('no modo Mover já vem marcado para trocar nos lugares e envia update_configs=true', () => {
        const onConfirm = vi.fn();
        render(<TransferLabelModal labelToTransfer={labels[0]} labels={labels} onClose={vi.fn()} onConfirm={onConfirm} />);

        expect(screen.getByText(/está em uso em 1 lugar/)).toBeInTheDocument();
        const box = screen.getByTestId('transfer-update-configs');
        expect(box).toBeChecked();
        expect(screen.getByText(/Trocar "origem" por "destino" também nesses lugares/)).toBeInTheDocument();

        fireEvent.click(document.getElementById('btn-confirm-transfer'));
        expect(onConfirm).toHaveBeenCalledWith('destino', 'move', true);
    });

    it('no modo Copiar vem desmarcado e envia update_configs=false', () => {
        const onConfirm = vi.fn();
        render(<TransferLabelModal labelToTransfer={labels[0]} labels={labels} onClose={vi.fn()} onConfirm={onConfirm} />);

        fireEvent.click(screen.getByText('Copiar (Adicionar)'));
        expect(screen.getByTestId('transfer-update-configs')).not.toBeChecked();
        expect(screen.getByText(/Adicionar "destino" junto de "origem" nesses lugares/)).toBeInTheDocument();

        fireEvent.click(document.getElementById('btn-confirm-transfer'));
        expect(onConfirm).toHaveBeenCalledWith('destino', 'copy', false);
    });

    it('sem uso em configurações não mostra a opção', () => {
        render(<TransferLabelModal labelToTransfer={labels[1]} labels={labels} onClose={vi.fn()} onConfirm={vi.fn()} />);
        expect(screen.queryByTestId('transfer-update-configs')).not.toBeInTheDocument();
    });
});
