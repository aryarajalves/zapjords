import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import HistoryWhatsappDeliveryStatus from '../HistoryWhatsappDeliveryStatus';

describe('HistoryWhatsappDeliveryStatus', () => {
  it('marca envio do Teste de Escala como simulado, sem "Chegou no Privado"', () => {
    render(
      <HistoryWhatsappDeliveryStatus
        delivery={{
          status: 'simulated', simulated: true, delivered: false, ab_variant: 'B',
          simulated_outcome: 'delivered', template_name: 'compra_aprovada_bussola02',
          label: 'Envio simulado pelo Teste de Escala (resultado fictício: entregue)',
        }}
      />
    );
    expect(screen.getByText('Simulado · não enviado à Meta')).toBeTruthy();
    expect(screen.getByTestId('webhook-simulated-note')).toBeTruthy();
    expect(screen.getByText('Variante B')).toBeTruthy();
    expect(screen.queryByText(/Chegou no Privado/)).toBeNull();
  });

  it('mantém "Chegou no Privado" para envio real entregue', () => {
    render(<HistoryWhatsappDeliveryStatus delivery={{ status: 'delivered', delivered: true, label: 'Template entregue no privado' }} />);
    expect(screen.getByText('Chegou no Privado ✓✓')).toBeTruthy();
    expect(screen.queryByTestId('webhook-simulated-note')).toBeNull();
  });
});
