// @vitest-environment jsdom
import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ProductFilterMultiSelect, {
  formatProductFilterDisplay,
  parseProductFilterToArray,
} from './ProductFilterMultiSelect';

describe('ProductFilterMultiSelect', () => {
  const products = [
    'Bussola Astrologica',
    'Bússola Astrológica',
    'O timing da Lua',
  ];

  it('renderiza "Todos os Produtos / Grupos" quando o valor está vazio', () => {
    render(<ProductFilterMultiSelect value={null} onChange={vi.fn()} products={products} />);
    expect(screen.getByText('Todos os Produtos / Grupos')).toBeTruthy();
  });

  it('permite selecionar múltiplos produtos com lógica OU', () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <ProductFilterMultiSelect value={null} onChange={onChange} products={products} />
    );

    fireEvent.click(screen.getByText('Todos os Produtos / Grupos'));
    fireEvent.click(screen.getByText('Bussola Astrologica'));
    expect(onChange).toHaveBeenLastCalledWith('Bussola Astrologica');

    rerender(
      <ProductFilterMultiSelect
        value="Bussola Astrologica"
        onChange={onChange}
        products={products}
      />
    );

    fireEvent.click(screen.getByText('Bússola Astrológica'));
    expect(onChange).toHaveBeenLastCalledWith(
      JSON.stringify(['Bussola Astrologica', 'Bússola Astrológica'])
    );
  });

  it('permite filtrar produtos na busca e remover chip clicando no botão X', () => {
    const onChange = vi.fn();
    render(
      <ProductFilterMultiSelect
        value={JSON.stringify(['Bussola Astrologica', 'Bússola Astrológica'])}
        onChange={onChange}
        products={products}
      />
    );

    expect(screen.getByText('2 produtos selecionados (OU)')).toBeTruthy();

    fireEvent.click(screen.getByText('2 produtos selecionados (OU)'));
    const searchInput = screen.getByPlaceholderText('Filtrar produtos...');
    fireEvent.change(searchInput, { target: { value: 'timing' } });

    expect(screen.getByText('O timing da Lua')).toBeTruthy();

    fireEvent.click(screen.getByLabelText('Remover Bussola Astrologica'));
    expect(onChange).toHaveBeenLastCalledWith('Bússola Astrológica');
  });

  it('formata e faz parse corretamente para 0, 1 e múltiplos produtos', () => {
    expect(parseProductFilterToArray(null)).toEqual([]);
    expect(parseProductFilterToArray('Bússola Astrológica')).toEqual(['Bússola Astrológica']);
    expect(parseProductFilterToArray('["A","B"]')).toEqual(['A', 'B']);

    expect(formatProductFilterDisplay(null)).toBe('Todos os Produtos / Grupos');
    expect(formatProductFilterDisplay('Bússola Astrológica')).toBe('Bússola Astrológica');
    expect(formatProductFilterDisplay('["Bussola Astrologica","Bússola Astrológica"]')).toBe(
      'Bussola Astrologica ou Bússola Astrológica'
    );
  });
});
