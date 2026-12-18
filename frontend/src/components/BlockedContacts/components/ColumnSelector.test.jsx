import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import ColumnSelector from './ColumnSelector';

describe('BlockedContacts ColumnSelector', () => {
    const defaultProps = {
        importData: {
            headers: ['Nome', 'Telefone', 'Email'],
            rows: [
                ['João Silva', '5511999998888', 'joao@teste.com'],
                ['Maria Souza', '5511988887777', 'maria@teste.com']
            ],
            nonEmptyIndices: [0, 1, 2]
        },
        selectedPhoneCols: [1],
        setSelectedPhoneCols: vi.fn(),
        selectedNameCol: 0,
        setSelectedNameCol: vi.fn(),
        phoneColSearch: '',
        setPhoneColSearch: vi.fn(),
        nameColSearch: '',
        setNameColSearch: vi.fn(),
        setShowFullPreview: vi.fn(),
        processMappedImport: vi.fn(),
        importing: false,
        onCancel: vi.fn()
    };

    it('renderiza a prévia da planilha na parte superior com os dados do arquivo e badges mapeados', () => {
        render(<ColumnSelector {...defaultProps} />);

        expect(screen.getByText('Prévia da Planilha (2 de 2 linhas)')).toBeInTheDocument();
        expect(screen.getAllByText('João Silva').length).toBeGreaterThanOrEqual(1);
        expect(screen.getAllByText('5511999998888').length).toBeGreaterThanOrEqual(1);
        expect(screen.getByText('joao@teste.com')).toBeInTheDocument();
        expect(screen.getByText('Nº 1')).toBeInTheDocument();
        expect(screen.getAllByText('Nome').length).toBeGreaterThanOrEqual(1);
    });

    it('mantém as listas de colunas com overflow-x-hidden e sem scale-105 para evitar barra horizontal', () => {
        const { container } = render(<ColumnSelector {...defaultProps} />);
        const scrollLists = container.querySelectorAll('.overflow-y-auto.overflow-x-hidden');
        expect(scrollLists.length).toBeGreaterThanOrEqual(2);
        expect(container.querySelector('.scale-105')).toBeNull();
    });
});
