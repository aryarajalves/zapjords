import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import React from 'react';
import ContactsModalFilters from './ContactsModalFilters';
import { appendTagParams, tagFiltersKey } from '../hooks/contactsModal/contactUtils';

const makeTagFilters = (overrides = {}) => ({
  tags: [], setTags: vi.fn(),
  excludedTags: [], setExcludedTags: vi.fn(),
  tagMode: 'OR', setTagMode: vi.fn(),
  availableTags: [{ name: 'VIP', count: 12 }, { name: 'Lead Frio', count: 3 }],
  ...overrides
});

const renderFilters = (tagFilters) => {
  const setPage = vi.fn();
  render(
    <ContactsModalFilters
      title="Total na Lista — disparo"
      contactsFilter="total"
      setContactsTypeFilter={vi.fn()}
      setContactsErrorFilter={vi.fn()}
      setContactsSearchPhone={vi.fn()}
      setContactsFilterDdi={vi.fn()}
      setContactsFilterDdd={vi.fn()}
      onClose={vi.fn()}
      contactsTagFilters={tagFilters}
      setPage={setPage}
    />
  );
  return { setPage };
};

describe('ContactsModalFilters - filtro por etiqueta', () => {
  it('mostra as etiquetas da lista com contagem e filtra por uma ou mais', () => {
    const tagFilters = makeTagFilters();
    const { setPage } = renderFilters(tagFilters);

    fireEvent.click(document.getElementById('contacts-modal-tag-filter-btn'));
    expect(screen.getByText('(12)')).toBeInTheDocument();
    expect(screen.getByText('(3)')).toBeInTheDocument();

    fireEvent.click(screen.getAllByTitle('Precisa Ter (Incluir)')[0]);
    expect(tagFilters.setTags).toHaveBeenCalled();
    expect(setPage).toHaveBeenCalledWith(1);
  });

  it('exibe o seletor Qualquer (OU) / Todas (E) com 2 ou mais etiquetas', () => {
    const tagFilters = makeTagFilters({ tags: ['VIP', 'Lead Frio'] });
    renderFilters(tagFilters);
    fireEvent.click(document.getElementById('contacts-modal-tag-filter-btn'));
    fireEvent.click(document.getElementById('tag-mode-and-btn'));
    expect(tagFilters.setTagMode).toHaveBeenCalledWith('AND');
  });

  it('esconde o filtro quando a lista não tem etiquetas', () => {
    renderFilters(makeTagFilters({ availableTags: [] }));
    expect(screen.queryByTestId('contacts-modal-tag-filter')).not.toBeInTheDocument();
  });
});

describe('appendTagParams', () => {
  it('envia etiquetas, exclusões e o modo apenas com 2+ etiquetas', () => {
    const p = appendTagParams(new URLSearchParams(), { tags: ['VIP', 'Lead'], excludedTags: ['Comprou'], tagMode: 'AND' });
    expect(p.getAll('tags')).toEqual(['VIP', 'Lead']);
    expect(p.getAll('exclude_tags')).toEqual(['Comprou']);
    expect(p.get('tag_mode')).toBe('AND');

    const single = appendTagParams(new URLSearchParams(), { tags: ['VIP'], excludedTags: [], tagMode: 'AND' });
    expect(single.get('tag_mode')).toBeNull();
    expect(appendTagParams(new URLSearchParams(), undefined).toString()).toBe('');
  });

  it('gera chave diferente quando o filtro muda', () => {
    expect(tagFiltersKey({ tags: ['A'], excludedTags: [], tagMode: 'OR' }))
      .not.toBe(tagFiltersKey({ tags: ['A'], excludedTags: [], tagMode: 'AND' }));
  });
});
