import React, { useState } from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import FilterTagDropdown from './FilterTagDropdown';


const Harness = ({ onChange }) => {
    const [selected, setSelected] = useState([]);
    const [excluded, setExcluded] = useState([]);
    onChange(selected, excluded);
    return (
        <FilterTagDropdown
            selectedTags={selected}
            setSelectedTags={setSelected}
            excludedTags={excluded}
            setExcludedTags={setExcluded}
            availableTags={['astro_a', 'astro_b', 'vip']}
        />
    );
};

describe('FilterTagDropdown - pastas', () => {
    beforeEach(() => {
        global.fetch = vi.fn(() => Promise.resolve({
            ok: true,
            json: async () => [{ id: 7, name: 'AstroWake', label_ids: [1, 2], label_names: ['astro_a', 'astro_b'] }],
        }));
    });

    it('agrupa por pasta e "+ Ter pasta" inclui todas as etiquetas da pasta', async () => {
        let state = [];
        render(<Harness onChange={(s, e) => { state = [s, e]; }} />);
        fireEvent.click(document.getElementById('contacts-tag-filter-btn'));

        await waitFor(() => expect(screen.getByTestId('tag-filter-folder-7')).toBeInTheDocument());
        expect(screen.getByText('Sem pasta')).toBeInTheDocument();

        fireEvent.click(screen.getByTitle('Precisa ter alguma etiqueta desta pasta'));
        expect(state[0]).toEqual(['astro_a', 'astro_b']);

        fireEvent.click(screen.getByTitle('Não pode ter nenhuma etiqueta desta pasta'));
        expect(state[0]).toEqual([]);
        expect(state[1]).toEqual(['astro_a', 'astro_b']);
    });
});
