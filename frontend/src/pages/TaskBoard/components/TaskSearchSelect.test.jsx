import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';

import TaskSearchSelect from './TaskSearchSelect';

const options = [
  { value: '', label: 'Sem ferramenta' },
  { value: '1', label: 'AgentFlow' },
  { value: '2', label: 'ZapJords' },
];

describe('TaskSearchSelect', () => {
  it('mostra o rótulo do valor selecionado', () => {
    render(<TaskSearchSelect ariaLabel="Ferramenta" options={options} value="2" onChange={() => {}} />);
    expect(screen.getByRole('combobox', { name: 'Ferramenta' })).toHaveTextContent('ZapJords');
  });

  it('filtra as opções pelo texto digitado e seleciona', () => {
    const onChange = vi.fn();
    render(<TaskSearchSelect ariaLabel="Ferramenta" options={options} value="" onChange={onChange} />);
    fireEvent.click(screen.getByRole('combobox', { name: 'Ferramenta' }));
    fireEvent.change(screen.getByLabelText('Buscar Ferramenta'), { target: { value: 'agent' } });
    expect(screen.getAllByRole('option')).toHaveLength(1);
    fireEvent.click(screen.getByRole('option', { name: /AgentFlow/ }));
    expect(onChange).toHaveBeenCalledWith('1');
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument();
  });

  it('Enter seleciona o primeiro resultado filtrado', () => {
    const onChange = vi.fn();
    render(<TaskSearchSelect ariaLabel="Ferramenta" options={options} value="" onChange={onChange} />);
    fireEvent.click(screen.getByRole('combobox', { name: 'Ferramenta' }));
    const input = screen.getByLabelText('Buscar Ferramenta');
    fireEvent.change(input, { target: { value: 'zap' } });
    fireEvent.keyDown(input, { key: 'Enter' });
    expect(onChange).toHaveBeenCalledWith('2');
  });

  it('mostra mensagem quando nada corresponde', () => {
    render(<TaskSearchSelect ariaLabel="Ferramenta" options={options} value="" onChange={() => {}} />);
    fireEvent.click(screen.getByRole('combobox', { name: 'Ferramenta' }));
    fireEvent.change(screen.getByLabelText('Buscar Ferramenta'), { target: { value: 'xyz' } });
    expect(screen.getByText('Nenhum resultado')).toBeInTheDocument();
  });
});
