import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import DuplicateNodeConfirmModal from './DuplicateNodeConfirmModal';

describe('DuplicateNodeConfirmModal', () => {
  const sampleNode = {
    id: 'node_42',
    type: 'emailNode',
    data: { subject: 'Boas-vindas VIP' },
  };

  it('não renderiza nada quando node é null', () => {
    render(<DuplicateNodeConfirmModal node={null} onCancel={vi.fn()} onConfirm={vi.fn()} />);
    expect(screen.queryByTestId('duplicate-node-confirm-modal')).not.toBeInTheDocument();
  });

  it('renderiza centralizado via portal, não fecha clicando fora, fecha com ESC e confirma duplicação', () => {
    const onCancel = vi.fn();
    const onConfirm = vi.fn();
    render(<DuplicateNodeConfirmModal node={sampleNode} onCancel={onCancel} onConfirm={onConfirm} />);

    const dialog = screen.getByTestId('duplicate-node-confirm-modal');
    expect(dialog).toBeInTheDocument();
    expect(screen.getByText('Disparo de E-mail')).toBeInTheDocument();
    expect(screen.getByText('Boas-vindas VIP')).toBeInTheDocument();

    // Não fecha clicando no backdrop
    fireEvent.click(dialog);
    expect(onCancel).not.toHaveBeenCalled();

    // Fecha com ESC
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(onCancel).toHaveBeenCalledTimes(1);

    // Confirma duplicação
    fireEvent.click(screen.getByRole('button', { name: /Sim, Duplicar/i }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });
});
