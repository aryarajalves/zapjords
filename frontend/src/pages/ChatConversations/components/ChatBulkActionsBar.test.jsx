import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import ChatBulkActionsBar from './ChatBulkActionsBar';

describe('ChatBulkActionsBar Component Tests', () => {
    const mockEngine = {
        selectedConvoIds: [1, 2],
        setSelectedConvoIds: vi.fn(),
        setIsBulkFunnelModalOpen: vi.fn(),
        setIsBlockModalOpen: vi.fn(),
        setBlockModalMode: vi.fn(),
        handleBulkArchive: vi.fn(),
        setConfirmDeleteConvos: vi.fn(),
        totalConvos: 10
    };

    const mockConversations = [
        { id: 1, phone: '5511999990001', contact_name: 'Lead 1' },
        { id: 2, phone: '5511999990002', contact_name: 'Lead 2' }
    ];

    it('renderiza o botão "Disparo Template" quando há conversas selecionadas', () => {
        const setIsBulkTemplateModalOpen = vi.fn();
        render(
            <ChatBulkActionsBar
                visibleConversations={mockConversations}
                engine={mockEngine}
                setIsBulkTemplateModalOpen={setIsBulkTemplateModalOpen}
                setIsBulkTagModalOpen={vi.fn()}
                setIsBulkPipelineModalOpen={vi.fn()}
            />
        );

        const templateBtn = screen.getByRole('button', { name: /disparo template/i });
        expect(templateBtn).toBeInTheDocument();
        expect(screen.getByText('2 selecionado(s)')).toBeInTheDocument();
    });

    it('chama setIsBulkTemplateModalOpen ao clicar no botão "Disparo Template"', () => {
        const setIsBulkTemplateModalOpen = vi.fn();
        render(
            <ChatBulkActionsBar
                visibleConversations={mockConversations}
                engine={mockEngine}
                setIsBulkTemplateModalOpen={setIsBulkTemplateModalOpen}
                setIsBulkTagModalOpen={vi.fn()}
                setIsBulkPipelineModalOpen={vi.fn()}
            />
        );

        const templateBtn = screen.getByRole('button', { name: /disparo template/i });
        fireEvent.click(templateBtn);
        expect(setIsBulkTemplateModalOpen).toHaveBeenCalledWith(true);
    });

    it('não exibe os botões de ação em massa se nenhuma conversa estiver selecionada', () => {
        const engineEmpty = { ...mockEngine, selectedConvoIds: [] };
        render(
            <ChatBulkActionsBar
                visibleConversations={mockConversations}
                engine={engineEmpty}
                selectAllPages={false}
                totalSelectedCount={0}
                setIsBulkTemplateModalOpen={vi.fn()}
                setIsBulkTagModalOpen={vi.fn()}
                setIsBulkPipelineModalOpen={vi.fn()}
            />
        );

        expect(screen.queryByRole('button', { name: /disparo template/i })).not.toBeInTheDocument();
        expect(screen.queryByRole('button', { name: /etiquetar/i })).not.toBeInTheDocument();
    });

    it('chama setIsBulkTagModalOpen e setIsBulkFunnelModalOpen ao clicar em Etiquetar e Funil', () => {
        const setIsBulkTagModalOpen = vi.fn();
        render(
            <ChatBulkActionsBar
                visibleConversations={mockConversations}
                engine={mockEngine}
                setIsBulkTemplateModalOpen={vi.fn()}
                setIsBulkTagModalOpen={setIsBulkTagModalOpen}
                setIsBulkPipelineModalOpen={vi.fn()}
            />
        );

        const tagBtn = screen.getByRole('button', { name: /etiquetar/i });
        fireEvent.click(tagBtn);
        expect(setIsBulkTagModalOpen).toHaveBeenCalledWith(true);

        // Funil fica dentro do dropdown "Mais ações"
        expect(screen.queryByRole('menuitem', { name: /funil/i })).not.toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: /mais ações em massa/i }));
        fireEvent.click(screen.getByRole('menuitem', { name: /funil/i }));
        expect(mockEngine.setIsBulkFunnelModalOpen).toHaveBeenCalledWith(true);
    });

    it('mostra só Disparo Template e Etiquetar na barra e o restante no dropdown "Mais ações"', () => {
        const setIsBulkPipelineModalOpen = vi.fn();
        render(
            <ChatBulkActionsBar
                visibleConversations={mockConversations}
                engine={mockEngine}
                setIsBulkTemplateModalOpen={vi.fn()}
                setIsBulkTagModalOpen={vi.fn()}
                setIsBulkPipelineModalOpen={setIsBulkPipelineModalOpen}
                isOpenAiConfigured={true}
            />
        );

        expect(screen.queryByText('Pipeline')).not.toBeInTheDocument();
        expect(screen.queryByText('Deletar')).not.toBeInTheDocument();

        const moreBtn = screen.getByRole('button', { name: /mais ações em massa/i });
        fireEvent.click(moreBtn);
        expect(moreBtn).toHaveAttribute('aria-expanded', 'true');

        const labels = screen.getAllByRole('menuitem').map((el) => el.textContent);
        expect(labels).toEqual(['Funil', 'Pipeline', 'Bloquear', 'Arquivar', 'Deletar', 'Dúvidas IA']);

        fireEvent.click(screen.getByRole('menuitem', { name: /pipeline/i }));
        expect(setIsBulkPipelineModalOpen).toHaveBeenCalledWith(true);
        // fecha após escolher uma ação
        expect(screen.queryByRole('menu')).not.toBeInTheDocument();
    });

    it('fecha o dropdown "Mais ações" com Esc', () => {
        render(
            <ChatBulkActionsBar
                visibleConversations={mockConversations}
                engine={mockEngine}
                setIsBulkTemplateModalOpen={vi.fn()}
                setIsBulkTagModalOpen={vi.fn()}
                setIsBulkPipelineModalOpen={vi.fn()}
            />
        );

        fireEvent.click(screen.getByRole('button', { name: /mais ações em massa/i }));
        expect(screen.getByRole('menu')).toBeInTheDocument();
        fireEvent.keyDown(document, { key: 'Escape' });
        expect(screen.queryByRole('menu')).not.toBeInTheDocument();
    });
});
