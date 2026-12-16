import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import TriggerTabContent from './components/MappingsConfig/MappingItem/TriggerTabContent';

vi.mock('../../components/BulkSender/common/TemplatePreview', () => ({
  default: () => <div data-testid="whatsapp-template-preview">Mock WhatsApp Template Preview</div>
}));

vi.mock('./components/BussolaPdfPreviewModal', () => ({
  default: () => null
}));

describe('TriggerTabContent - Prévia do Template restrita ao WhatsApp', () => {
  const baseMapping = {
    id: 1,
    event_type: 'compra_aprovada',
    template_name: '',
    email_active: true,
    email_template_id: 10,
    email_subject: 'Bem-vindo ao curso'
  };

  const emailTemplates = [
    {
      id: 10,
      name: 'Boas vindas',
      subject: 'Bem-vindo ao curso',
      body_html: '<p>Olá!</p>'
    }
  ];

  it('não deve exibir prévia para e-mail marketing, mesmo com template de e-mail selecionado', () => {
    render(
      <TriggerTabContent
        mapping={baseMapping}
        mIndex={0}
        updateMapping={vi.fn()}
        templates={[]}
        funnels={[]}
        discoveredProducts={[]}
        platform="kiwify"
        allowedEvents={['compra_aprovada']}
        selectedTpl={null}
        templateButtons={[]}
        integrationId="kiwify_1"
        onGoToButtonsTab={vi.fn()}
        emailTemplates={emailTemplates}
      />
    );

    // Garante que NUNCA exibe 'Prévia do E-mail Marketing'
    expect(screen.queryByText('Prévia do E-mail Marketing')).not.toBeInTheDocument();
    expect(screen.queryByText(/Assunto:/i)).not.toBeInTheDocument();

    // Como não há template de WhatsApp selecionado, mostra o fallback padrão
    expect(screen.getByText('Nenhum template selecionado')).toBeInTheDocument();
    expect(screen.getByText('Selecione um template para ver a prévia')).toBeInTheDocument();
  });

  it('deve exibir a prévia apenas quando um template oficial do WhatsApp estiver selecionado', () => {
    const whatsappTemplate = {
      id: 99,
      name: 'template_oficial_waba',
      components: [{ type: 'BODY', text: 'Olá {{1}}' }]
    };

    render(
      <TriggerTabContent
        mapping={{ ...baseMapping, template_name: 'template_oficial_waba' }}
        mIndex={0}
        updateMapping={vi.fn()}
        templates={[whatsappTemplate]}
        funnels={[]}
        discoveredProducts={[]}
        platform="kiwify"
        allowedEvents={['compra_aprovada']}
        selectedTpl={whatsappTemplate}
        templateButtons={[]}
        integrationId="kiwify_1"
        onGoToButtonsTab={vi.fn()}
        emailTemplates={emailTemplates}
      />
    );

    // Deve exibir a prévia do WhatsApp
    expect(screen.getByTestId('whatsapp-template-preview')).toBeInTheDocument();
    expect(screen.getByText('template_oficial_waba')).toBeInTheDocument();
    // E não deve exibir prévia de e-mail
    expect(screen.queryByText('Prévia do E-mail Marketing')).not.toBeInTheDocument();
  });

  it('deve remover variáveis de header fantasma ao trocar de template com VIDEO para template apenas com BODY', () => {
    const updateMapping = vi.fn();
    const tplComVideo = {
      id: 101,
      name: 'template_com_video',
      components: [
        { type: 'HEADER', format: 'VIDEO' },
        { type: 'BODY', text: 'Olá {{1}}' }
      ]
    };
    const tplSemHeader = {
      id: 102,
      name: 'compra_aprovada_bussula02',
      components: [
        { type: 'BODY', text: 'Acesso {{1}} e {{2}}' }
      ]
    };

    render(
      <TriggerTabContent
        mapping={{
          ...baseMapping,
          template_id: 101,
          template_name: 'template_com_video',
          variables_mapping: [
            { type: 'header', key: '0', value: 'custom', custom_value: 'https://s3.exemplo.com/video.mp4' },
            { type: 'body', key: '1', value: 'link_cadastro' }
          ]
        }}
        mIndex={0}
        updateMapping={updateMapping}
        templates={[tplComVideo, tplSemHeader]}
        funnels={[]}
        discoveredProducts={[]}
        platform="kiwify"
        allowedEvents={['compra_aprovada']}
        selectedTpl={tplComVideo}
        templateButtons={[]}
        integrationId="kiwify_1"
        onGoToButtonsTab={vi.fn()}
        emailTemplates={[]}
      />
    );

    fireEvent.click(screen.getAllByText('template_com_video')[0]);
    fireEvent.click(screen.getByText('compra_aprovada_bussula02'));

    expect(updateMapping).toHaveBeenCalledWith(0, {
      template_id: '102',
      template_name: 'compra_aprovada_bussula02',
      variables_mapping: [{ type: 'body', key: '1', value: 'link_cadastro' }]
    });
  });

  it('deve remover header antigo ao trocar de template VIDEO para template IMAGE', () => {
    const updateMapping = vi.fn();
    const tplVideo = {
      id: 101,
      name: 'template_com_video',
      components: [
        { type: 'HEADER', format: 'VIDEO' },
        { type: 'BODY', text: 'Olá {{1}}' }
      ]
    };
    const tplImage = {
      id: 103,
      name: 'template_com_imagem',
      components: [
        { type: 'HEADER', format: 'IMAGE' },
        { type: 'BODY', text: 'Olá {{1}}' }
      ]
    };

    render(
      <TriggerTabContent
        mapping={{
          ...baseMapping,
          template_id: 101,
          template_name: 'template_com_video',
          variables_mapping: [
            { type: 'header', key: '0', value: 'custom', custom_value: 'https://s3.exemplo.com/video.mp4' },
            { type: 'body', key: '1', value: 'link_cadastro' }
          ]
        }}
        mIndex={0}
        updateMapping={updateMapping}
        templates={[tplVideo, tplImage]}
        funnels={[]}
        discoveredProducts={[]}
        platform="kiwify"
        allowedEvents={['compra_aprovada']}
        selectedTpl={tplVideo}
        templateButtons={[]}
        integrationId="kiwify_1"
        onGoToButtonsTab={vi.fn()}
        emailTemplates={[]}
      />
    );

    fireEvent.click(screen.getAllByText('template_com_video')[0]);
    fireEvent.click(screen.getByText('template_com_imagem'));

    expect(updateMapping).toHaveBeenCalledWith(0, {
      template_id: '103',
      template_name: 'template_com_imagem',
      variables_mapping: [{ type: 'body', key: '1', value: 'link_cadastro' }]
    });
  });
});

describe('TriggerTabContent - Template principal bloqueado com Teste A/B', () => {
  const renderWith = (mapping) => render(
    <TriggerTabContent
      mapping={mapping}
      mIndex={0}
      updateMapping={vi.fn()}
      templates={[{ id: 1, name: 'tpl_principal', components: [] }]}
      funnels={[]}
      discoveredProducts={[]}
      platform="kiwify"
      allowedEvents={['compra_aprovada']}
      selectedTpl={null}
      templateButtons={[]}
      integrationId="kiwify_1"
      onGoToButtonsTab={vi.fn()}
    />
  );

  it('desabilita o select de Template do WhatsApp e mostra aviso quando o A/B está ativo', () => {
    renderWith({
      id: 1,
      event_type: 'compra_aprovada',
      template_id: 1,
      template_name: 'tpl_principal',
      ab_test_config: { enabled: true, variants: [] },
    });
    expect(screen.getByTestId('main-template-ab-lock-hint')).toBeInTheDocument();
    const trigger = screen.getAllByText('tpl_principal')[0].closest('[aria-disabled]');
    expect(trigger).not.toBeNull();
    fireEvent.click(trigger);
    expect(screen.queryByPlaceholderText(/buscar/i)).not.toBeInTheDocument();
  });

  it('mantém o select liberado quando o A/B está desligado', () => {
    renderWith({ id: 1, event_type: 'compra_aprovada', template_id: 1, template_name: 'tpl_principal' });
    expect(screen.queryByTestId('main-template-ab-lock-hint')).not.toBeInTheDocument();
    expect(document.querySelector('[aria-disabled]')).toBeNull();
  });
});
