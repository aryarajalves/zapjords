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

  it('filtra por pessoa pelas abas rápidas e por ferramenta no cabeçalho', async () => {
    const mockBoard = {
      columns: [{ id: 1, name: 'O que falta fazer', color: 'blue', order: 0, cards: [] }],
      team_members: [
        { id: 10, name: 'Rodolfo Silva', email: 'rodolfo@test.com', role: 'operator' },
        { id: 11, name: 'Pedro Souza', email: 'pedro@test.com', role: 'operator' },
      ],
      tools: [{ id: 5, name: 'Zapier', color: 'amber' }],
    };

    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => mockBoard,
    });

    render(<TaskBoard />);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Rodolfo Silva' })).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: 'Rodolfo Silva' }));
    await waitFor(() => {
      const hasAssigneeParam = global.fetch.mock.calls.some(([u]) =>
        String(u).includes('assignee_id=10')
      );
      expect(hasAssigneeParam).toBe(true);
    });

    fireEvent.change(screen.getByLabelText('Filtrar por ferramenta'), { target: { value: '5' } });
    await waitFor(() => {
      const hasToolParam = global.fetch.mock.calls.some(([u]) =>
        String(u).includes('tool_id=5')
      );
      expect(hasToolParam).toBe(true);
    });
  });

  it('adiciona item no checklist ao pressionar Enter sem salvar ou fechar o modal e aceita Ctrl+V de imagem', async () => {
    const mockBoard = {
      columns: [{ id: 1, name: 'O que falta fazer', color: 'blue', order: 0, cards: [] }],
      team_members: [],
      tools: [{ id: 5, name: 'ManyChat', color: 'indigo' }],
    };

    global.fetch = vi.fn(async (url) => {
      if (String(url).includes('/upload')) {
        return {
          ok: true,
          json: async () => ({ url: '/static/uploads/print-paste.png', original_filename: 'print-paste.png' }),
        };
      }
      return { ok: true, json: async () => mockBoard };
    });

    render(<TaskBoard />);
    await waitFor(() => expect(screen.getByText('Nova Tarefa')).toBeInTheDocument());

    fireEvent.click(screen.getByText('Nova Tarefa'));
    const checkInput = screen.getByPlaceholderText('Adicionar item ao checklist...');
    fireEvent.change(checkInput, { target: { value: 'Testar webhook' } });
    fireEvent.keyDown(checkInput, { key: 'Enter', code: 'Enter' });

    expect(screen.getByText('Testar webhook')).toBeInTheDocument();
    expect(checkInput.value).toBe('');
    const postCardCalls = global.fetch.mock.calls.filter(
      ([u, opts]) => String(u).includes('/task-board/cards') && opts?.method === 'POST'
    );
    expect(postCardCalls).toHaveLength(0);

    // Simular Ctrl+V de imagem
    const pastedFile = new File(['png-bytes'], 'image.png', { type: 'image/png' });
    const pasteEvent = new Event('paste', { bubbles: true, cancelable: true });
    Object.defineProperty(pasteEvent, 'clipboardData', {
      value: {
        items: [{ type: 'image/png', getAsFile: () => pastedFile }],
        files: [pastedFile],
      },
    });
    window.dispatchEvent(pasteEvent);

    await waitFor(() => {
      expect(screen.getByText('print-paste.png')).toBeInTheDocument();
    });

    // Clicar em remover imagem deve abrir popup de confirmação
    fireEvent.click(screen.getByLabelText('Remover imagem print-paste.png'));
    expect(screen.getByText('Remover Imagem')).toBeInTheDocument();

    // Cancelar mantém a imagem
    const removeDialog = screen.getByText('Remover Imagem').parentElement;
    const cancelBtn = Array.from(removeDialog.querySelectorAll('button')).find((b) => b.textContent === 'Cancelar');
    fireEvent.click(cancelBtn);
    expect(screen.getByText('print-paste.png')).toBeInTheDocument();

    // Confirmar remove a imagem
    fireEvent.click(screen.getByLabelText('Remover imagem print-paste.png'));
    fireEvent.click(screen.getByRole('button', { name: 'Remover imagem' }));
    expect(screen.queryByText('print-paste.png')).not.toBeInTheDocument();
  });

  it('exibe data e horário de Brasília nos comentários e exige confirmação para excluir comentário', async () => {
    const mockBoard = {
      columns: [
        {
          id: 1,
          name: 'O que falta fazer',
          color: 'blue',
          order: 0,
          cards: [
            {
              id: 50,
              column_id: 1,
              title: 'Card com comentário',
              priority: 'medium',
              estimated_minutes: 0,
              tracked_seconds: 0,
              live_tracked_seconds: 0,
              labels: [],
              checklist: [],
              attachments: [],
              comments_count: 1,
            },
          ],
        },
      ],
      team_members: [],
      tools: [],
    };

    const mockComments = {
      items: [
        {
          id: 77,
          card_id: 50,
          author_name: 'Super Admin',
          content: 'Comentário de teste',
          created_at: '2026-12-10T23:30:00Z',
        },
      ],
    };

    global.fetch = vi.fn(async (url, opts) => {
      if (String(url).includes('/comments/77') && opts?.method === 'DELETE') {
        return { ok: true, json: async () => ({ status: 'deleted', id: 77 }) };
      }
      if (String(url).includes('/comments')) {
        return { ok: true, json: async () => mockComments };
      }
      return { ok: true, json: async () => mockBoard };
    });

    render(<TaskBoard />);
    await waitFor(() => expect(screen.getByText('Card com comentário')).toBeInTheDocument());

    fireEvent.click(screen.getByText('Card com comentário'));
    await waitFor(() => expect(screen.getByText('Comentário de teste')).toBeInTheDocument());

    // 23:30 UTC -> 20:30 no horário de Brasília (UTC-3)
    expect(screen.getByText(/10\/12\/2026.*20:30.*Brasília/)).toBeInTheDocument();

    // Clicar em excluir comentário abre popup de confirmação
    fireEvent.click(screen.getByLabelText('Excluir comentário de Super Admin'));
    expect(screen.getByText('Excluir Comentário')).toBeInTheDocument();

    // Cancelar mantém o comentário
    const delDialog = screen.getByText('Excluir Comentário').parentElement;
    const cancelBtn = Array.from(delDialog.querySelectorAll('button')).find((b) => b.textContent === 'Cancelar');
    fireEvent.click(cancelBtn);
    expect(screen.getByText('Comentário de teste')).toBeInTheDocument();

    // Confirmar chama DELETE e remove o comentário
    fireEvent.click(screen.getByLabelText('Excluir comentário de Super Admin'));
    fireEvent.click(screen.getByRole('button', { name: 'Excluir comentário' }));
    await waitFor(() => {
      expect(screen.queryByText('Comentário de teste')).not.toBeInTheDocument();
    });
  });
});
