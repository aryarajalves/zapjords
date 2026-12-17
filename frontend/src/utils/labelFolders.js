// Agrupamento de etiquetas por pasta nos seletores (uma etiqueta pode estar em várias pastas)

const keyOf = (name) => String(name || '').trim().toLowerCase();

/**
 * Agrupa nomes de etiquetas pelas pastas do cadastro.
 * Devolve { groups: [{ id, name, items }], rest } — `rest` são as etiquetas sem pasta.
 * Só considera os nomes recebidos (já filtrados pela busca, por exemplo).
 */
export const groupNamesByFolder = (names = [], folders = []) => {
    const available = new Map(names.map((n) => [keyOf(n), n]));
    const inSomeFolder = new Set();
    const groups = [];
    folders.forEach((folder) => {
        const items = [];
        (folder.label_names || []).forEach((n) => {
            const match = available.get(keyOf(n));
            if (match && !items.includes(match)) items.push(match);
        });
        if (items.length) {
            items.forEach((n) => inSomeFolder.add(keyOf(n)));
            groups.push({ id: folder.id, name: folder.name, items });
        }
    });
    const rest = names.filter((n) => !inSomeFolder.has(keyOf(n)));
    return { groups, rest };
};

/** true se todos os itens já estão na lista selecionada */
export const allSelected = (items = [], selected = []) => {
    const set = new Set(selected.map(keyOf));
    return items.length > 0 && items.every((n) => set.has(keyOf(n)));
};

/** Adiciona (ou remove, se todos já estavam) os itens da pasta na seleção */
export const toggleFolderSelection = (items = [], selected = []) => {
    if (allSelected(items, selected)) {
        const remove = new Set(items.map(keyOf));
        return selected.filter((n) => !remove.has(keyOf(n)));
    }
    const set = new Set(selected.map(keyOf));
    return [...selected, ...items.filter((n) => !set.has(keyOf(n)))];
};
