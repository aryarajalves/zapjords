import React, { useState } from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import TaskCardChecklistSection from './TaskCardChecklistSection';
import TaskCardImagesSection from './TaskCardImagesSection';

vi.mock('react-hot-toast', () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

function Harness() {
  const [checklist, setChecklist] = useState([
    { id: 'c1', text: 'Ajustar botão', done: false, in_progress: false },
    { id: 'c2', text: 'Revisar print', done: false, in_progress: false },
  ]);
  const [attachments, setAttachments] = useState([
    { id: 'a1', name: 'print-1.png', url: 'https://cdn.test/print-1.png', resolved: false, checklist_item_id: null },
  ]);
  const [newCheckText, setNewCheckText] = useState('');
  const [highlightedCheckId, setHighlightedCheckId] = useState(null);

  return (
    <div>
      <TaskCardChecklistSection
        checklist={checklist}
        setChecklist={setChecklist}
        newCheckText={newCheckText}
        setNewCheckText={setNewCheckText}
        onAddItem={vi.fn()}
        attachments={attachments}
        highlightedCheckId={highlightedCheckId}
        onHoverCheckId={setHighlightedCheckId}
      />
      <TaskCardImagesSection
        attachments={attachments}
        uploadingImage={false}
        onImageFileChange={vi.fn()}
        onRemoveAttachment={vi.fn()}
        onUpdateAttachment={(idx, patch) =>
          setAttachments((prev) => prev.map((a, i) => (i === idx ? { ...a, ...patch } : a)))
        }
        checklist={checklist}
        highlightedCheckId={highlightedCheckId}
        onHoverCheckId={setHighlightedCheckId}
      />
    </div>
  );
}

describe('TaskCardChecklistSection & TaskCardImagesSection', () => {
  it('permite marcar vários itens como "Resolvendo agora" e desmarca automaticamente ao concluir', () => {
    render(<Harness />);

    fireEvent.click(screen.getByTestId('checklist-in-progress-btn-0'));
    fireEvent.click(screen.getByTestId('checklist-in-progress-btn-1'));
    expect(screen.getAllByText(/Resolvendo agora/i)).toHaveLength(2);

    // Concluir item #1 deve remover "Resolvendo agora" dele, mantendo no item #2
    const checkboxes = screen.getAllByRole('checkbox');
    fireEvent.click(checkboxes[0]);
    expect(screen.getAllByText(/Resolvendo agora/i)).toHaveLength(1);
    expect(screen.queryByTestId('checklist-in-progress-btn-0')).not.toBeInTheDocument();
  });

  it('permite marcar imagem como resolvida e vincular imagem ao checklist com destaque cruzado', () => {
    render(<Harness />);

    // Marcar imagem como resolvida
    fireEvent.click(screen.getByTestId('task-image-resolve-btn-0'));
    expect(screen.getByText(/Resolvida/i)).toBeInTheDocument();

    // Vincular imagem ao item #1 da checklist
    fireEvent.change(screen.getByTestId('task-image-link-select-0'), { target: { value: 'c1' } });
    expect(screen.getByText(/1 print vinculado/i)).toBeInTheDocument();

    // Hover na imagem destaca tanto a imagem quanto o item #1 da checklist
    fireEvent.mouseEnter(screen.getByTestId('task-image-card-0'));
    expect(screen.getByTestId('checklist-item-0').className).toContain('border-cyan-400');
    expect(screen.getByTestId('task-image-card-0').className).toContain('border-cyan-400');
  });

  it('marca o print vinculado como resolvido automaticamente se o item da checklist já estiver concluído', () => {
    function AutoResolveHarness() {
      const [checklist, setChecklist] = useState([
        { id: 'c1', text: 'Já concluído', done: true, in_progress: false },
      ]);
      const [attachments, setAttachments] = useState([
        { id: 'a1', name: 'print-auto.png', url: 'https://cdn.test/print-auto.png', resolved: false, checklist_item_id: null },
      ]);
      return (
        <TaskCardImagesSection
          attachments={attachments}
          uploadingImage={false}
          onImageFileChange={vi.fn()}
          onRemoveAttachment={vi.fn()}
          onUpdateAttachment={(idx, patch) =>
            setAttachments((prev) => prev.map((a, i) => (i === idx ? { ...a, ...patch } : a)))
          }
          checklist={checklist}
        />
      );
    }

    render(<AutoResolveHarness />);
    expect(screen.queryByText(/✅ Resolvida/i)).not.toBeInTheDocument();

    fireEvent.change(screen.getByTestId('task-image-link-select-0'), { target: { value: 'c1' } });
    expect(screen.getByText(/✅ Resolvida/i)).toBeInTheDocument();
  });
});
