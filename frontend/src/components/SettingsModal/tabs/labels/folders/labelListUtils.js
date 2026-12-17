// Filtros e ordenação da lista de etiquetas do cadastro (Configurações > Marcadores)

export const ALL_FOLDERS = 'all';
export const NO_FOLDER = 'none';

export const SORT_OPTIONS = [
    { value: 'name', label: 'Nome (A-Z)' },
    { value: 'contacts_desc', label: 'Mais contatos' },
    { value: 'contacts_asc', label: 'Menos contatos' },
];

/** Etiqueta sem nenhum contato e sem uso em configurações ativas. */
export const isUnused = (label) => !(label.contact_count > 0) && !((label.used_in || []).length > 0);

/** { label_id: [pasta, ...] } */
export const foldersByLabel = (folders = []) => {
    const map = {};
    folders.forEach((folder) => {
        (folder.label_ids || []).forEach((id) => {
            (map[id] = map[id] || []).push(folder);
        });
    });
    return map;
};

export const filterAndSortLabels = (labels, { search = '', folderFilter = ALL_FOLDERS, folders = [], onlyUnused = false, sort = 'name' }) => {
    const term = search.trim().toLowerCase();
    const byLabel = foldersByLabel(folders);
    const folder = folders.find((f) => String(f.id) === String(folderFilter));
    const inFolder = folder ? new Set(folder.label_ids || []) : null;

    const result = labels.filter((lbl) => {
        if (term && !lbl.name.toLowerCase().includes(term)) return false;
        if (onlyUnused && !isUnused(lbl)) return false;
        if (folderFilter === NO_FOLDER) return !(byLabel[lbl.id] || []).length;
        if (inFolder) return inFolder.has(lbl.id);
        return true;
    });

    const byName = (a, b) => a.name.localeCompare(b.name, 'pt-BR', { sensitivity: 'base' });
    const contacts = (l) => l.contact_count || 0;
    if (sort === 'contacts_desc') return result.sort((a, b) => contacts(b) - contacts(a) || byName(a, b));
    if (sort === 'contacts_asc') return result.sort((a, b) => contacts(a) - contacts(b) || byName(a, b));
    return result.sort(byName);
};
