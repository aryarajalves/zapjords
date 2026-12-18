import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ColumnSelectorModal from './ColumnSelectorModal';
import { buildRowPhone } from '../../hooks/useRecipientSelector/useFileImport';
import { toast } from 'react-hot-toast';

vi.mock('react-hot-toast', () => ({
    toast: {
        error: vi.fn(),
        success: vi.fn()
    }
}));

describe('ColumnSelectorModal Component', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    const defaultProps = {
        isVisible: true,
        csvData: {
            headers: ['Telefone', 'Posição', 'Nome'],
            rows: [
                ['5511999999999', '', 'João Silva'],
                ['5511888888888', '   ', 'Maria Souza']
            ],
            nonEmptyIndices: [0, 1, 2]
        },
        columnMapping: { '0': 'phone', '1': 'ignore', '2': '{{1}}' },
        setColumnMapping: vi.fn(),
        templateVariables: [{ key: '{{1}}', label: '{{1}}' }],
        onConfirm: vi.fn(),
        onClose: vi.fn(),
        availableTags: [],
        saveLeadsTags: '',
        setSaveLeadsTags: vi.fn(),
        isSaveTagsDropdownOpen: false,
        setIsSaveTagsDropdownOpen: vi.fn(),
        saveTagsSearch: '',
        setSaveTagsSearch: vi.fn(),
        toggleSaveLeadsTag: vi.fn(),
        nameColumn: '',
        setNameColumn: vi.fn(),
        emailColumn: '',
        setEmailColumn: vi.fn()
    };

    it('deve exibir erro caso nenhuma coluna de telefone tenha sido mapeada', () => {
        render(
            <ColumnSelectorModal
                {...defaultProps}
                columnMapping={{ '0': 'ignore', '1': 'ignore' }}
            />
        );

        const continueBtn = screen.getByText('Continuar');
        fireEvent.click(continueBtn);

        expect(toast.error).toHaveBeenCalledWith('Selecione a coluna de TELEFONE');
        expect(screen.getByText('Passo 1 de 2')).toBeInTheDocument();
    });

    it('deve bloquear o avanço e disparar toast se uma coluna selecionada estiver completamente vazia no arquivo', () => {
        // A coluna 1 ("Posição") está vazia em todas as linhas ('', '   ')
        render(
            <ColumnSelectorModal
                {...defaultProps}
                columnMapping={{ '0': 'phone', '1': '{{1}}' }}
            />
        );

        const continueBtn = screen.getByText('Continuar');
        fireEvent.click(continueBtn);

        expect(toast.error).toHaveBeenCalledWith(
            'A coluna "Posição" foi selecionada, mas não possui nenhuma informação no arquivo.'
        );
        // Não deve avançar para o Passo 2
        expect(screen.getByText('Passo 1 de 2')).toBeInTheDocument();
    });

    it('deve avançar para o Passo 2 quando as colunas mapeadas tiverem dados válidos', () => {
        render(
            <ColumnSelectorModal
                {...defaultProps}
                columnMapping={{ '0': 'phone', '2': '{{1}}' }}
            />
        );

        const continueBtn = screen.getByText('Continuar');
        fireEvent.click(continueBtn);

        expect(toast.error).not.toHaveBeenCalled();
        expect(screen.getByText('Passo 2 de 2')).toBeInTheDocument();
        expect(screen.getByText('Salvar na Base de Contatos')).toBeInTheDocument();
    });

    it('deve bloquear a confirmação no Passo 2 se a coluna de Nome selecionada estiver vazia', () => {
        render(
            <ColumnSelectorModal
                {...defaultProps}
                columnMapping={{ '0': 'phone' }}
                nameColumn="1" // Coluna 'Posição' que está vazia
            />
        );

        // Avançar para passo 2
        const continueBtn = screen.getByText('Continuar');
        fireEvent.click(continueBtn);

        expect(screen.getByText('Passo 2 de 2')).toBeInTheDocument();

        // Tentar salvar e importar com coluna de nome vazia
        const saveBtn = screen.getByText('Salvar e Importar');
        fireEvent.click(saveBtn);

        expect(toast.error).toHaveBeenCalledWith(
            'A coluna "Posição" selecionada para Nome não possui dados no arquivo.'
        );
        expect(defaultProps.onConfirm).not.toHaveBeenCalled();
    });

    it('deve exibir a prévia da planilha e montar o telefone final com País, DDD e Telefone', () => {
        render(
            <ColumnSelectorModal
                {...defaultProps}
                csvData={{
                    headers: ['País', 'DDD', 'Telefone'],
                    rows: [
                        ['Brasil', '22', '981820807'],
                        ['Portugal', '', '912345678']
                    ],
                    nonEmptyIndices: [0, 1, 2]
                }}
                columnMapping={{ '0': 'ddi', '1': 'ddd', '2': 'phone' }}
                defaultDdi="55"
                setDefaultDdi={vi.fn()}
            />
        );

        expect(screen.getByText(/Prévia da Planilha/i)).toBeInTheDocument();
        expect(screen.getAllByText('5522981820807').length).toBeGreaterThanOrEqual(1);
        expect(screen.getAllByText('351912345678').length).toBeGreaterThanOrEqual(1);
        expect(screen.queryByText('DDI padrão (opcional)')).not.toBeInTheDocument();
    });

    it('deve exibir o campo DDI padrão quando nenhuma coluna de DDI/País estiver mapeada', () => {
        const setDefaultDdi = vi.fn();
        render(
            <ColumnSelectorModal
                {...defaultProps}
                csvData={{
                    headers: ['DDD', 'Telefone'],
                    rows: [['22', '981820807']],
                    nonEmptyIndices: [0, 1]
                }}
                columnMapping={{ '0': 'ddd', '1': 'phone' }}
                defaultDdi="55"
                setDefaultDdi={setDefaultDdi}
            />
        );

        expect(screen.getByText('DDI padrão (opcional)')).toBeInTheDocument();
        expect(screen.getAllByText('5522981820807').length).toBeGreaterThanOrEqual(1);
    });

    it('deve expandir todas as linhas na prévia e abrir modal de Lista Completa na Prévia da Junção', () => {
        const rows = Array.from({ length: 6 }, (_, i) => ['Brasil', '22', `98182080${i}`, `Contato ${i}`]);
        render(
            <ColumnSelectorModal
                {...defaultProps}
                csvData={{
                    headers: ['País', 'DDD', 'Telefone', 'Nome'],
                    rows,
                    nonEmptyIndices: [0, 1, 2, 3]
                }}
                columnMapping={{ '0': 'ddi', '1': 'ddd', '2': 'phone', '3': '{{1}}' }}
                defaultDdi="55"
                setDefaultDdi={vi.fn()}
            />
        );

        expect(screen.getByText('Prévia da Planilha (5 de 6 linhas)')).toBeInTheDocument();
        expect(screen.getAllByText('{{1}}:').length).toBeGreaterThanOrEqual(1);
        expect(screen.getAllByText('Contato 0').length).toBeGreaterThanOrEqual(1);
        fireEvent.click(screen.getByText('Ver todos (6)'));
        expect(screen.getByText('Prévia da Planilha (6 de 6 linhas)')).toBeInTheDocument();

        fireEvent.click(screen.getByText('Ver Lista Completa (6)'));
        expect(screen.getByText('Lista Completa de Telefones Montados')).toBeInTheDocument();
        fireEvent.keyDown(document, { key: 'Escape' });
        expect(screen.queryByText('Lista Completa de Telefones Montados')).not.toBeInTheDocument();
    });

    it('buildRowPhone deve combinar DDI/País, DDD e Telefone sem duplicar prefixos', () => {
        const br = buildRowPhone(['Brasil', '22', '981820807'], {
            ddiIdx: '0',
            dddIdx: '1',
            phoneIdx: '2',
            defaultDdi: '55'
        });
        expect(br.normalized).toBe('5522981820807');

        const pt = buildRowPhone(['Portugal', '', '912345678'], {
            ddiIdx: '0',
            dddIdx: '1',
            phoneIdx: '2',
            defaultDdi: '55'
        });
        expect(pt.normalized).toBe('351912345678');

        const noDdiCol = buildRowPhone(['22', '981820807'], {
            dddIdx: '0',
            phoneIdx: '1',
            defaultDdi: '55'
        });
        expect(noDdiCol.normalized).toBe('5522981820807');
    });
});
