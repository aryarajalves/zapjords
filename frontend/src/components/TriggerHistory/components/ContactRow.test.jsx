import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import ContactRow from './ContactRow';

describe('ContactRow - Selo de tentativas e status retrying', () => {
    it('exibe selo discreto de tentativas mesmo após contato entregue', () => {
        render(
            <ContactRow
                contact={{
                    phone_number: '5511999990001',
                    status: 'delivered',
                    retry_count: 2,
                    max_retries: 3,
                    timestamp: '2026-12-03T12:00:00Z'
                }}
                isSelected={false}
                onToggleSelect={vi.fn()}
                isTemplate={true}
                onExplainError={vi.fn()}
            />
        );

        const badge = screen.getByTestId('contact-retry-badge');
        expect(badge).toBeInTheDocument();
        expect(badge).toHaveTextContent('2/3 tentativas');
    });

    it('exibe ícone de retentativa quando status é retrying', () => {
        render(
            <ContactRow
                contact={{
                    phone_number: '5511999990002',
                    status: 'retrying',
                    retry_count: 1,
                    max_retries: 3,
                    failure_reason: '(#131000) Algo deu errado (Tentativa 1/3 agendada em 3 min)',
                    timestamp: '2026-12-03T12:00:00Z'
                }}
                isSelected={false}
                onToggleSelect={vi.fn()}
                isTemplate={true}
                onExplainError={vi.fn()}
            />
        );

        expect(screen.getByTitle('Aguardando retentativa automática (fila 3 min)')).toBeInTheDocument();
        expect(screen.getByTestId('contact-retry-badge')).toHaveTextContent('1/3 tentativa');
    });
});
