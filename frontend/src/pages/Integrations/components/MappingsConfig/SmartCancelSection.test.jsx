import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import SmartCancelSection from './SmartCancelSection';

vi.mock('../SearchableSelect', () => ({
  default: ({ placeholder }) => <div data-testid="searchable-select">{placeholder}</div>,
}));

describe('SmartCancelSection', () => {
  it('inicia fechado por padrão e exibe resumo de eventos selecionados', () => {
    render(
      <SmartCancelSection
        mapping={{
          event_type: 'purchase_approved',
          cancel_pending_on_trigger: true,
          cancel_event_types: ['cart_abandoned', 'pix_generated'],
        }}
        mIndex={0}
        updateMapping={vi.fn()}
      />
    );

    expect(screen.getByTestId('smart-cancel-accordion-toggle')).toHaveAttribute('aria-expanded', 'false');
    expect(screen.getByText('2 eventos')).toBeInTheDocument();
    expect(screen.queryByTestId('smart-cancel-content')).not.toBeInTheDocument();
  });

  it('abre e fecha ao clicar no cabeçalho e não interfere no switch', () => {
    const updateMapping = vi.fn();
    render(
      <SmartCancelSection
        mapping={{
          event_type: 'purchase_approved',
          cancel_pending_on_trigger: true,
          cancel_event_types: [],
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    const header = screen.getByTestId('smart-cancel-accordion-toggle');
    fireEvent.click(header);
    expect(header).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByTestId('smart-cancel-content')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('smart-cancel-switch'));
    expect(updateMapping).toHaveBeenCalledWith(0, 'cancel_pending_on_trigger', false);
    expect(header).toHaveAttribute('aria-expanded', 'true');

    fireEvent.click(header);
    expect(header).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByTestId('smart-cancel-content')).not.toBeInTheDocument();
  });

  it('exibe dica quando aberto com a chave desligada', () => {
    render(
      <SmartCancelSection
        mapping={{
          event_type: 'purchase_approved',
          cancel_pending_on_trigger: false,
          cancel_event_types: [],
        }}
        mIndex={0}
        updateMapping={vi.fn()}
      />
    );

    fireEvent.click(screen.getByTestId('smart-cancel-accordion-toggle'));
    expect(screen.getByTestId('smart-cancel-disabled-hint')).toBeInTheDocument();
  });
});
