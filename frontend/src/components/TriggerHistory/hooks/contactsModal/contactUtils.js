/**
 * Utilitários para extração e tratamento de contatos nos modais de disparo.
 */

export const getContactPhone = (contact) => {
    if (!contact) return '';
    if (typeof contact === 'string') return contact;
    return (
        contact.phone_number ||
        contact.phone ||
        contact.whatsapp ||
        contact.telefone ||
        contact.contact_phone ||
        contact.number ||
        contact.meta?.sender?.phone_number ||
        ''
    );
};

/**
 * Acrescenta o filtro de etiquetas (incluir/excluir + modo OU/E) aos parâmetros da busca.
 */
export const appendTagParams = (params, tagFilters) => {
    if (!tagFilters) return params;
    (tagFilters.tags || []).forEach(t => params.append('tags', t));
    (tagFilters.excludedTags || []).forEach(t => params.append('exclude_tags', t));
    if ((tagFilters.tags || []).length > 1) params.append('tag_mode', tagFilters.tagMode === 'AND' ? 'AND' : 'OR');
    return params;
};

/** Chave estável do filtro de etiquetas, usada para disparar recarga/limpeza de seleção. */
export const tagFiltersKey = (tagFilters) => tagFilters
    ? `${(tagFilters.tags || []).join('|')}#${(tagFilters.excludedTags || []).join('|')}#${tagFilters.tagMode || 'OR'}`
    : '';
