import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { toast } from 'react-hot-toast';
import { useRecipientSelector } from './index';

vi.mock('react-hot-toast', () => ({
    toast: {
        success: vi.fn(),
        error: vi.fn(),
        loading: vi.fn(),
        dismiss: vi.fn(),
    },
}));

const mockActiveClient = { id: 14, name: 'Crassus' };
vi.mock('../../../../contexts/ClientContext', () => ({
    useClient: () => ({ activeClient: mockActiveClient }),
}));

vi.mock('./useTagManagement', () => ({
    useTagManagement: () => ({ selectedTags: [], allTags: [] }),
}));

vi.mock('./useKanbanRecipients', () => ({
    useKanbanRecipients: () => ({}),
}));

vi.mock('./useFileImport', () => ({
    useFileImport: () => ({}),
}));

vi.mock('./useValidation', () => ({
    useValidation: () => ({}),
}));

vi.mock('../../../../AuthContext', () => ({
    fetchWithAuth: vi.fn().mockResolvedValue({ ok: true, json: async () => [] }),
}));

describe('useRecipientSelector - toast de Processar Lista', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('dispara toast.success apenas uma vez com id único fora do setContacts', async () => {
        const wrapper = ({ children }) => React.createElement(React.StrictMode, null, children);

        const { result } = renderHook(
            () =>
                useRecipientSelector({
                    onSelect: vi.fn(),
                    templateVariables: [],
                }),
            { wrapper }
        );

        act(() => {
            result.current.setInputText('5511999999999|Maria');
        });

        await act(async () => {
            await result.current.parseContacts();
        });

        expect(toast.success).toHaveBeenCalledTimes(1);
        expect(toast.success).toHaveBeenCalledWith(
            'Lista processada: 1 contatos únicos carregados com sucesso!',
            { id: 'list-processed' }
        );
    });
});
