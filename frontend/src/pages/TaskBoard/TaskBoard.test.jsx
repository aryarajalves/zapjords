import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import TaskBoard from './index';

const mockToastSuccess = vi.fn();
const mockToastError = vi.fn();

vi.mock('react-hot-toast', () => ({
  toast: {
    success: (...args) => mockToastSuccess(...args),
    error: (...args) => mockToastError(...args),
  },
}));

vi.mock('../../contexts/ClientContext', () => ({
  useClient: () => ({ activeClient: { id: 1, name: 'Cliente Teste' } }),
}));

describe('TaskBoard (Quadro de Tarefas)', () => {
  const initialBoard = {
    columns: [
      {
        id: 1,
        name: 'O que falta fazer',
        color: 'blue',
        order: 0,
        cards: [
          {
            id: 101,
            column_id: 1,
            title: 'Corrigir disparo de e-mail',
            description: 'Ajustar variáveis',
            priority: 'urgent',
            estimated_minutes: 90,
            tracked_seconds: 120,
            timer_started_at: null,
            due_date: '2020-01-01',
            assignee_id: 5,
            assignee_name: 'Aryaraj',
            labels: [{ id: 'l1', name: 'Bug', color: 'rose' }],
            checklist: [
              { id: 'c1', text: 'Reproduzir', done: true },
              { id: 'c2', text: 'Testar', done: false },
            ],
            attachments: [{ id: 'a1', name: 'Print', url: 'https://exemplo.com/print' }],
            comments_count: 2,
          },
        ],
      },
      { id: 2, name: 'Fazendo', color: 'amber', order: 1, cards: [] },
      { id: 3, name: 'Analisando Bugs', color: 'rose', order: 2, cards: [] },
      { id: 4, name: 'Feito', color: 'emerald', order: 3, cards: [] },
    ],
    team_members: [{ id: 5, name: 'Aryaraj', email: 'ary@teste.com', role: 'admin' }],
  };

  beforeEach(() => {
    vi.clearAllMocks();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => initialBoard,
    });
  });

  it('renderiza as 4 colunas padrão, soma de tempos e card com prioridade, checklist, etiqueta e prazo atrasado', async () => {
    render(<TaskBoard />);

    await waitFor(() => {
      expect(screen.getByText('O que falta fazer')).toBeInTheDocument();
    });

    expect(screen.getByText('Fazendo')).toBeInTheDocument();
    expect(screen.getByText('Analisando Bugs')).toBeInTheDocument();
    expect(screen.getByText('Feito')).toBeInTheDocument();
    expect(screen.getByText('Corrigir disparo de e-mail')).toBeInTheDocument();
    const cardEl = screen.getByTestId('task-card-101');
    expect(within(cardEl).getByText('Urgente')).toBeInTheDocument();
    expect(within(cardEl).getByText('Bug')).toBeInTheDocument();
    expect(within(cardEl).getByText('1/2')).toBeInTheDocument();
    expect(within(cardEl).getByText('50%')).toBeInTheDocument();
    expect(screen.getByTestId('task-card-progress-101')).toHaveStyle({ width: '50%' });
    expect(within(cardEl).getByText(/Atrasada/)).toBeInTheDocument();
  });

  it('permite criar uma nova coluna pelo modal + Nova Coluna', async () => {
    render(<TaskBoard />);
    await waitFor(() => expect(screen.getByText('O que falta fazer')).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /Nova Coluna/i }));
    const input = screen.getByPlaceholderText(/Em Revisão/i);
    fireEvent.change(input, { target: { value: 'Deploy Produção' } });
    fireEvent.click(screen.getByRole('button', { name: /Criar Coluna/i }));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/task-board/columns'),
        expect.objectContaining({ method: 'POST' })
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Coluna criada!');
    });
  });

  it('aciona o cronômetro Play/Pause diretamente no card', async () => {
    render(<TaskBoard />);
    await waitFor(() => expect(screen.getByTestId('timer-toggle-101')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('timer-toggle-101'));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/task-board/cards/101/timer'),
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ action: 'start' }),
        })
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Cronômetro iniciado!');
    });
  });

  it('exibe popup de confirmação centralizado ao excluir uma coluna e executa DELETE ao confirmar', async () => {
    render(<TaskBoard />);
    await waitFor(() => expect(screen.getByLabelText('Excluir coluna Fazendo')).toBeInTheDocument());

    fireEvent.click(screen.getByLabelText('Excluir coluna Fazendo'));
    expect(screen.getByText(/Excluir Coluna/i)).toBeInTheDocument();
    expect(screen.getByText(/Tem certeza que deseja excluir a coluna "Fazendo"/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /^Excluir$/i }));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/task-board/columns/2'),
        expect.objectContaining({ method: 'DELETE' })
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Coluna excluída!');
    });
  });

  it('permite mover o quadro na horizontal segurando o botão esquerdo do mouse', async () => {
    render(<TaskBoard />);
    const container = await screen.findByTestId('task-board-scroll-container');
    container.scrollLeft = 50;

    fireEvent.mouseDown(container, { button: 0, clientX: 300 });
    fireEvent.mouseMove(container, { clientX: 200 });
    fireEvent.mouseUp(container);

    expect(container.scrollLeft).toBe(150);
  });

  it('permite fazer upload de imagem do computador no modal de tarefa e envia apenas id, name e url ao salvar', async () => {
    const createObjectURLMock = vi.fn(() => 'blob:local-preview-1');
    const revokeObjectURLMock = vi.fn();
    global.URL.createObjectURL = createObjectURLMock;
    global.URL.revokeObjectURL = revokeObjectURLMock;

    global.fetch = vi.fn((url, options) => {
      if (String(url).includes('/upload') && options?.method === 'POST') {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            url: '/static/uploads/print-123.png',
            filename: 'uuid-123.png',
            original_filename: 'print.png',
          }),
        });
      }
      if (String(url).includes('/task-board/cards') && options?.method === 'POST') {
        return Promise.resolve({ ok: true, json: async () => ({ id: 999 }) });
      }
      return Promise.resolve({ ok: true, json: async () => initialBoard });
    });

    render(<TaskBoard />);
    await waitFor(() => expect(screen.getByText('O que falta fazer')).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /Nova Tarefa/i }));
    const fileInput = screen.getByTestId('task-image-upload-input');
    const file = new File(['png-bytes'], 'print.png', { type: 'image/png' });

    fireEvent.change(fileInput, { target: { files: [file] } });

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/upload'),
        expect.objectContaining({ method: 'POST' })
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Imagem anexada!');
      const img = screen.getByAltText('print.png');
      expect(img).toHaveAttribute('src', 'blob:local-preview-1');
    });

    fireEvent.change(screen.getByPlaceholderText('O que precisa ser feito?'), {
      target: { value: 'Tarefa com print' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Criar Tarefa/i }));

    await waitFor(() => {
      const saveCall = global.fetch.mock.calls.find(
        ([u, opts]) => String(u).includes('/task-board/cards') && opts?.method === 'POST'
      );
      expect(saveCall).toBeTruthy();
      const parsed = JSON.parse(saveCall[1].body);
      expect(parsed.attachments).toHaveLength(1);
      expect(parsed.attachments[0]).not.toHaveProperty('previewUrl');
      expect(parsed.attachments[0].url).toBe('/static/uploads/print-123.png');
    });
  });
});
