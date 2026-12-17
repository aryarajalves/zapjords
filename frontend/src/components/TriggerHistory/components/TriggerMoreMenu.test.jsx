import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';

import TriggerMoreMenu from './TriggerMoreMenu';
import TriggerActionButtons from './TriggerActionButtons';

const baseTrigger = { id: 7, status: 'completed', is_pinned: false, folder_id: null, template_name: 'tpl' };
const folders = [
  { id: 1, name: 'Black Friday', color: '#ff0000' },
  { id: 2, name: 'Alunos', color: '#00ff00' },
];

function setup(overrides = {}) {
  const props = {
    trigger: baseTrigger,
    folders,
    moveTriggerToFolder: vi.fn(),
    handleTogglePin: vi.fn(),
    onConfigureButtonActions: vi.fn(),
    canConfigureButtons: true,
    canDelete: true,
    handleDelete: vi.fn(),
    ...overrides,
  };
  render(<TriggerMoreMenu {...props} />);
  return props;
}

describe('TriggerMoreMenu', () => {
  it('começa fechado e abre o dropdown ao clicar em "Mais opções"', () => {
    setup();
    expect(screen.queryByTestId('trigger-more-menu')).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId('trigger-more-menu-btn'));
    expect(screen.getByTestId('trigger-more-menu')).toBeInTheDocument();
    expect(screen.getByText(/Configurar ações dos botões/i)).toBeInTheDocument();
    expect(screen.getByText(/Fixar no topo/i)).toBeInTheDocument();
    expect(screen.getByText(/Mover para pasta/i)).toBeInTheDocument();
    expect(screen.getByText(/Excluir do histórico/i)).toBeInTheDocument();
  });

  it('fixar chama handleTogglePin e fecha o menu', () => {
    const props = setup();
    fireEvent.click(screen.getByTestId('trigger-more-menu-btn'));
    fireEvent.click(screen.getByText(/Fixar no topo/i));
    expect(props.handleTogglePin).toHaveBeenCalledWith(7);
    expect(screen.queryByTestId('trigger-more-menu')).not.toBeInTheDocument();
  });

  it('mostra "Desafixar do topo" quando já está fixado', () => {
    setup({ trigger: { ...baseTrigger, is_pinned: true } });
    fireEvent.click(screen.getByTestId('trigger-more-menu-btn'));
    expect(screen.getByText(/Desafixar do topo/i)).toBeInTheDocument();
  });

  it('configurar botões chama o callback com o disparo', () => {
    const props = setup();
    fireEvent.click(screen.getByTestId('trigger-more-menu-btn'));
    fireEvent.click(screen.getByText(/Configurar ações dos botões/i));
    expect(props.onConfigureButtonActions).toHaveBeenCalledWith(baseTrigger);
  });

  it('mover para pasta expande a lista e move para a pasta escolhida', () => {
    const props = setup();
    fireEvent.click(screen.getByTestId('trigger-more-menu-btn'));
    fireEvent.click(screen.getByText(/Mover para pasta/i));
    fireEvent.click(screen.getByText('Alunos'));
    expect(props.moveTriggerToFolder).toHaveBeenCalledWith(7, 2);
  });

  it('exibe "Remover da pasta" quando o disparo já está em uma pasta', () => {
    const props = setup({ trigger: { ...baseTrigger, folder_id: 1, folder: folders[0] } });
    fireEvent.click(screen.getByTestId('trigger-more-menu-btn'));
    fireEvent.click(screen.getByText(/Pasta: Black Friday/i));
    fireEvent.click(screen.getByText(/Remover da pasta/i));
    expect(props.moveTriggerToFolder).toHaveBeenCalledWith(7, null);
  });

  it('excluir aciona handleDelete (que abre o popup de confirmação)', () => {
    const props = setup();
    fireEvent.click(screen.getByTestId('trigger-more-menu-btn'));
    fireEvent.click(screen.getByText(/Excluir do histórico/i));
    expect(props.handleDelete).toHaveBeenCalledWith(7);
  });

  it('não mostra "Excluir" para quem não é super_admin', () => {
    setup({ canDelete: false });
    fireEvent.click(screen.getByTestId('trigger-more-menu-btn'));
    expect(screen.queryByText(/Excluir do histórico/i)).not.toBeInTheDocument();
  });

  it('fecha com ESC e ao clicar fora (dropdown pequeno)', () => {
    setup();
    fireEvent.click(screen.getByTestId('trigger-more-menu-btn'));
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByTestId('trigger-more-menu')).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId('trigger-more-menu-btn'));
    const backdrop = document.querySelector('.fixed.inset-0');
    fireEvent.click(backdrop);
    expect(screen.queryByTestId('trigger-more-menu')).not.toBeInTheDocument();
  });
});

describe('TriggerActionButtons - redução de botões', () => {
  it('mantém só o botão de fluxo visível e agrupa o resto em "Mais opções"', () => {
    render(
      <table><tbody><tr>
        <TriggerActionButtons
          triggerWithActions={{
            ...baseTrigger,
            funnel_id: 1,
            execution_history: [{ node_id: 'n1' }],
            onConfigureButtonActions: vi.fn(),
          }}
          handleViewPipeline={vi.fn()}
          handleTogglePin={vi.fn()}
          moveTriggerToFolder={vi.fn()}
          folders={folders}
          handleDelete={vi.fn()}
          user={{ role: 'super_admin' }}
        />
      </tr></tbody></table>
    );
    expect(screen.getByTitle('Ver Fluxo de Automação Visual')).toBeInTheDocument();
    expect(screen.getByTestId('trigger-more-menu-btn')).toBeInTheDocument();
    expect(screen.queryByTitle('Configurar Ações dos Botões')).not.toBeInTheDocument();
    expect(screen.queryByTitle('Mover para uma pasta')).not.toBeInTheDocument();
  });
});
