import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import McpActionsSection from './McpActionsSection';
import { fetchWithAuth } from '../../../../AuthContext';

vi.mock('../../../../AuthContext', () => ({
  fetchWithAuth: vi.fn(),
}));

vi.mock('../../../../contexts/ClientContext', () => ({
  useClient: () => ({ activeClient: { id: 1 } }),
}));

describe('McpActionsSection', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    fetchWithAuth.mockImplementation(async (url) => {
      if (String(url).includes('/mcp-presets')) {
        return {
          ok: true,
          json: async () => ({
            items: [
              {
                id: 7,
                name: 'Combo Bússola + Comunidade',
                mcp_actions: [
                  {
                    enabled: true,
                    server_id: 10,
                    tool_name: 'create_student',
                    output_prefix: 'create_student',
                    arguments: { email: '{{email}}' },
                  },
                ],
              },
            ],
          }),
        };
      }
      if (String(url).includes('/call-tool')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            result: {
              courses: [
                { id: 10, title: 'Bússola Astrológica' },
                { id: 20, title: 'O Timing da Lua' },
              ],
            },
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({
          items: [
            {
              id: 10,
              name: 'Área de Membros',
              cached_tools: [
                {
                  name: 'list_courses',
                  description: 'Lista cursos',
                  inputSchema: { type: 'object', properties: {} },
                },
                {
                  name: 'create_student',
                  description: 'Cria usuário com senha',
                  inputSchema: {
                    type: 'object',
                    required: ['email'],
                    properties: {
                      email: { type: 'string' },
                      name: { type: 'string' },
                      password: { anyOf: [{ type: 'string' }, { type: 'null' }] },
                      course_ids: { anyOf: [{ type: 'array' }, { type: 'null' }] },
                      course_access: { anyOf: [{ type: 'array' }, { type: 'null' }] },
                      ai_tutor_active: { anyOf: [{ type: 'boolean' }, { type: 'null' }] },
                      ai_tutor_duration: { anyOf: [{ type: 'string' }, { type: 'null' }] },
                    },
                  },
                },
              ],
            },
          ],
        }),
      };
    });
  });

  it('exibe labels PT-BR com tooltip, insere variável pelo botão { } e seleciona múltiplos cursos com duração', async () => {
    const updateMapping = vi.fn();
    const { rerender } = render(
      <McpActionsSection
        mapping={{
          mcp_actions: [
            {
              enabled: true,
              server_id: 10,
              tool_name: 'list_courses',
              output_prefix: 'list_courses',
              arguments: {},
            },
          ],
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    await waitFor(() =>
      expect(fetchWithAuth).toHaveBeenCalledWith(expect.stringContaining('/mcp-servers?page=1&limit=100'))
    );

    const toolTrigger = screen.getByLabelText('Ferramenta da ação 1');
    fireEvent.click(toolTrigger);
    fireEvent.click(screen.getByText('Criar Aluno (create_student)'));
    expect(updateMapping).toHaveBeenCalledWith(0, 'mcp_actions', [
      expect.objectContaining({
        tool_name: 'create_student',
        output_prefix: 'create_student',
      }),
    ]);

    rerender(
      <McpActionsSection
        mapping={{
          mcp_actions: [
            {
              enabled: true,
              server_id: 10,
              tool_name: 'create_student',
              output_prefix: 'comunidade',
              arguments: {},
            },
          ],
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    expect(await screen.findByText('E-mail de acesso')).toBeInTheDocument();
    expect(screen.getByText('Nome do aluno')).toBeInTheDocument();

    // Botão { } insere variável {{name}} no campo Nome do aluno (aba Dados Básicos)
    fireEvent.click(screen.getByLabelText('Inserir variável em Nome do aluno'));
    const varMenu = screen.getByRole('menu');
    expect(varMenu.parentElement).toBe(document.body);
    expect(varMenu.style.position).toBe('fixed');
    expect(varMenu.style.zIndex).toBe('99999');
    fireEvent.click(screen.getByText('Nome completo'));
    expect(updateMapping).toHaveBeenLastCalledWith(0, 'mcp_actions', [
      expect.objectContaining({
        arguments: { name: '{{name}}' },
      }),
    ]);

    // Clicar novamente em outra variável deve limpar e substituir pela nova (sem concatenar)
    fireEvent.click(screen.getByLabelText('Inserir variável em Nome do aluno'));
    fireEvent.click(screen.getByText('Primeiro nome'));
    expect(updateMapping).toHaveBeenLastCalledWith(0, 'mcp_actions', [
      expect.objectContaining({
        arguments: { name: '{{first_name}}' },
      }),
    ]);

    // Troca para a sub-aba IA & Limites
    fireEvent.click(screen.getByRole('tab', { name: /IA & Limites/ }));
    expect(screen.getByText('Ativar Tutor de IA')).toBeInTheDocument();

    // Tooltip controlado por hover
    const helpIcon = screen.getByLabelText('Ajuda sobre Ativar Tutor de IA');
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    fireEvent.mouseEnter(helpIcon.parentElement);
    expect(screen.getByRole('tooltip')).toHaveTextContent('Tutor de IA');
    fireEvent.mouseLeave(helpIcon.parentElement);
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();

    // Seleciona duração do Tutor de IA no dropdown
    const tutorDurationSelect = screen.getByLabelText('Duração do Tutor de IA');
    fireEvent.change(tutorDurationSelect, { target: { value: '1_year' } });
    expect(updateMapping).toHaveBeenLastCalledWith(0, 'mcp_actions', [
      expect.objectContaining({
        arguments: { ai_tutor_duration: '1_year' },
      }),
    ]);

    // Troca para a sub-aba Acesso & Cursos
    fireEvent.click(screen.getByRole('tab', { name: /Acesso & Cursos/ }));

    // Seletor de cursos carregou Bússola Astrológica e O Timing da Lua via list_courses
    await waitFor(() =>
      expect(fetchWithAuth).toHaveBeenCalledWith(
        expect.stringContaining('/mcp-servers/10/call-tool'),
        expect.objectContaining({ method: 'POST' })
      )
    );
    expect(await screen.findByText('2 disponíveis')).toBeInTheDocument();

    // Adiciona curso e verifica sincronização de course_access + course_ids
    fireEvent.click(screen.getByRole('button', { name: 'Adicionar Curso' }));
    expect(updateMapping).toHaveBeenLastCalledWith(0, 'mcp_actions', [
      expect.objectContaining({
        arguments: {
          course_access: [{ course_id: 10, access_duration: 'lifetime' }],
          course_ids: [10],
        },
      }),
    ]);
  });

  it('permite marcar na Ação #2 para reutilizar a mesma senha gerada na Ação #1', async () => {
    const updateMapping = vi.fn();
    render(
      <McpActionsSection
        mapping={{
          mcp_actions: [
            {
              enabled: true,
              server_id: 10,
              tool_name: 'create_student',
              output_prefix: 'comunidade',
              arguments: {},
            },
            {
              enabled: true,
              server_id: 10,
              tool_name: 'create_student',
              output_prefix: 'bussola',
              arguments: {},
            },
          ],
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    const tabs = await screen.findAllByRole('tab');
    expect(tabs).toHaveLength(2);
    expect(tabs[0]).toHaveTextContent('#1');
    expect(tabs[1]).toHaveTextContent('#2');

    fireEvent.click(screen.getByRole('tab', { name: /#2/ }));

    const checkbox = await screen.findByLabelText('Usar a mesma senha gerada na Ação #1 (comunidade)');
    fireEvent.click(checkbox);

    expect(updateMapping).toHaveBeenLastCalledWith(0, 'mcp_actions', [
      expect.objectContaining({ output_prefix: 'comunidade' }),
      expect.objectContaining({
        output_prefix: 'bussola',
        arguments: { password: '{{comunidade.password}}' },
      }),
    ]);
  });

  it('permite recolher e expandir uma ação MCP para organização visual', async () => {
    const updateMapping = vi.fn();
    render(
      <McpActionsSection
        mapping={{
          mcp_actions: [
            {
              enabled: true,
              server_id: 10,
              tool_name: 'create_student',
              output_prefix: 'comunidade',
              arguments: {},
            },
          ],
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    expect(await screen.findByText('E-mail de acesso')).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText('Recolher ação MCP 1'));

    expect(screen.queryByText('E-mail de acesso')).not.toBeInTheDocument();
    expect(screen.getByText(/Área de Membros • Criar Aluno/)).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText('Expandir ação MCP 1'));

    expect(screen.getByText('E-mail de acesso')).toBeInTheDocument();
  });

  it('permite aplicar um preset salvo com 1 clique no gatilho', async () => {
    const updateMapping = vi.fn();
    const { rerender } = render(
      <McpActionsSection
        mapping={{ mcp_actions: [] }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    const presetSelect = await screen.findByLabelText('Aplicar preset MCP salvo');
    expect(screen.getByText('Combo Bússola + Comunidade')).toBeInTheDocument();

    fireEvent.change(presetSelect, { target: { value: '7' } });

    const firstActions = [
      expect.objectContaining({
        server_id: 10,
        tool_name: 'create_student',
        output_prefix: 'create_student',
      }),
    ];
    expect(updateMapping).toHaveBeenCalledWith(0, 'mcp_actions', firstActions);

    // Ao aplicar um segundo preset com uma ação já existente, deve acumular (não sobrescrever)
    rerender(
      <McpActionsSection
        mapping={{
          mcp_actions: [
            { enabled: true, server_id: 20, tool_name: 'criar_usuario', output_prefix: 'bussola', arguments: {} },
          ],
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );
    fireEvent.change(presetSelect, { target: { value: '7' } });
    expect(updateMapping).toHaveBeenLastCalledWith(0, 'mcp_actions', [
      expect.objectContaining({ server_id: 20, tool_name: 'criar_usuario', output_prefix: 'bussola' }),
      expect.objectContaining({ server_id: 10, tool_name: 'create_student', output_prefix: 'create_student' }),
    ]);
  });

  it('traduz valores de enum como role para português mantendo o valor técnico original', async () => {
    fetchWithAuth.mockImplementationOnce(async () => ({
      ok: true,
      json: async () => ({
        items: [
          {
            id: 20,
            name: 'MCP - App Bússola',
            cached_tools: [
              {
                name: 'criar_usuario',
                description: 'Cria usuário',
                inputSchema: {
                  type: 'object',
                  required: ['name', 'email'],
                  properties: {
                    name: { type: 'string' },
                    email: { type: 'string' },
                    role: { type: 'string', enum: ['client', 'internal_client', 'admin'] },
                  },
                },
              },
            ],
          },
        ],
      }),
    }));

    const updateMapping = vi.fn();
    render(
      <McpActionsSection
        mapping={{
          mcp_actions: [
            {
              enabled: true,
              server_id: 20,
              tool_name: 'criar_usuario',
              output_prefix: 'criar_usuario',
              arguments: {},
            },
          ],
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    const roleSelect = await screen.findByLabelText('Papel / Permissão');
    expect(screen.getByRole('option', { name: 'Cliente / Aluno (client)' })).toHaveValue('client');
    expect(screen.getByRole('option', { name: 'Cliente Interno / Equipe (internal_client)' })).toHaveValue('internal_client');
    expect(screen.getByRole('option', { name: 'Administrador (admin)' })).toHaveValue('admin');

    fireEvent.change(roleSelect, { target: { value: 'client' } });
    expect(updateMapping).toHaveBeenCalledWith(0, 'mcp_actions', [
      expect.objectContaining({
        arguments: { role: 'client' },
      }),
    ]);
  });

  it('filtra ferramentas MCP ao digitar no combobox e exibe E-mail do aluno em Dados Básicos', async () => {
    fetchWithAuth.mockImplementation(async (url) => {
      if (String(url).includes('/mcp-presets')) {
        return { ok: true, json: async () => ({ items: [] }) };
      }
      return {
        ok: true,
        json: async () => ({
          items: [
            {
              id: 10,
              name: 'MCP - Comunidade',
              cached_tools: [
                { name: 'list_courses', description: 'Lista cursos', inputSchema: { type: 'object', properties: {} } },
                {
                  name: 'grant_student_courses',
                  description: 'Adiciona cursos para aluno existente',
                  inputSchema: {
                    type: 'object',
                    required: ['course_access'],
                    properties: {
                      student_id: { anyOf: [{ type: 'integer' }, { type: 'null' }] },
                      student_email: { anyOf: [{ type: 'string' }, { type: 'null' }] },
                      course_access: { type: 'array' },
                    },
                  },
                },
              ],
            },
          ],
        }),
      };
    });

    const updateMapping = vi.fn();
    const { rerender } = render(
      <McpActionsSection
        mapping={{
          mcp_actions: [
            {
              enabled: true,
              server_id: 10,
              tool_name: 'list_courses',
              output_prefix: 'list_courses',
              arguments: {},
            },
          ],
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    await waitFor(() => expect(screen.getByText('Listar Cursos (list_courses)')).toBeInTheDocument());

    fireEvent.click(screen.getByLabelText('Ferramenta da ação 1'));
    const searchInput = screen.getByPlaceholderText('Digite para filtrar ferramentas...');
    fireEvent.change(searchInput, { target: { value: 'liberar' } });

    expect(screen.getAllByText('Listar Cursos (list_courses)')).toHaveLength(1);
    fireEvent.click(screen.getByText('Liberar Cursos ao Aluno (grant_student_courses)'));

    expect(updateMapping).toHaveBeenCalledWith(0, 'mcp_actions', [
      expect.objectContaining({
        tool_name: 'grant_student_courses',
        output_prefix: 'grant_student_courses',
      }),
    ]);

    rerender(
      <McpActionsSection
        mapping={{
          mcp_actions: [
            {
              enabled: true,
              server_id: 10,
              tool_name: 'grant_student_courses',
              output_prefix: 'grant_student_courses',
              arguments: {},
            },
          ],
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    expect(await screen.findByText('E-mail do aluno')).toBeInTheDocument();
    expect(screen.getByText('ID do aluno (opcional se usar e-mail)')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('Deixe vazio se informar o e-mail do aluno')).toBeInTheDocument();
  });

  it('ativa fallback de conta existente e exibe seção de template alternativo do WhatsApp', async () => {
    fetchWithAuth.mockImplementation(async (url) => {
      if (String(url).includes('/mcp-presets')) {
        return { ok: true, json: async () => ({ items: [] }) };
      }
      return {
        ok: true,
        json: async () => ({
          items: [
            {
              id: 10,
              name: 'MCP - Comunidade',
              cached_tools: [
                {
                  name: 'create_student',
                  description: 'Cria aluno',
                  inputSchema: {
                    type: 'object',
                    required: ['email'],
                    properties: { email: { type: 'string' } },
                  },
                },
                {
                  name: 'grant_course_access',
                  description: 'Libera curso para aluno existente',
                  inputSchema: {
                    type: 'object',
                    required: ['email'],
                    properties: {
                      email: { type: 'string' },
                      course_id: { type: 'integer' },
                    },
                  },
                },
              ],
            },
          ],
        }),
      };
    });

    const updateMapping = vi.fn();
    const mockTemplates = [
      {
        id: 501,
        name: 'curso_liberado_conta_existente',
        category: 'UTILITY',
        components: [
          { type: 'HEADER', format: 'IMAGE' },
          { type: 'BODY', text: 'Olá {{1}}, novo curso liberado para {{2}}!' },
          { type: 'BUTTONS', buttons: [{ type: 'QUICK_REPLY', text: 'Acessar Agora' }] },
        ],
      },
    ];
    const mockFunnels = [{ id: 88, name: 'Funil Boas Vindas Curso' }];

    const { rerender } = render(
      <McpActionsSection
        mapping={{
          mcp_actions: [
            {
              enabled: true,
              server_id: 10,
              tool_name: 'create_student',
              output_prefix: 'comunidade',
              arguments: { email: '{{email}}' },
            },
          ],
        }}
        mIndex={0}
        updateMapping={updateMapping}
        templates={mockTemplates}
        funnels={mockFunnels}
      />
    );

    await waitFor(() =>
      expect(fetchWithAuth).toHaveBeenCalledWith(expect.stringContaining('/mcp-servers?page=1&limit=100'))
    );

    const fbCheckbox = screen.getByLabelText('Ativar fallback de conta existente na ação 1');
    fireEvent.click(fbCheckbox);

    expect(updateMapping).toHaveBeenCalledWith(0, 'mcp_actions', [
      expect.objectContaining({
        on_already_exists: expect.objectContaining({
          enabled: true,
          tool_name: 'grant_course_access',
          arguments: expect.objectContaining({ email: '{{email}}' }),
        }),
      }),
    ]);

    rerender(
      <McpActionsSection
        mapping={{
          mcp_actions: [
            {
              enabled: true,
              server_id: 10,
              tool_name: 'create_student',
              output_prefix: 'comunidade',
              arguments: { email: '{{email}}' },
              on_already_exists: {
                enabled: true,
                tool_name: 'grant_course_access',
                arguments: { email: '{{email}}' },
              },
            },
          ],
          mcp_fallback_template_id: 501,
          mcp_fallback_template_name: 'curso_liberado_conta_existente',
          mcp_fallback_variables_mapping: [],
          mcp_fallback_button_actions: {},
        }}
        mIndex={0}
        updateMapping={updateMapping}
        templates={mockTemplates}
        funnels={mockFunnels}
      />
    );

    expect(screen.getByText(/Template Alternativo do WhatsApp \(Conta já Existente\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Variáveis do Template Alternativo \(2\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Funil \/ Ação dos Botões do Template Alternativo/i)).toBeInTheDocument();
    expect(document.getElementById('media-header-uploader')).toBeInTheDocument();

    // Abre o dropdown do template alternativo e valida os badges de categoria/mídia/variáveis/botões
    fireEvent.click(screen.getByText('curso_liberado_conta_existente'));
    expect(screen.getByText('Utilidade')).toBeInTheDocument();
    expect(screen.getByText('Img')).toBeInTheDocument();
  });
});
