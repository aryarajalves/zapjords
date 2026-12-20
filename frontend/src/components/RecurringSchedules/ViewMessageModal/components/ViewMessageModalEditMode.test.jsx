import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ViewMessageModalEditMode from './ViewMessageModalEditMode';

vi.mock('../../../BulkSender/common/TemplatePreview', () => ({ default: () => null }));
vi.mock('../../../BulkSender/common/MediaHeaderUploader', () => ({
  default: ({ format }) => <div data-testid="media-header-uploader">Upload {format}</div>,
}));
vi.mock('../../TemplateSelectorDropdown', () => ({ default: () => null }));
vi.mock('../../../BulkSender/steps/ButtonActionsSection', () => ({ default: () => null }));
vi.mock('../../../BulkSender/steps/AbTestConfigSection', () => ({ default: () => null }));

const templates = [
  { name: 'tpl_marketing', category: 'MARKETING', components: [{ type: 'BODY', text: 'Oferta' }] },
  { name: 'tpl_utility', category: 'UTILITY', components: [{ type: 'BODY', text: 'Aviso' }] },
];

const baseProps = {
  templates,
  selectedTemplateName: 'tpl_marketing',
  setSelectedTemplateName: vi.fn(),
  selectedTemplateObj: templates[0],
  templateParams: {},
  setTemplateParams: vi.fn(),
  handleParamChange: vi.fn(),
  buttonActions: {},
  setButtonActions: vi.fn(),
  abortOnUtilityToMarketing: true,
  setAbortOnUtilityToMarketing: vi.fn(),
  funnels: [],
};

describe('ViewMessageModalEditMode - Proteção Utilidade -> Marketing', () => {
  it('oculta o card quando o template não é de Utilidade', () => {
    render(<ViewMessageModalEditMode {...baseProps} />);
    expect(screen.queryByTestId('recurring-edit-utility-guard-card')).not.toBeInTheDocument();
  });

  it('exibe switch explícito quando o template é de Utilidade e alterna estado ao clicar', () => {
    const onToggle = vi.fn();
    render(
      <ViewMessageModalEditMode
        {...baseProps}
        selectedTemplateName="tpl_utility"
        selectedTemplateObj={templates[1]}
        abortOnUtilityToMarketing={true}
        setAbortOnUtilityToMarketing={onToggle}
      />
    );
    const btn = screen.getByTestId('recurring-edit-utility-guard-toggle');
    expect(btn).toHaveAttribute('role', 'switch');
    expect(btn).toHaveAttribute('aria-checked', 'true');
    expect(btn).toHaveTextContent('Ativada');

    fireEvent.click(btn);
    expect(onToggle).toHaveBeenCalledWith(false);
  });

  it('no Teste A/B exibe apenas quando alguma variante for Utilidade', () => {
    const { rerender } = render(
      <ViewMessageModalEditMode
        {...baseProps}
        abTestEnabled={true}
        abVariants={[{ template_name: 'tpl_marketing' }]}
      />
    );
    expect(screen.queryByTestId('recurring-edit-utility-guard-card')).not.toBeInTheDocument();

    rerender(
      <ViewMessageModalEditMode
        {...baseProps}
        abTestEnabled={true}
        abVariants={[{ template_name: 'tpl_marketing' }, { template_name: 'tpl_utility' }]}
        abortOnUtilityToMarketing={false}
      />
    );
    const btn = screen.getByTestId('recurring-edit-utility-guard-toggle');
    expect(btn).toHaveAttribute('aria-checked', 'false');
    expect(btn).toHaveTextContent('Desativada');
  });

  it('renderiza MediaHeaderUploader quando o template possui cabeçalho de mídia no modo simples', () => {
    const videoTpl = {
      name: 'tpl_video',
      category: 'MARKETING',
      components: [{ type: 'HEADER', format: 'VIDEO' }, { type: 'BODY', text: 'Olha o vídeo' }],
    };
    render(
      <ViewMessageModalEditMode
        {...baseProps}
        templates={[...templates, videoTpl]}
        selectedTemplateName="tpl_video"
        selectedTemplateObj={videoTpl}
      />
    );
    expect(screen.getByTestId('media-header-uploader')).toHaveTextContent('Upload VIDEO');
  });
});
