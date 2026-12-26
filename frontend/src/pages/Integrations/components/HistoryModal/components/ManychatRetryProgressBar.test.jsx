import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import ManychatRetryProgressBar from './ManychatRetryProgressBar';

describe('ManychatRetryProgressBar', () => {
  it('não renderiza quando não há progresso ativo ou quando pertence a outra integração', () => {
    const { container, rerender } = render(
      <ManychatRetryProgressBar progress={null} integrationId="int-1" />
    );
    expect(container.firstChild).toBeNull();

    rerender(
      <ManychatRetryProgressBar
        progress={{ integration_id: 'int-2', status: 'running', total: 100, processed: 10, remaining: 90, success: 8, failed: 2 }}
        integrationId="int-1"
      />
    );
    expect(container.firstChild).toBeNull();
  });

  it('exibe progresso em andamento com total, restantes, sucessos e falhas', () => {
    render(
      <ManychatRetryProgressBar
        progress={{ integration_id: 'int-1', status: 'running', total: 100, processed: 42, remaining: 58, success: 35, failed: 7 }}
        integrationId="int-1"
      />
    );

    expect(screen.getByText('Re-tentando ManyChat: 42 / 100 · Faltam 58')).toBeInTheDocument();
    expect(screen.getByText('35 ✓')).toBeInTheDocument();
    expect(screen.getByText('7 ✕')).toBeInTheDocument();
    expect(screen.getByText('42%')).toBeInTheDocument();
    expect(screen.queryByLabelText('Fechar barra de progresso ManyChat')).not.toBeInTheDocument();
  });

  it('exibe estado concluído e permite dispensar a barra ao clicar em fechar', () => {
    const onDismiss = vi.fn();
    render(
      <ManychatRetryProgressBar
        progress={{ integration_id: 'int-1', status: 'completed', total: 100, processed: 100, remaining: 0, success: 92, failed: 8 }}
        integrationId="int-1"
        onDismiss={onDismiss}
      />
    );

    expect(screen.getByText('Re-tentativa ManyChat concluída: 100 / 100')).toBeInTheDocument();
    expect(screen.getByText('100%')).toBeInTheDocument();

    const closeBtn = screen.getByLabelText('Fechar barra de progresso ManyChat');
    fireEvent.click(closeBtn);
    expect(onDismiss).toHaveBeenCalledTimes(1);
  });
});
