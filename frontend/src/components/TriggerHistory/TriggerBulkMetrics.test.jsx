import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import TriggerBulkMetrics from './components/TriggerBulkMetrics';

describe('TriggerBulkMetrics - Botão Restam', () => {
    it('renderiza o botão "Restam 11" e dispara handleViewContacts com "remaining" ao clicar', () => {
        const handleViewContacts = vi.fn();
        const trigger = {
            id: 101,
            is_bulk: true,
            total_contacts: 20,
            total_sent: 9,
            total_failed: 0,
            total_delivered: 5,
            total_read: 2,
            total_interactions: 1,
            total_blocked: 0,
            total_skipped: 0
        };

        render(
            <TriggerBulkMetrics
                trigger={trigger}
                triggerWithActions={trigger}
                handleViewContacts={handleViewContacts}
            />
        );

        // Deve encontrar o botão com "Restam 11"
        const remainingBtn = screen.getByRole('button', { name: /restam 11/i });
        expect(remainingBtn).toBeInTheDocument();
        expect(remainingBtn).toHaveAttribute('title', 'Ver Contatos Restantes');

        // Clicar no botão
        fireEvent.click(remainingBtn);

        // Deve ter chamado handleViewContacts com o trigger e o filtro 'remaining'
        expect(handleViewContacts).toHaveBeenCalledTimes(1);
        expect(handleViewContacts).toHaveBeenCalledWith(trigger, 'remaining');
    });

    it('renderiza o botão "Restam 0" quando todos contatos foram processados e permite clique', () => {
        const handleViewContacts = vi.fn();
        const trigger = {
            id: 102,
            is_bulk: true,
            total_contacts: 10,
            total_sent: 10,
            total_failed: 0,
            total_delivered: 10,
            total_read: 10,
            total_interactions: 0,
            total_blocked: 0,
            total_skipped: 0
        };

        render(
            <TriggerBulkMetrics
                trigger={trigger}
                triggerWithActions={trigger}
                handleViewContacts={handleViewContacts}
            />
        );

        const remainingBtn = screen.getByRole('button', { name: /restam 0/i });
        expect(remainingBtn).toBeInTheDocument();

        fireEvent.click(remainingBtn);
        expect(handleViewContacts).toHaveBeenCalledWith(trigger, 'remaining');
    });

    it('quebra os ícones em linhas quando falta espaço (flex-wrap) e exibe o botão separado de retentativa', () => {
        const handleViewContacts = vi.fn();
        const trigger = {
            id: 103,
            is_bulk: true,
            total_contacts: 30,
            total_sent: 20,
            total_failed: 2,
            total_delivered: 18,
            total_read: 10,
            total_interactions: 0,
            total_blocked: 1,
            total_skipped: 0,
            retrying_count: 4
        };

        const { container } = render(
            <TriggerBulkMetrics
                trigger={trigger}
                triggerWithActions={trigger}
                handleViewContacts={handleViewContacts}
            />
        );

        const wrapper = container.firstChild;
        expect(wrapper.className).toContain('flex-wrap');
        expect(wrapper.className).not.toContain('flex-nowrap');
        expect(wrapper.className).not.toContain('overflow-x-auto');

        const retryingBtn = screen.getByTestId('metric-retrying-btn');
        expect(retryingBtn).toHaveTextContent('4');
        fireEvent.click(retryingBtn);
        expect(handleViewContacts).toHaveBeenCalledWith(trigger, 'retrying');
    });

    it('inclui retrying_count no cálculo de Restam para não gerar Restam falso', () => {
        const handleViewContacts = vi.fn();
        const trigger = {
            id: 104,
            is_bulk: true,
            total_contacts: 2850,
            total_sent: 2505,
            total_failed: 189,
            total_delivered: 2505,
            total_read: 1849,
            total_interactions: 0,
            total_blocked: 147,
            total_skipped: 0,
            retrying_count: 156
        };

        render(
            <TriggerBulkMetrics
                trigger={trigger}
                triggerWithActions={trigger}
                handleViewContacts={handleViewContacts}
            />
        );

        expect(screen.getByRole('button', { name: /restam 0/i })).toBeInTheDocument();
    });

    it('inclui cancelled_count no cálculo de Restam e exibe badge de cancelados quando > 0', () => {
        const handleViewContacts = vi.fn();
        const trigger = {
            id: 7562,
            is_bulk: true,
            total_contacts: 3390,
            total_sent: 1933,
            total_failed: 937,
            total_delivered: 1901,
            total_read: 1450,
            total_interactions: 494,
            total_blocked: 0,
            total_skipped: 0,
            retrying_count: 10,
            cancelled_count: 510
        };

        render(
            <TriggerBulkMetrics
                trigger={trigger}
                triggerWithActions={trigger}
                handleViewContacts={handleViewContacts}
            />
        );

        expect(screen.getByRole('button', { name: /restam 0/i })).toBeInTheDocument();
        expect(screen.getByTestId('metric-cancelled-count')).toHaveTextContent('510');
    });
});
