import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import FindReplaceSection, { replaceInValue, valueContainsTerm } from './FindReplaceSection';
import ContactTable from './ContactTable';

describe('Localizar e substituir na variável', () => {
  it('troca a palavra dentro do valor, ignorando maiúsculas e acentos', () => {
    expect(replaceInValue('Sr. João', 'sr.', '')).toBe('João');
    expect(replaceInValue('Maria ❤️', '❤️', '')).toBe('Maria');
    expect(replaceInValue('ANDRÉ silva', 'andre', 'André')).toBe('André silva');
    expect(replaceInValue('Cliente', 'cliente', 'Amigo')).toBe('Amigo');
    expect(replaceInValue('Ana', 'bia', 'x')).toBe('Ana');
    expect(replaceInValue('Ana', 'ana', 'x', { ignoreCase: false })).toBe('Ana');
    expect(replaceInValue('Anabela Ana', 'ana', 'Bia', { wholeWord: true })).toBe('Anabela Bia');
    expect(valueContainsTerm('Teste 1', 'teste')).toBe(true);
    expect(valueContainsTerm('', 'teste')).toBe(false);
  });

  it('mostra prévia, avisa quem fica vazio e aplica em todos', () => {
    let state = [
      { phone: '1', vars: { '1': 'Sr. João' } },
      { phone: '2', vars: { '1': 'sr.' } },
      { phone: '3', vars: { '1': 'Ana' } },
    ];
    const setContacts = vi.fn((fn) => { state = fn(state); });
    const onDone = vi.fn();
    render(<FindReplaceSection contacts={state} varKey="1" setContacts={setContacts} onDone={onDone} />);

    fireEvent.change(screen.getByLabelText('Procurar'), { target: { value: 'Sr.' } });
    expect(screen.getByText('2 valores contém "Sr."')).toBeInTheDocument();
    expect(screen.getByText(/1 ficarão vazios/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Substituir em 2/i }));
    expect(state.map(c => c.vars['1'])).toEqual(['João', '', 'Ana']);
    expect(onDone).toHaveBeenCalled();
  });
});

describe('Remoção individual com confirmação', () => {
  it('a lixeira abre o popup e só remove ao confirmar', () => {
    const removeContact = vi.fn();
    const contacts = [{ phone: '5511999990020', status: 'pending', vars: {} }];
    render(
      <ContactTable displayedContacts={contacts} filteredContacts={contacts} removeContact={removeContact}
        unblockContact={vi.fn()} setDisplayLimit={vi.fn()} setVariableFilters={vi.fn()} setContacts={vi.fn()} />
    );
    fireEvent.click(screen.getByTitle('Remover este contato'));
    expect(screen.getByText('Remover este contato?')).toBeInTheDocument();
    expect(removeContact).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: /Cancelar/i }));
    expect(screen.queryByText('Remover este contato?')).not.toBeInTheDocument();

    fireEvent.click(screen.getByTitle('Remover este contato'));
    fireEvent.click(screen.getByRole('button', { name: /Remover contato/i }));
    expect(removeContact).toHaveBeenCalledWith('5511999990020');
  });
});
