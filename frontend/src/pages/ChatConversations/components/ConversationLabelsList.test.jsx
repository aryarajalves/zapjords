import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import ConversationLabelsList from './ConversationLabelsList';

describe('ConversationLabelsList Unit Tests', () => {
    const mockGetColor = vi.fn((label) => {
        if (label === 'tag1') return '#EF4444';
        if (label === 'tag2') return '#3B82F6';
        return '#10B981';
    });

    it('retorna null se a lista de etiquetas for vazia ou indefinida', () => {
        const { container } = render(<ConversationLabelsList labels={[]} getLabelColor={mockGetColor} />);
        expect(container.firstChild).toBeNull();
    });

    it('renderiza até 3 etiquetas diretamente sem exibir botão +X', () => {
        const labels = ['teste_do_amor', 'pepepopop', 'tete-toto'];
        render(
            <ConversationLabelsList
                labels={labels}
                getLabelColor={mockGetColor}
                contactName="Aryaraj"
                variant="card"
            />
        );

        expect(screen.getByText(/teste_do_amor/i)).toBeDefined();
        expect(screen.getByText(/pepepopop/i)).toBeDefined();
        expect(screen.getByText(/tete-toto/i)).toBeDefined();
        expect(screen.queryByTestId('btn-show-more-labels')).toBeNull();
    });

    it('exibe apenas as 3 primeiras e mostra o botão +X quando houver mais de 3 etiquetas', () => {
        const labels = [
            'teste_do_amor',
            'tettotoklkkkllklklkl',
            'pepepopop',
            'compra_aprovada_bussula',
            'tete-toto',
            'porrrrrrrr'
        ];

        render(
            <ConversationLabelsList
                labels={labels}
                getLabelColor={mockGetColor}
                contactName="Aryaraj"
                variant="card"
            />
        );

        // As 3 primeiras aparecem na interface
        expect(screen.getByText(/teste_do_amor/i)).toBeDefined();
        expect(screen.getByText(/tettotoklkkkllklklkl/i)).toBeDefined();
        expect(screen.getByText(/pepepopop/i)).toBeDefined();

        // O botão +3 deve estar presente
        const moreBtn = screen.getByTestId('btn-show-more-labels');
        expect(moreBtn).toBeDefined();
        expect(moreBtn.textContent).toBe('+3');

        // As etiquetas excedentes NÃO devem estar no documento antes de abrir o modal
        expect(screen.queryByText(/compra_aprovada_bussula/i)).toBeNull();
        expect(screen.queryByText(/porrrrrrrr/i)).toBeNull();
    });

    it('abre o modal popup ao clicar em +X e exibe todas as etiquetas da conversa', () => {
        const labels = [
            'teste_do_amor',
            'tettotoklkkkllklklkl',
            'pepepopop',
            'compra_aprovada_bussula',
            'tete-toto',
            'porrrrrrrr'
        ];

        render(
            <ConversationLabelsList
                labels={labels}
                getLabelColor={mockGetColor}
                contactName="Aryaraj"
                variant="header"
            />
        );

        const moreBtn = screen.getByTestId('btn-show-more-labels');
        fireEvent.click(moreBtn);

        // O modal abre
        expect(screen.getByTestId('conversation-labels-modal')).toBeDefined();
        expect(screen.getByText('Etiquetas da Conversa')).toBeDefined();
        expect(screen.getByText(/Aryaraj/)).toBeDefined();
        expect(screen.getByText('6')).toBeDefined();

        // Agora todas as 6 etiquetas devem estar visíveis no modal
        expect(screen.getAllByText(/teste_do_amor/i).length).toBeGreaterThanOrEqual(1);
        expect(screen.getByText(/compra_aprovada_bussula/i)).toBeDefined();
        expect(screen.getByText(/tete-toto/i)).toBeDefined();
        expect(screen.getByText(/porrrrrrrr/i)).toBeDefined();

        // Clica em fechar
        const closeBtn = screen.getByText('Fechar');
        fireEvent.click(closeBtn);

        // Modal é fechado
        expect(screen.queryByTestId('conversation-labels-modal')).toBeNull();
    });

    it('interrompe a propagação do clique (stopPropagation) ao clicar no botão +X', () => {
        const labels = ['tag1', 'tag2', 'tag3', 'tag4'];
        const parentOnClick = vi.fn();

        render(
            <div onClick={parentOnClick}>
                <ConversationLabelsList
                    labels={labels}
                    getLabelColor={mockGetColor}
                    variant="card"
                />
            </div>
        );

        const moreBtn = screen.getByTestId('btn-show-more-labels');
        fireEvent.click(moreBtn);

        expect(parentOnClick).not.toHaveBeenCalled();
        expect(screen.getByTestId('conversation-labels-modal')).toBeDefined();
    });

    it('com ações de edição, abre o popup ao clicar nas etiquetas mesmo com até 3', () => {
        render(
            <ConversationLabelsList
                labels={['tag1']}
                getLabelColor={mockGetColor}
                contactName="Aryaraj"
                onRemoveLabel={vi.fn()}
                onAddLabel={vi.fn()}
            />
        );
        fireEvent.click(screen.getByTestId('conversation-labels-list'));
        expect(screen.getByTestId('conversation-labels-modal')).toBeDefined();
    });

    it('com openModalOnLabelClick=false, clique na etiqueta segue para o pai (abre a conversa) sem popup', () => {
        const parentOnClick = vi.fn();
        render(
            <div onClick={parentOnClick}>
                <ConversationLabelsList
                    labels={['tag1']}
                    getLabelColor={mockGetColor}
                    openModalOnLabelClick={false}
                    onRemoveLabel={vi.fn()}
                    onAddLabel={vi.fn()}
                />
            </div>
        );
        fireEvent.click(screen.getByText(/tag1/));
        expect(parentOnClick).toHaveBeenCalledTimes(1);
        expect(screen.queryByTestId('conversation-labels-modal')).toBeNull();
        expect(screen.getByTestId('conversation-labels-list').getAttribute('title')).toBeNull();
    });

    it('remove etiqueta só após confirmar no popup', async () => {
        const onRemoveLabel = vi.fn().mockResolvedValue(true);
        render(
            <ConversationLabelsList
                labels={['tag1', 'tag2']}
                getLabelColor={mockGetColor}
                contactName="Aryaraj"
                onRemoveLabel={onRemoveLabel}
            />
        );
        fireEvent.click(screen.getByTestId('conversation-labels-list'));
        fireEvent.click(screen.getAllByTestId('btn-remove-label')[1]);

        const confirm = screen.getByTestId('remove-label-confirm-modal');
        expect(confirm.textContent).toContain('tag2');
        expect(confirm.textContent).toContain('Aryaraj');
        expect(onRemoveLabel).not.toHaveBeenCalled();

        // Cancelar não remove
        fireEvent.click(screen.getByText('Cancelar'));
        expect(screen.queryByTestId('remove-label-confirm-modal')).toBeNull();
        expect(onRemoveLabel).not.toHaveBeenCalled();

        fireEvent.click(screen.getAllByTestId('btn-remove-label')[1]);
        fireEvent.click(screen.getByTestId('btn-confirm-remove-label'));
        await waitFor(() => expect(onRemoveLabel).toHaveBeenCalledWith('tag2'));
        await waitFor(() => expect(screen.queryByTestId('remove-label-confirm-modal')).toBeNull());
    });

    it('botão Adicionar etiqueta fecha o popup e chama onAddLabel', () => {
        const onAddLabel = vi.fn();
        render(
            <ConversationLabelsList
                labels={['tag1']}
                getLabelColor={mockGetColor}
                onAddLabel={onAddLabel}
            />
        );
        fireEvent.click(screen.getByTestId('conversation-labels-list'));
        fireEvent.click(screen.getByTestId('btn-add-label'));
        expect(onAddLabel).toHaveBeenCalledTimes(1);
        expect(screen.queryByTestId('conversation-labels-modal')).toBeNull();
    });

    it('sem ações de edição, não mostra X nem botão de adicionar', () => {
        render(<ConversationLabelsList labels={['a', 'b', 'c', 'd']} getLabelColor={mockGetColor} />);
        fireEvent.click(screen.getByTestId('btn-show-more-labels'));
        expect(screen.queryByTestId('btn-remove-label')).toBeNull();
        expect(screen.queryByTestId('btn-add-label')).toBeNull();
    });
});
