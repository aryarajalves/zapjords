import { describe, it, expect } from 'vitest';
import { groupNamesByFolder, allSelected, toggleFolderSelection } from './labelFolders';

const folders = [
    { id: 1, name: 'AstroWake', label_names: ['comprou_astrowake', 'alunos_astrowake'] },
    { id: 2, name: 'Compradores', label_names: ['comprou_astrowake', 'inexistente'] },
];

describe('labelFolders', () => {
    it('agrupa por pasta, repete etiqueta em várias pastas e separa as sem pasta', () => {
        const { groups, rest } = groupNamesByFolder(['alunos_astrowake', 'Comprou_AstroWake', 'vip'], folders);
        expect(groups).toEqual([
            { id: 1, name: 'AstroWake', items: ['Comprou_AstroWake', 'alunos_astrowake'] },
            { id: 2, name: 'Compradores', items: ['Comprou_AstroWake'] },
        ]);
        expect(rest).toEqual(['vip']);
    });

    it('marca a pasta inteira e desmarca quando todas já estavam', () => {
        const items = ['a', 'b'];
        const once = toggleFolderSelection(items, ['x', 'A']);
        expect(once).toEqual(['x', 'A', 'b']);
        expect(allSelected(items, once)).toBe(true);
        expect(toggleFolderSelection(items, once)).toEqual(['x']);
    });
});
