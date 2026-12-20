import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import React from 'react';
import Sidebar from './Sidebar';

vi.mock('react-icons/fi', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
  };
});

vi.mock('./ClientSelector', () => ({
  default: ({ onCreateClick }) => (
    <div data-testid="client-selector">
      <button onClick={onCreateClick}>Criar Cliente</button>
    </div>
  ),
}));

vi.mock('./ConfirmModal', () => ({
  default: ({ isOpen, onConfirm, onClose, title }) =>
    isOpen ? (
      <div data-testid="confirm-modal">
        <span>{title}</span>
        <button data-testid="modal-confirm" onClick={onConfirm}>Confirmar</button>
        <button data-testid="modal-cancel" onClick={onClose}>Cancelar</button>
      </div>
    ) : null,
}));

vi.mock('../contexts/ClientContext', () => ({
  useClient: () => ({ activeClient: { id: 1, name: 'TestClient' } }),
}));

const baseProps = {
  activeView: 'bulk_sender',
  onViewChange: vi.fn(),
  onLogout: vi.fn(),
  onSettings: vi.fn(),
  user: { role: 'super_admin' },
  clientName: 'Acme Corp',
  onClientCreate: vi.fn(),
  appBranding: { name: 'ZapVoice', logo: null, logoSize: 'medium' },
};

describe('Sidebar', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renderiza o nome do app', () => {
    render(<Sidebar {...baseProps} />);
    expect(screen.getByText('ZapVoice')).toBeInTheDocument();
  });

  it('exibe o nome do cliente', () => {
    render(<Sidebar {...baseProps} />);
    expect(screen.getByText(/Acme Corp/i)).toBeInTheDocument();
  });

  it('renderiza ClientSelector', () => {
    render(<Sidebar {...baseProps} />);
    expect(screen.getByTestId('client-selector')).toBeInTheDocument();
  });

  it('exibe item de menu "Gestão de Usuários" apenas para super_admin', () => {
    render(<Sidebar {...baseProps} user={{ role: 'super_admin' }} />);
    expect(screen.getByText('Gestão de Usuários')).toBeInTheDocument();
  });

  it('oculta "Gestão de Usuários" para role=user', () => {
    render(<Sidebar {...baseProps} user={{ role: 'user' }} />);
    expect(screen.queryByText('Gestão de Usuários')).not.toBeInTheDocument();
  });

  it('oculta itens premium para role=user', () => {
    render(<Sidebar {...baseProps} user={{ role: 'user' }} />);
    expect(screen.queryByText('Disparo em Massa')).not.toBeInTheDocument();
    expect(screen.queryByText('Meus Funis')).not.toBeInTheDocument();
  });

  it('exibe todos os itens para super_admin incluindo o botão unificado Servidor e Logs', () => {
    const onViewChange = vi.fn();
    render(<Sidebar {...baseProps} onViewChange={onViewChange} user={{ role: 'super_admin' }} />);
    expect(screen.getByText('Disparo em Massa')).toBeInTheDocument();
    expect(screen.getByText('Meus Funis')).toBeInTheDocument();
    expect(screen.getByText('Histórico')).toBeInTheDocument();
    expect(screen.getByText('Servidor e Logs')).toBeInTheDocument();
    expect(screen.queryByText('Infraestrutura')).not.toBeInTheDocument();
    expect(screen.queryByText('Backup Banco')).not.toBeInTheDocument();
    expect(screen.queryByText('Visualizador de Logs')).not.toBeInTheDocument();
    expect(screen.queryByText('Teste de Escala')).not.toBeInTheDocument();
    expect(screen.queryByText('Automação Instagram')).not.toBeInTheDocument();
    expect(screen.queryByText('Monitoramento')).not.toBeInTheDocument();

    fireEvent.click(screen.getByText('Servidor e Logs'));
    expect(onViewChange).toHaveBeenCalledWith('server_logs');
  });

  it('exibe a categoria "Criação de Páginas" apenas com Leads Quentes e sem Página de Captura nem Checkout Prepopulado', () => {
    render(<Sidebar {...baseProps} user={{ role: 'super_admin' }} />);
    expect(screen.getByText('Criação de Páginas')).toBeInTheDocument();
    expect(screen.getByText('Leads Quentes')).toBeInTheDocument();
    expect(screen.queryByText('Checkout Prepopulado')).not.toBeInTheDocument();
    expect(screen.queryByText('Página de Captura')).not.toBeInTheDocument();
  });

  it('exibe o item de menu E-mail Marketing para super_admin', () => {
    render(<Sidebar {...baseProps} user={{ role: 'super_admin' }} />);
    expect(screen.getByText('E-mail Marketing')).toBeInTheDocument();
  });

  it('chama onViewChange ao clicar em item de menu', () => {
    const onViewChange = vi.fn();
    render(<Sidebar {...baseProps} onViewChange={onViewChange} />);
    fireEvent.click(screen.getByText('Meus Funis'));
    expect(onViewChange).toHaveBeenCalledWith('funnels');
  });

  it('abre modal de confirmação ao clicar em logout', () => {
    render(<Sidebar {...baseProps} />);
    const logoutBtn = screen.getByText(/sair/i);
    fireEvent.click(logoutBtn);
    expect(screen.getByTestId('confirm-modal')).toBeInTheDocument();
    expect(screen.getByText('Sair do Sistema')).toBeInTheDocument();
  });

  it('chama onLogout ao confirmar logout', () => {
    const onLogout = vi.fn();
    render(<Sidebar {...baseProps} onLogout={onLogout} />);
    fireEvent.click(screen.getByText(/sair/i));
    fireEvent.click(screen.getByTestId('modal-confirm'));
    expect(onLogout).toHaveBeenCalledTimes(1);
  });

  it('renderiza logo customizada quando fornecida', () => {
    render(
      <Sidebar
        {...baseProps}
        appBranding={{ name: 'MyApp', logo: 'https://example.com/logo.png', logoSize: 'large' }}
      />
    );
    const img = screen.getByRole('img');
    expect(img).toHaveAttribute('src', 'https://example.com/logo.png');
  });

  it('usa primeira letra do app name quando sem logo', () => {
    render(<Sidebar {...baseProps} appBranding={{ name: 'ZapVoice', logo: null }} />);
    expect(screen.getByText('Z')).toBeInTheDocument();
  });

  it('renderiza backdrop e botão de fechar quando isOpenMobile for true', () => {
    const onCloseMobile = vi.fn();
    render(<Sidebar {...baseProps} isOpenMobile={true} onCloseMobile={onCloseMobile} />);
    expect(screen.getByTestId('mobile-sidebar-backdrop')).toBeInTheDocument();
    expect(screen.getByTestId('close-mobile-sidebar-btn')).toBeInTheDocument();
  });

  it('chama onCloseMobile ao clicar no botão de fechar do mobile', () => {
    const onCloseMobile = vi.fn();
    render(<Sidebar {...baseProps} isOpenMobile={true} onCloseMobile={onCloseMobile} />);
    fireEvent.click(screen.getByTestId('close-mobile-sidebar-btn'));
    expect(onCloseMobile).toHaveBeenCalledTimes(1);
  });

  it('chama onCloseMobile ao clicar no backdrop do mobile', () => {
    const onCloseMobile = vi.fn();
    render(<Sidebar {...baseProps} isOpenMobile={true} onCloseMobile={onCloseMobile} />);
    fireEvent.click(screen.getByTestId('mobile-sidebar-backdrop'));
    expect(onCloseMobile).toHaveBeenCalledTimes(1);
  });

  it('chama onCloseMobile além de onViewChange ao selecionar um item de menu no mobile', () => {
    const onCloseMobile = vi.fn();
    const onViewChange = vi.fn();
    render(
      <Sidebar
        {...baseProps}
        isOpenMobile={true}
        onCloseMobile={onCloseMobile}
        onViewChange={onViewChange}
      />
    );
    fireEvent.click(screen.getByText('Meus Funis'));
    expect(onViewChange).toHaveBeenCalledWith('funnels');
    expect(onCloseMobile).toHaveBeenCalledTimes(1);
  });

  it('chama onCloseMobile ao clicar em configurações', () => {
    const onCloseMobile = vi.fn();
    const onSettings = vi.fn();
    render(
      <Sidebar
        {...baseProps}
        isOpenMobile={true}
        onCloseMobile={onCloseMobile}
        onSettings={onSettings}
      />
    );
    fireEvent.click(screen.getByText('Configurações'));
    expect(onCloseMobile).toHaveBeenCalledTimes(1);
    expect(onSettings).toHaveBeenCalledTimes(1);
  });

  it('marca o botão ativo com data-active e aria-current e rola a barra lateral até ele', () => {
    const scrollIntoViewMock = vi.fn();
    Element.prototype.scrollIntoView = scrollIntoViewMock;

    const { rerender } = render(<Sidebar {...baseProps} activeView="funnels" />);
    const funnelsBtn = screen.getByTestId('nav-item-funnels');
    expect(funnelsBtn).toHaveAttribute('data-active', 'true');
    expect(funnelsBtn).toHaveAttribute('aria-current', 'page');
    expect(scrollIntoViewMock).toHaveBeenCalledWith({ block: 'center', behavior: 'smooth' });

    scrollIntoViewMock.mockClear();
    rerender(<Sidebar {...baseProps} activeView="log_viewer" />);
    const serverLogsBtn = screen.getByTestId('nav-item-server_logs');
    expect(serverLogsBtn).toHaveAttribute('data-active', 'true');
    expect(serverLogsBtn).toHaveAttribute('aria-current', 'page');
    expect(funnelsBtn).not.toHaveAttribute('data-active');
    expect(scrollIntoViewMock).toHaveBeenCalledTimes(1);
    expect(scrollIntoViewMock.mock.instances[0]).toBe(serverLogsBtn);
  });
});
