import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import SendEmailNode from './SendEmailNode';

vi.mock('reactflow', () => ({
    Handle: ({ id }) => <div data-testid={`handle-${id || 'target'}`} />,
    Position: { Left: 'left', Right: 'right' },
}));

vi.mock('../../../contexts/ClientContext', () => ({
    useClient: () => ({ activeClient: { id: 14, name: 'Crassus' } }),
}));

vi.mock('../../../AuthContext', () => ({
    fetchWithAuth: vi.fn().mockResolvedValue({
        ok: true,
        json: async () => [
            { id: 101, name: 'Boas-vindas VIP', subject: 'Seu acesso chegou!' },
            { id: 102, name: 'Recuperação', subject: 'Faltou pouco!' },
        ],
    }),
}));

vi.mock('../components/NodeHeader', () => ({
    default: ({ title }) => <div data-testid="node-header">{title}</div>,
}));

vi.mock('../../../pages/Integrations/components/SearchableSelect', () => ({
    default: ({ options, value }) => (
        <select data-testid="email-template-select" value={value} readOnly>
            {options.map((opt) => (
                <option key={opt.value} value={opt.value}>
                    {opt.label}
                </option>
            ))}
        </select>
    ),
}));

describe('SendEmailNode', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('carrega templates, exibe assunto do template selecionado e mostra as 3 saídas', async () => {
        render(
            <SendEmailNode
                id="email-1"
                data={{
                    emailTemplateId: 101,
                    onChange: vi.fn(),
                    onDelete: vi.fn(),
                    onSetStart: vi.fn(),
                    onDuplicate: vi.fn(),
                }}
            />
        );

        expect(screen.getByTestId('node-header')).toHaveTextContent('Enviar E-mail');

        await waitFor(() => {
            expect(screen.getByText('Seu acesso chegou!')).toBeInTheDocument();
        });

        expect(screen.getByText('Enviado')).toBeInTheDocument();
        expect(screen.getByText('Sem e-mail')).toBeInTheDocument();
        expect(screen.getByText('Falhou')).toBeInTheDocument();
        expect(screen.getByTestId('handle-sent')).toBeInTheDocument();
        expect(screen.getByTestId('handle-no_email')).toBeInTheDocument();
        expect(screen.getByTestId('handle-fail')).toBeInTheDocument();
    });
});
