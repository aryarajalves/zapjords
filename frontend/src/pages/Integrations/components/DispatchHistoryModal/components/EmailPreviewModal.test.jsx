import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import EmailPreviewModal from './EmailPreviewModal';
import DispatchTableRow from './DispatchTableRow';

describe('EmailPreviewModal', () => {
  const fullEmailItem = {
    id: 42,
    contact_name: 'Claudia Guedes',
    contact_phone: '5521988323274',
    template_name: 'E-mail: Compra Aprovada - Bussola',
    scheduled_time: '2026-12-30T14:49:07Z',
    sent_as: 'EMAIL',
    processed_data: {
      email_to: 'claudia@exemplo.com',
      email_template_name: 'Compra Aprovada - Bussola',
      email_subject_rendered: 'Seu acesso chegou, Claudia!',
      email_body_html_rendered: '<h1>Olá Claudia</h1><p>Seu acesso está liberado.</p>',
    },
  };

  it('renderiza metadados e iframe sandboxed com srcDoc no modo Visual', () => {
    render(<EmailPreviewModal isOpen={true} onClose={vi.fn()} item={fullEmailItem} />);

    expect(screen.getByText('Prévia do E-mail Disparado')).toBeInTheDocument();
    expect(screen.getByText('Claudia Guedes <claudia@exemplo.com>')).toBeInTheDocument();
    expect(screen.getByText('Seu acesso chegou, Claudia!')).toBeInTheDocument();

    const iframe = screen.getByTitle('Prévia HTML do e-mail disparado');
    expect(iframe).toHaveAttribute('sandbox', '');
    expect(iframe).toHaveAttribute('srcdoc', '<h1>Olá Claudia</h1><p>Seu acesso está liberado.</p>');
  });

  it('alterna para a visualização de código HTML ao clicar em HTML', () => {
    render(<EmailPreviewModal isOpen={true} onClose={vi.fn()} item={fullEmailItem} />);

    fireEvent.click(screen.getByRole('button', { name: /HTML/i }));
    expect(screen.getByText('<h1>Olá Claudia</h1><p>Seu acesso está liberado.</p>')).toBeInTheDocument();
    expect(screen.queryByTitle('Prévia HTML do e-mail disparado')).not.toBeInTheDocument();
  });

  it('não fecha ao clicar no backdrop, mas fecha via ESC e botão Fechar', () => {
    const onClose = vi.fn();
    render(<EmailPreviewModal isOpen={true} onClose={onClose} item={fullEmailItem} />);

    const dialog = screen.getByRole('dialog');
    fireEvent.click(dialog);
    expect(onClose).not.toHaveBeenCalled();

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: /^Fechar$/i }));
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it('exibe mensagem informativa para e-mails antigos sem HTML salvo', () => {
    const legacyEmailItem = {
      id: 43,
      contact_name: 'Guilherme Marques',
      contact_phone: '5521999252800',
      template_name: 'E-mail: Compra Aprovada - Bussola',
      sent_as: 'EMAIL',
      processed_data: {
        email: 'guilherme@exemplo.com',
      },
    };

    render(<EmailPreviewModal isOpen={true} onClose={vi.fn()} item={legacyEmailItem} />);

    expect(screen.getByText(/Conteúdo HTML não disponível para este envio antigo/i)).toBeInTheDocument();
    expect(screen.getByText(/Não registrado neste disparo antigo/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /HTML/i })).not.toBeInTheDocument();
  });
});

describe('DispatchTableRow botão Ver E-mail', () => {
  const baseProps = {
    selectedDispatchIds: [],
    handleToggleSelectDispatch: vi.fn(),
    setSelectedDispatch: vi.fn(),
    setIsPipelineModalOpen: vi.fn(),
    handlePlayDispatch: vi.fn(),
    isPlaying: {},
    setConfirmDeleteDispatch: vi.fn(),
    isCancelling: {},
    fetchChildren: vi.fn(),
  };

  it('exibe botão Ver E-mail para disparos EMAIL e aciona onOpenEmailPreview', () => {
    const onOpenEmailPreview = vi.fn();
    const emailItem = {
      id: 901,
      contact_name: 'Claudia Guedes',
      contact_phone: '5521988323274',
      event_type: 'compra_aprovada',
      sent_as: 'EMAIL',
      template_name: 'E-mail: Compra Aprovada',
      status: 'completed',
      total_sent: 1,
      total_delivered: 1,
      total_failed: 0,
    };

    render(
      <table>
        <tbody>
          <DispatchTableRow {...baseProps} item={emailItem} onOpenEmailPreview={onOpenEmailPreview} />
        </tbody>
      </table>
    );

    const btn = screen.getByRole('button', { name: /Ver E-mail/i });
    fireEvent.click(btn);
    expect(onOpenEmailPreview).toHaveBeenCalledWith(emailItem);
  });

  it('não exibe botão Ver E-mail para disparos que não são EMAIL', () => {
    const waItem = {
      id: 902,
      contact_name: 'Cliente WhatsApp',
      contact_phone: '5521999999999',
      event_type: 'compra_aprovada',
      sent_as: 'TEMPLATE',
      template_name: 'boas_vindas',
      status: 'completed',
      total_sent: 1,
      total_delivered: 1,
      total_failed: 0,
    };

    render(
      <table>
        <tbody>
          <DispatchTableRow {...baseProps} item={waItem} onOpenEmailPreview={vi.fn()} />
        </tbody>
      </table>
    );

    expect(screen.queryByRole('button', { name: /Ver E-mail/i })).not.toBeInTheDocument();
  });
});
