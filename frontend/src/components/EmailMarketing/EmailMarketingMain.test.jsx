import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import EmailMarketingMain from './EmailMarketingMain';

vi.mock('./EmailBulkTab', () => ({ default: () => <div data-testid="tab-bulk">Bulk</div> }));
vi.mock('./EmailFunnels', () => ({ default: () => <div data-testid="tab-funnels">Funnels</div> }));
vi.mock('./EmailInboundTab', () => ({ default: () => <div data-testid="tab-inbound">Inbound</div> }));
vi.mock('./EmailTemplatesTab', () => ({ default: () => <div data-testid="tab-templates">Templates</div> }));
vi.mock('./EmailConfigTab', () => ({ default: () => <div data-testid="tab-config">Config</div> }));
vi.mock('./EmailHistoryTab', () => ({ default: () => <div data-testid="tab-history">History</div> }));

describe('EmailMarketingMain', () => {
  it('exibe apenas as 3 primeiras abas e o botão Mais Opções', () => {
    render(<EmailMarketingMain />);

    expect(screen.getByRole('button', { name: /Disparo em Massa/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Funis de E-mail/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Respostas Recebidas/i })).toBeInTheDocument();
    expect(screen.getByTestId('email-tabs-more-btn')).toHaveTextContent('Mais Opções');

    expect(screen.queryByRole('menuitem', { name: /Templates/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: /Provedores \/ SMTP/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: /Histórico/i })).not.toBeInTheDocument();
  });

  it('abre o dropdown em portal, navega para Templates/Provedores/Histórico e fecha com ESC', () => {
    render(<EmailMarketingMain />);

    const moreBtn = screen.getByTestId('email-tabs-more-btn');
    fireEvent.click(moreBtn);
    expect(screen.getByTestId('email-tabs-more-menu')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('menuitem', { name: /Templates/i }));
    expect(screen.getByTestId('tab-templates')).toBeInTheDocument();
    expect(screen.queryByTestId('email-tabs-more-menu')).not.toBeInTheDocument();
    expect(moreBtn).toHaveTextContent('Mais Opções · Templates');

    fireEvent.click(moreBtn);
    fireEvent.click(screen.getByRole('menuitem', { name: /Provedores \/ SMTP/i }));
    expect(screen.getByTestId('tab-config')).toBeInTheDocument();

    fireEvent.click(moreBtn);
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByTestId('email-tabs-more-menu')).not.toBeInTheDocument();
  });
});
