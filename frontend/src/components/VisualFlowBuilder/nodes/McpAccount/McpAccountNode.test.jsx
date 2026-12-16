import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ReactFlowProvider } from 'reactflow';
import { vi } from 'vitest';

import { CommunityAccountNode, BussolaAccountNode, filterServersForPlatform } from './index';
import { normalizeCourseAccess } from './useMcpAccountData';

const servers = [
    { id: 1, name: 'Comunidade Teste', is_active: true, cached_tools: [{ name: 'create_student' }, { name: 'list_courses' }] },
    { id: 2, name: 'MCP - App Bussola', is_active: true, cached_tools: [{ name: 'criar_usuario' }] },
];

vi.mock('../../../../AuthContext', () => ({
    fetchWithAuth: vi.fn(async (url) => {
        if (url.includes('/call-tool')) {
            return { ok: true, json: async () => ({ result: { items: [{ id: 3, title: 'Curso A' }, { id: 7, title: 'Curso B' }] } }) };
        }
        return { ok: true, json: async () => ({ items: servers }) };
    }),
}));

const baseData = (extra = {}) => ({
    onChange: vi.fn(), onDelete: vi.fn(), onDuplicate: vi.fn(), onSetStart: vi.fn(), isStart: false,
    nameField: '{{nome}}', emailField: '{{email}}', phoneField: '{{telefone}}', ...extra,
});

const renderNode = (Node, data) => render(
    <ReactFlowProvider>
        <Node id="n1" data={data} />
    </ReactFlowProvider>
);

describe('McpAccountNode', () => {
    test('converte nó antigo (courseIds + prazo único) para prazo por curso', () => {
        expect(normalizeCourseAccess({ courseIds: ['3'], accessDuration: '6_months' }))
            .toEqual([{ course_id: 3, access_duration: '6_months' }]);
    });

    test('filtra servidores pela tool de criação da plataforma', () => {
        expect(filterServersForPlatform(servers, 'comunidade').map((s) => s.id)).toEqual([1]);
        expect(filterServersForPlatform(servers, 'bussola').map((s) => s.id)).toEqual([2]);
    });

    test('Comunidade marca curso e define prazo por curso, sem campos de nome/e-mail/telefone', async () => {
        const data = baseData({ serverId: 1, courseAccess: [{ course_id: 3, access_duration: '1_year' }] });
        renderNode(CommunityAccountNode, data);

        expect(screen.getByText('Criar conta na Comunidade')).toBeInTheDocument();
        expect(screen.queryByDisplayValue('{{email}}')).not.toBeInTheDocument();
        await waitFor(() => expect(screen.getByText('Curso B')).toBeInTheDocument());
        expect(screen.queryByLabelText('Prazo de Curso B')).not.toBeInTheDocument();
        fireEvent.change(screen.getByLabelText('Prazo de Curso A'), { target: { value: '7_days' } });
        expect(data.onChange).toHaveBeenCalledWith('n1', { courseAccess: [{ course_id: 3, access_duration: '7_days' }] });
        fireEvent.click(screen.getByText('Curso B'));
        expect(data.onChange).toHaveBeenCalledWith('n1', {
            courseAccess: [{ course_id: 3, access_duration: '1_year' }, { course_id: 7, access_duration: 'lifetime' }],
        });
        expect(screen.getByText('✅ Sucesso')).toBeInTheDocument();
        expect(screen.getByText('❌ Falha')).toBeInTheDocument();
        expect(screen.getByText('🔁 Já existe')).toBeInTheDocument();
    });

    test('Bússola mostra só o servidor compatível e dias de acesso', async () => {
        const data = baseData({ serverId: '' });
        renderNode(BussolaAccountNode, data);

        await waitFor(() => expect(screen.getByRole('option', { name: 'MCP - App Bussola' })).toBeInTheDocument());
        expect(screen.queryByRole('option', { name: 'Comunidade Teste' })).not.toBeInTheDocument();
        fireEvent.change(screen.getByLabelText('Tempo de acesso'), { target: { value: '180' } });
        expect(data.onChange).toHaveBeenCalledWith('n1', { accessDays: '180' });
        expect(screen.getByText(/\{\{bussola\.senha\}\}/)).toBeInTheDocument();
    });
});
