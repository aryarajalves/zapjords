import React, { useState } from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import TaskCardChecklistSection from './TaskCardChecklistSection';

vi.mock('react-hot-toast', () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

let latest = [];

function Wrapper({ initial }) {
  const [checklist, setChecklist] = useState(initial);
  const [newCheckText, setNewCheckText] = useState('');
  latest = checklist;
  return (
    <TaskCardChecklistSection
      checklist={checklist}
      setChecklist={setChecklist}
      newCheckText={newCheckText}
      setNewCheckText={setNewCheckText}
      onAddItem={vi.fn()}
    />
  );
}

describe('TaskCardChecklistSection - copiar e editar item', () => {
  beforeEach(() => {
    Object.assign(navigator, { clipboard: { writeText: vi.fn().mockResolvedValue() } });
  });

  it('copia o texto do item e mostra feedback de copiado', async () => {
    render(<Wrapper initial={[{ id: 'a', text: 'Item A', done: false }]} />);
    fireEvent.click(screen.getByLabelText('Copiar item Item A'));
    expect(navigator.clipboard.writeText).toHaveBeenCalledWith('Item A');
    await waitFor(() => expect(screen.getByTitle('Copiado!')).toBeInTheDocument());
  });

  it('edita inline: Enter salva, Shift+Enter não salva e respeita limite de 200', () => {
    render(<Wrapper initial={[{ id: 'a', text: 'Item A', done: false }]} />);
    fireEvent.click(screen.getByLabelText('Editar item Item A'));
    const ta = screen.getByTestId('checklist-edit-textarea-0');
    expect(ta).toHaveAttribute('maxLength', '200');
    expect(screen.getByTestId('checklist-item-0')).toHaveAttribute('draggable', 'false');

    fireEvent.change(ta, { target: { value: 'Linha 1\nLinha 2' } });
    fireEvent.keyDown(ta, { key: 'Enter', shiftKey: true });
    expect(screen.getByTestId('checklist-edit-textarea-0')).toBeInTheDocument();

    fireEvent.keyDown(ta, { key: 'Enter' });
    expect(screen.queryByTestId('checklist-edit-textarea-0')).toBeNull();
    expect(latest[0].text).toBe('Linha 1\nLinha 2');
  });

  it('Esc cancela a edição sem alterar o texto', () => {
    render(<Wrapper initial={[{ id: 'a', text: 'Item A', done: true }]} />);
    fireEvent.click(screen.getByLabelText('Editar item Item A'));
    const ta = screen.getByTestId('checklist-edit-textarea-0');
    fireEvent.change(ta, { target: { value: 'Outro' } });
    fireEvent.keyDown(ta, { key: 'Escape' });
    expect(screen.queryByTestId('checklist-edit-textarea-0')).toBeNull();
    expect(latest[0]).toEqual({ id: 'a', text: 'Item A', done: true });
  });
});
