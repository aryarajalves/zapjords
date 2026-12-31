import React, { useState } from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import MappingItemHeader from './MappingItem/MappingItemHeader';
import MappingsConfig from './index';

vi.mock('../../../../AuthContext', () => ({
  fetchWithAuth: vi.fn(),
}));

vi.mock('react-hot-toast', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

describe('MappingItemHeader botão fixar gatilho', () => {
  it('aciona onTogglePin ao clicar no botão de fixar e exibe badge Fixado quando fixado', () => {
    const onTogglePin = vi.fn();
    const mapping = {
      id: 1,
      event_type: 'compra_aprovada',
      is_active: true,
      is_pinned: true,
    };

    render(
      <MappingItemHeader
        mapping={mapping}
        mIndex={5}
        isExpanded={false}
        toggleMapping={vi.fn()}
        updateMapping={vi.fn()}
        removeMapping={vi.fn()}
        onTogglePin={onTogglePin}
        templates={[]}
      />
    );

    expect(screen.getByText('Fixado')).toBeInTheDocument();
    const pinBtn = screen.getByRole('button', { name: /Desafixar gatilho do topo/i });
    fireEvent.click(pinBtn);
    expect(onTogglePin).toHaveBeenCalledWith(5);
  });
});

describe('MappingsConfig ordenação de gatilhos fixados', () => {
  it('move o gatilho #6 fixado para aparecer na frente na página 1', () => {
    const Wrapper = () => {
      const [formData, setFormData] = useState({
        platform: 'hotmart',
        mappings: Array.from({ length: 6 }, (_, idx) => ({
          id: 1700000000000 + idx,
          event_type: 'compra_aprovada',
          product_name: idx === 5 ? 'O Timing da Lua' : `Produto ${idx + 1}`,
          is_active: true,
          is_pinned: false,
          pinned_at: null,
          variables_mapping: [],
        })),
      });

      return (
        <MappingsConfig
          formData={formData}
          setFormData={setFormData}
          templates={[]}
          funnels={[]}
          chatwootLabels={[]}
          setIsMappingGuideOpen={vi.fn()}
          discoveredProducts={[]}
          existingInternalTags={[]}
          emailTemplates={[]}
          emailFunnels={[]}
        />
      );
    };

    render(<Wrapper />);

    // Inicialmente o #6 está na página 2 (não visível na página 1 com pageSize=5)
    expect(screen.queryByText(/Gatilho #6: Compra Aprovada \(O Timing da Lua\)/i)).not.toBeInTheDocument();

    // Vai para página 2 e fixa o gatilho #6
    fireEvent.click(screen.getByRole('button', { name: '2' }));
    expect(screen.getByText(/Gatilho #6: Compra Aprovada \(O Timing da Lua\)/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Fixar gatilho no topo/i }));

    // Deve voltar para página 1 automaticamente e exibir o #6 primeiro
    expect(screen.getByText(/Gatilho #6: Compra Aprovada \(O Timing da Lua\)/i)).toBeInTheDocument();
    expect(screen.getByText('Fixado')).toBeInTheDocument();
  });
});
