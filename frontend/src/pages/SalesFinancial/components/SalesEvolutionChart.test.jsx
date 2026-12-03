import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import SalesEvolutionChart from './SalesEvolutionChart';

vi.mock('recharts', async () => {
  const actual = await vi.importActual('recharts');
  return {
    ...actual,
    ResponsiveContainer: ({ children }) => (
      <div data-testid="mock-responsive-container" style={{ width: 800, height: 300 }}>
        {children}
      </div>
    ),
  };
});

describe('SalesEvolutionChart', () => {
  const sampleSeries = [
    {
      period: '2026-11',
      total_revenue: 1500,
      total_sales: 3,
      by_product: {
        'Bússola Astrológica': { revenue: 1000, sales_count: 2 },
        'Timing da Lua': { revenue: 500, sales_count: 1 },
      },
    },
    {
      period: '2026-12',
      total_revenue: 700,
      total_sales: 2,
      by_product: {
        'Bússola Astrológica': { revenue: 500, sales_count: 1 },
        Outros: { revenue: 200, sales_count: 1 },
      },
    },
  ];
  const sampleProducts = ['Bússola Astrológica', 'Timing da Lua', 'Outros'];

  it('renderiza título, legenda com produtos e estado vazio quando não há séries', () => {
    const { rerender } = render(
      <SalesEvolutionChart chartSeries={[]} chartProducts={[]} periodType="monthly" />
    );
    expect(screen.getByText('Evolução de Vendas por Produto')).toBeInTheDocument();
    expect(screen.getByText(/Nenhuma venda registrada no período selecionado/i)).toBeInTheDocument();

    rerender(
      <SalesEvolutionChart chartSeries={sampleSeries} chartProducts={sampleProducts} periodType="monthly" />
    );
    expect(screen.getByRole('button', { name: 'Bússola Astrológica' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Timing da Lua' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Outros' })).toBeInTheDocument();
    expect(screen.getByTestId('mock-responsive-container')).toBeInTheDocument();
  });

  it('alterna entre Faturamento (R$) e Quantidade pelos botões de métrica', () => {
    render(
      <SalesEvolutionChart chartSeries={sampleSeries} chartProducts={sampleProducts} periodType="monthly" />
    );

    const revBtn = screen.getByRole('button', { name: /Faturamento \(R\$\)/i });
    const qtyBtn = screen.getByRole('button', { name: /Quantidade/i });

    expect(revBtn.className).toContain('bg-blue-600');
    fireEvent.click(qtyBtn);
    expect(qtyBtn.className).toContain('bg-blue-600');
    expect(revBtn.className).not.toContain('bg-blue-600');
  });

  it('permite clicar na legenda para ocultar e reativar um produto específico', () => {
    render(
      <SalesEvolutionChart chartSeries={sampleSeries} chartProducts={sampleProducts} periodType="monthly" />
    );

    const chip = screen.getByRole('button', { name: 'Timing da Lua' });
    expect(chip.className).not.toContain('line-through');

    fireEvent.click(chip);
    expect(chip.className).toContain('line-through');

    fireEvent.click(chip);
    expect(chip.className).not.toContain('line-through');
  });
});
