import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, createEvent, waitFor, within } from '@testing-library/react';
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

  it('permite reordenar tarefas na mesma coluna via drag and drop e chama /move com a nova posição', async () => {
    const mockBoard = {
      columns: [
        {
          id: 1,
          name: 'O que falta fazer',
          color: 'blue',
          order: 0,
          cards: [
            {
              id: 201,
              column_id: 1,
              title: 'Primeira tarefa',
              priority: 'medium',
              estimated_minutes: 0,
              tracked_seconds: 0,
              labels: [],
              checklist: [],
              attachments: [],
              comments_count: 0,
            },
            {
              id: 202,
              column_id: 1,
              title: 'Segunda tarefa',
              priority: 'high',
              estimated_minutes: 0,
              tracked_seconds: 0,
              labels: [],
              checklist: [],
              attachments: [],
              comments_count: 0,
            },
          ],
        },
      ],
      team_members: [],
      tools: [],
    };

    global.fetch = vi.fn(async (url, opts) => {
      if (String(url).includes('/cards/202/move') && opts?.method === 'POST') {
        return { ok: true, json: async () => ({ id: 202, column_id: 1, position: 0 }) };
      }
      return { ok: true, json: async () => mockBoard };
    });

    render(<TaskBoard />);
    const card1 = await screen.findByTestId('task-card-201');
    const card2 = screen.getByTestId('task-card-202');

    // Simular getBoundingClientRect para soltar na metade superior do card1 ('before')
    card1.getBoundingClientRect = () => ({ top: 100, height: 100, bottom: 200, left: 0, right: 300, width: 300 });

    fireEvent.dragStart(card2);
    const dragOverCardEvt = createEvent.dragOver(card1);
    Object.defineProperty(dragOverCardEvt, 'clientY', { value: 110 });
    fireEvent(card1, dragOverCardEvt);
    expect(screen.getByTestId('task-card-drop-before-201')).toBeInTheDocument();
    fireEvent.drop(card1);

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/task-board/cards/202/move'),
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ target_column_id: 1, target_position: 0 }),
        })
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Ordem da tarefa atualizada!');
    });
  });

  it('permite reordenar itens do checklist via drag and drop e usa textarea multilinha com quebra automática', async () => {
    const mockBoard = {
      columns: [
        {
          id: 1,
          name: 'O que falta fazer',
          color: 'blue',
          order: 0,
          cards: [
            {
              id: 301,
              column_id: 1,
              title: 'Card checklist',
              priority: 'medium',
              estimated_minutes: 0,
              tracked_seconds: 0,
              labels: [],
              checklist: [
                { id: 'c1', text: 'Item A', done: false },
                { id: 'c2', text: 'Item B', done: false },
                { id: 'c3', text: 'Item C', done: true },
              ],
              attachments: [],
              comments_count: 0,
            },
          ],
        },
      ],
      team_members: [],
      tools: [],
    };

    global.fetch = vi.fn(async (url, opts) => {
      if (String(url).includes('/comments')) {
        return { ok: true, json: async () => ({ items: [] }) };
      }
      if (String(url).includes('/cards/301') && opts?.method === 'PUT') {
        return { ok: true, json: async () => ({ id: 301 }) };
      }
      return { ok: true, json: async () => mockBoard };
    });

    render(<TaskBoard />);
    fireEvent.click(await screen.findByText('Card checklist'));

    // Validar que o campo de novo checklist é um textarea com quebra de linha automática e contador de limite
    const textarea = await screen.findByTestId('checklist-new-textarea');
    expect(textarea.tagName).toBe('TEXTAREA');
    expect(textarea.className).toContain('whitespace-pre-wrap');
    expect(textarea.className).toContain('break-words');
    expect(screen.getByTestId('checklist-char-counter')).toHaveTextContent('0/200 caracteres');

    // Shift+Enter não adiciona item e atualiza contador
    fireEvent.change(textarea, { target: { value: 'Texto longo linha 1' } });
    expect(screen.getByTestId('checklist-char-counter')).toHaveTextContent('19/200 caracteres');
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: true });
    expect(textarea.value).toBe('Texto longo linha 1');

    // Reordenar: arrastar Item C (idx 2) para antes do Item A (idx 0)
    const item0 = screen.getByTestId('checklist-item-0');
    const item2 = screen.getByTestId('checklist-item-2');
    item0.getBoundingClientRect = () => ({ top: 100, height: 40, bottom: 140, left: 0, right: 400, width: 400 });

    fireEvent.dragStart(item2);
    const dragOverCheckEvt = createEvent.dragOver(item0);
    Object.defineProperty(dragOverCheckEvt, 'clientY', { value: 105 });
    fireEvent(item0, dragOverCheckEvt);
    expect(screen.getByTestId('checklist-drop-before-0')).toBeInTheDocument();
    fireEvent.drop(item0);

    // Salvar e verificar a ordem enviada no PUT
    fireEvent.click(screen.getByRole('button', { name: /Salvar Alterações/i }));

    await waitFor(() => {
      const putCall = global.fetch.mock.calls.find(
        ([u, opts]) => String(u).includes('/task-board/cards/301') && opts?.method === 'PUT'
      );
      expect(putCall).toBeTruthy();
      const body = JSON.parse(putCall[1].body);
      expect(body.checklist.map((i) => i.text)).toEqual(['Item C', 'Item A', 'Item B']);
    });
  });

  it('exibe toast informando pausa automática do cronômetro ao mover tarefa cronometrada para Feito', async () => {
    const mockBoard = {
      columns: [
        {
          id: 2,
          name: 'Fazendo',
          color: 'amber',
          order: 1,
          cards: [
            {
              id: 401,
              column_id: 2,
              title: 'Tarefa em andamento',
              priority: 'medium',
              estimated_minutes: 30,
              tracked_seconds: 120,
              timer_started_at: new Date().toISOString(),
              labels: [],
              checklist: [],
              attachments: [],
              comments_count: 0,
            },
          ],
        },
        { id: 4, name: 'Feito', color: 'emerald', order: 3, cards: [] },
      ],
      team_members: [],
      tools: [],
    };

    global.fetch = vi.fn(async (url, opts) => {
      if (String(url).includes('/cards/401/move') && opts?.method === 'POST') {
        return {
          ok: true,
          json: async () => ({
            id: 401,
            column_id: 4,
            timer_started_at: null,
            timer_auto_paused: true,
          }),
        };
      }
      return { ok: true, json: async () => mockBoard };
    });

    render(<TaskBoard />);
    const card = await screen.findByTestId('task-card-401');
    const doneColumn = screen.getByTestId('task-column-4');

    fireEvent.dragStart(card);
    fireEvent.dragOver(doneColumn);
    fireEvent.drop(doneColumn);

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/task-board/cards/401/move'),
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ target_column_id: 4, target_position: 0 }),
        })
      );
      expect(mockToastSuccess).toHaveBeenCalledWith('Tarefa movida e cronômetro pausado!');
    });
  });
});
