import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import McpFallbackEmailSection from './McpFallbackEmailSection';
import McpActionFallbackSection from './McpActionFallbackSection';
import McpFallbackTemplateSection from './McpFallbackTemplateSection';

describe('McpFallbackEmailSection', () => {
  const emailTemplates = [
    { id: 10, name: 'Boas-vindas Conta Existente', subject: 'Seu novo curso foi liberado!' },
    { id: 20, name: 'Upgrade Bússola', subject: 'Atualizamos seu acesso na Bússola' },
  ];

  it('exibe seletor de template de e-mail alternativo e dica de password_or_hint', () => {
    const updateMapping = vi.fn();
    render(
      <McpFallbackEmailSection
        mapping={{ mcp_fallback_email_template_id: null, mcp_fallback_email_subject: '' }}
        mIndex={0}
        updateMapping={updateMapping}
        emailTemplates={emailTemplates}
        activeMcpActions={[{ output_prefix: 'comunidade', tool_name: 'create_student' }]}
      />
    );

    expect(screen.getByText(/Template Alternativo de E-mail Marketing/i)).toBeInTheDocument();
    expect(screen.getByText(/\{\{comunidade\.password_or_hint\}\}/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Assunto do e-mail alternativo MCP/i)).toBeDisabled();
  });

  it('permite editar o assunto alternativo quando há template de e-mail selecionado', () => {
    const updateMapping = vi.fn();
    render(
      <McpFallbackEmailSection
        mapping={{ mcp_fallback_email_template_id: 10, mcp_fallback_email_subject: '' }}
        mIndex={1}
        updateMapping={updateMapping}
        emailTemplates={emailTemplates}
        activeMcpActions={[{ output_prefix: 'comunidade', tool_name: 'create_student' }]}
      />
    );

    const subjectInput = screen.getByLabelText(/Assunto do e-mail alternativo MCP/i);
    expect(subjectInput).not.toBeDisabled();
    fireEvent.change(subjectInput, { target: { value: 'Acesso liberado!' } });
    expect(updateMapping).toHaveBeenCalledWith(1, 'mcp_fallback_email_subject', 'Acesso liberado!');
  });
});

describe('McpActionFallbackSection - password_hint e default_login_url', () => {
  it('atualiza password_hint e default_login_url no fallback da ação MCP', () => {
    const onActionChange = vi.fn();
    render(
      <McpActionFallbackSection
        action={{
          server_id: 1,
          tool_name: 'create_student',
          output_prefix: 'comunidade',
          on_already_exists: {
            enabled: true,
            tool_name: 'grant_course_access',
            arguments: { email: '{{email}}' },
            password_hint: '',
            default_login_url: '',
          },
        }}
        idx={0}
        availableTools={[{ name: 'grant_course_access', inputSchema: { properties: {} } }]}
        onActionChange={onActionChange}
      />
    );

    const hintInput = screen.getByLabelText(/Texto de senha quando conta já existe na ação 1/i);
    fireEvent.change(hintInput, { target: { value: 'Use sua senha já cadastrada' } });
    expect(onActionChange).toHaveBeenCalledWith(0, {
      on_already_exists: expect.objectContaining({
        password_hint: 'Use sua senha já cadastrada',
      }),
    });

    const urlInput = screen.getByLabelText(/Link de acesso fallback da ação 1/i);
    fireEvent.change(urlInput, { target: { value: 'https://comunidade.site.com/login' } });
    expect(onActionChange).toHaveBeenCalledWith(0, {
      on_already_exists: expect.objectContaining({
        default_login_url: 'https://comunidade.site.com/login',
      }),
    });
  });
});

describe('McpFallbackTemplateSection - visibilidade condicionada à caixinha de fallback', () => {
  const templates = [{ id: 1, name: 'tpl_whatsapp', components: [] }];
  const emailTemplates = [{ id: 10, name: 'E-mail Fallback', subject: 'Assunto' }];

  it('oculta templates alternativos de WhatsApp e E-mail quando a caixinha da ação ativa está desmarcada', () => {
    const actionWithFallback = { enabled: true, tool_name: 'create_student', on_already_exists: { enabled: true } };
    const actionWithoutFallback = { enabled: true, tool_name: 'criar_usuario', on_already_exists: { enabled: false } };

    render(
      <McpFallbackTemplateSection
        mapping={{
          mcp_actions: [actionWithFallback, actionWithoutFallback],
          mcp_fallback_template_id: 1,
          mcp_fallback_email_template_id: 10,
        }}
        mIndex={0}
        updateMapping={vi.fn()}
        templates={templates}
        emailTemplates={emailTemplates}
        activeAction={actionWithoutFallback}
      />
    );

    expect(screen.queryByText(/Template Alternativo do WhatsApp/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Template Alternativo de E-mail Marketing/i)).not.toBeInTheDocument();
  });

  it('exibe templates alternativos de WhatsApp e E-mail quando a caixinha da ação ativa está marcada', () => {
    const actionWithFallback = { enabled: true, tool_name: 'criar_usuario', on_already_exists: { enabled: true } };

    render(
      <McpFallbackTemplateSection
        mapping={{ mcp_actions: [actionWithFallback] }}
        mIndex={0}
        updateMapping={vi.fn()}
        templates={templates}
        emailTemplates={emailTemplates}
        activeAction={actionWithFallback}
      />
    );

    expect(screen.getByText(/Template Alternativo do WhatsApp/i)).toBeInTheDocument();
    expect(screen.getByText(/Template Alternativo de E-mail Marketing/i)).toBeInTheDocument();
  });
});
