import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, within } from '@testing-library/react';
import ContactLabelsSection from './ContactLabelsSection';

describe('ContactLabelsSection Component', () => {
    it('renderiza o título "Etiquetas do Contato" e aviso de que aplica no contato e não na conversa', () => {
        render(
            <ContactLabelsSection
                chatwootLabels={[]}
                selectedContactLabels={[]}
                setSelectedContactLabels={vi.fn()}
            />
        );

        expect(screen.getByText('Etiquetas do Contato')).toBeInTheDocument();
        expect(screen.getByText(/Aplica diretamente no contato \(e não na conversa\)/i)).toBeInTheDocument();
    });

    it('exibe etiquetas selecionadas como badges e permite remover ao clicar no botão fechar', () => {
        const mockSetSelected = vi.fn();
        render(
            <ContactLabelsSection
                chatwootLabels={['Lead Quente', 'VIP']}
                selectedContactLabels={['VIP', 'Lead Quente']}
                setSelectedContactLabels={mockSetSelected}
            />
        );

        expect(screen.getByText('VIP')).toBeInTheDocument();
        expect(screen.getByText('Lead Quente')).toBeInTheDocument();
        expect(screen.getByText('2 etiquetas')).toBeInTheDocument();

        // Botões de remover (FiX)
        const removeButtons = screen.getAllByTitle('Remover etiqueta');
        expect(removeButtons).toHaveLength(2);

        fireEvent.click(removeButtons[0]); // Remove 'VIP'
        expect(mockSetSelected).toHaveBeenCalledWith(['Lead Quente']);
    });

    it('permite digitar uma nova etiqueta e adicioná-la com Enter ou botão Adicionar', () => {
        const mockSetSelected = vi.fn();
        render(
            <ContactLabelsSection
                chatwootLabels={[]}
                selectedContactLabels={[]}
                setSelectedContactLabels={mockSetSelected}
            />
        );

        const input = screen.getByPlaceholderText(/Selecione ou digite uma etiqueta para o contato/i);
        fireEvent.change(input, { target: { value: 'Comprador' } });

        const addBtn = screen.getByText('Adicionar');
        fireEvent.click(addBtn);

        expect(mockSetSelected).toHaveBeenCalledWith(['Comprador']);
    });

    it('limita o tamanho da etiqueta para no máximo 25 caracteres', () => {
        const mockSetSelected = vi.fn();
        render(
            <ContactLabelsSection
                chatwootLabels={[]}
                selectedContactLabels={[]}
                setSelectedContactLabels={mockSetSelected}
            />
        );

        const input = screen.getByPlaceholderText(/Selecione ou digite uma etiqueta para o contato/i);
        const longText = 'EssaEtiquetaTemMaisDeVinteECincoCaracteres';
        fireEvent.change(input, { target: { value: longText } });

        expect(input.value.length).toBeLessThanOrEqual(25);
        expect(screen.getByText('25/25 caracteres')).toBeInTheDocument();

        fireEvent.keyDown(input, { key: 'Enter', code: 'Enter' });
        expect(mockSetSelected).toHaveBeenCalledWith([longText.slice(0, 25)]);
    });

    it('permite selecionar etiqueta existente nas sugestões', () => {
        const mockSetSelected = vi.fn();
        render(
            <ContactLabelsSection
                chatwootLabels={[{ title: 'Interesse Mentoria' }]}
                selectedContactLabels={[]}
                setSelectedContactLabels={mockSetSelected}
            />
        );

        const input = screen.getByPlaceholderText(/Selecione ou digite uma etiqueta para o contato/i);
        fireEvent.focus(input);

        const suggestion = screen.getByText('Interesse Mentoria');
        expect(suggestion).toBeInTheDocument();

        fireEvent.click(suggestion);
        expect(mockSetSelected).toHaveBeenCalledWith(['Interesse Mentoria']);
    });

    it('exibe e filtra as etiquetas do CRM (Base de Leads) nas sugestões do dropdown', () => {
        const mockSetSelected = vi.fn();
        const crmLabels = [
            { id: 'Compra Aprovada', title: 'Compra Aprovada' },
            { id: 'Formulario', title: 'Formulario' },
            { id: 'Leitura Concluida', title: 'Leitura Concluida' }
        ];

        render(
            <ContactLabelsSection
                chatwootLabels={crmLabels}
                selectedContactLabels={[]}
                setSelectedContactLabels={mockSetSelected}
            />
        );

        const input = screen.getByPlaceholderText(/Selecione ou digite uma etiqueta para o contato/i);
        fireEvent.focus(input);

        // Todas as 3 etiquetas da Base de Leads devem estar visíveis nas opções
        expect(screen.getByText('Compra Aprovada')).toBeInTheDocument();
        expect(screen.getByText('Formulario')).toBeInTheDocument();
        expect(screen.getByText('Leitura Concluida')).toBeInTheDocument();

        // Ao digitar "form", deve filtrar para mostrar apenas "Formulario"
        fireEvent.change(input, { target: { value: 'form' } });
        expect(screen.getByText('Formulario')).toBeInTheDocument();
        expect(screen.queryByText('Compra Aprovada')).not.toBeInTheDocument();

        fireEvent.click(screen.getByText('Formulario'));
        expect(mockSetSelected).toHaveBeenCalledWith(['Formulario']);
    });

    it('filtra o dropdown pelas pastas de etiquetas', async () => {
        const folders = [
            { id: 1, name: 'Compras', label_names: ['Compra Aprovada', 'comprou_astrowake'] },
            { id: 2, name: 'Alunos', label_names: ['aluno_antigo'] },
        ];
        const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => folders });
        vi.stubGlobal('fetch', fetchMock);
        const mockSetSelected = vi.fn();
        render(
            <ContactLabelsSection
                chatwootLabels={['Compra Aprovada', 'comprou_astrowake', 'aluno_antigo', 'comunidade']}
                selectedContactLabels={[]}
                setSelectedContactLabels={mockSetSelected}
            />
        );

        fireEvent.focus(screen.getByPlaceholderText(/Selecione ou digite uma etiqueta para o contato/i));

        // Em "Todas", as etiquetas aparecem agrupadas por pasta
        const comprasChip = await screen.findByTestId('contact-label-folder-1');
        expect(fetchMock.mock.calls[0][0]).toContain('/chat/label-folders');
        expect(screen.getByTestId('contact-label-section-1')).toHaveTextContent('Compra Aprovada');
        expect(screen.getByTestId('contact-label-section-none')).toHaveTextContent('comunidade');

        // Escolhendo a pasta "Compras", só as etiquetas dela ficam visíveis
        fireEvent.click(comprasChip);
        expect(screen.getByText('Compra Aprovada')).toBeInTheDocument();
        expect(screen.getByText('comprou_astrowake')).toBeInTheDocument();
        expect(screen.queryByText('aluno_antigo')).not.toBeInTheDocument();
        expect(screen.queryByText('comunidade')).not.toBeInTheDocument();

        // "Sem pasta" mostra só as que não estão em nenhuma pasta
        fireEvent.click(screen.getByTestId('contact-label-folder-none'));
        expect(screen.getByText('comunidade')).toBeInTheDocument();
        expect(screen.queryByText('Compra Aprovada')).not.toBeInTheDocument();

        fireEvent.click(screen.getByText('comunidade'));
        expect(mockSetSelected).toHaveBeenCalledWith(['comunidade']);
        vi.unstubAllGlobals();
    });

    it('sem pastas cadastradas, mantém a lista simples sem chips de pasta', () => {
        vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => [] }));
        render(
            <ContactLabelsSection
                chatwootLabels={['VIP', 'Lead Quente']}
                selectedContactLabels={[]}
                setSelectedContactLabels={vi.fn()}
            />
        );
        fireEvent.focus(screen.getByPlaceholderText(/Selecione ou digite uma etiqueta para o contato/i));
        expect(screen.queryByTestId('contact-label-folder-all')).not.toBeInTheDocument();
        expect(within(screen.getByTestId('contact-label-section-none')).getByText('VIP')).toBeInTheDocument();
        vi.unstubAllGlobals();
    });
});
