import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BussolaInviteSection from './BussolaInviteSection';
import * as AuthContext from '../../../../AuthContext';

vi.mock('../../../../contexts/ClientContext', () => ({
  useClient: () => ({ activeClient: { id: 1 } }),
}));

vi.mock('react-hot-toast', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

describe('BussolaInviteSection', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renderiza o cabeçalho e checkbox desativado por padrão', () => {
    const updateMapping = vi.fn();
    render(
      <BussolaInviteSection
        mapping={{ bussola_auto_create_invite: false }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    expect(screen.getByText(/Criação Automática de Acesso \(App Bússola Astrológica\)/i)).toBeInTheDocument();
    expect(screen.getByText(/{{link_bussola}}/i)).toBeInTheDocument();

    const checkbox = screen.getByRole('checkbox');
    expect(checkbox).not.toBeChecked();

    fireEvent.click(checkbox);
    expect(updateMapping).toHaveBeenCalledWith(0, 'bussola_auto_create_invite', true);
  });

  it('exibe opções de papel e validade sem renderizar campo de API key personalizada', () => {
    const updateMapping = vi.fn();
    render(
      <BussolaInviteSection
        mapping={{
          bussola_auto_create_invite: true,
          bussola_invite_role: 'client',
          bussola_validity_type: 'never',
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    fireEvent.click(screen.getByTestId('bussola-invite-accordion-toggle'));
    expect(screen.getByText(/Aluno \(Padrão\)/i)).toBeInTheDocument();
    const adminBtn = screen.getByText(/Administrador/i);
    expect(adminBtn).toBeInTheDocument();

    fireEvent.click(adminBtn);
    expect(updateMapping).toHaveBeenCalledWith(0, 'bussola_invite_role', 'admin');

    const select = screen.getByRole('combobox');
    fireEvent.change(select, { target: { value: '24h' } });
    expect(updateMapping).toHaveBeenCalledWith(0, 'bussola_validity_type', '24h');

    expect(screen.queryByText(/API Key Personalizada da Bússola/i)).not.toBeInTheDocument();
    expect(screen.queryByPlaceholderText(/Deixe em branco para usar a chave padrão das Configurações/i)).not.toBeInTheDocument();
  });

  it('gera link de teste com sucesso ao clicar no botão Testar Geração de Link', async () => {
    const fetchSpy = vi.spyOn(AuthContext, 'fetchWithAuth').mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        success: true,
        message: 'Conexão com a API da Bússola estabelecida com sucesso!',
        invite_url: 'https://bussolaappfront.aryaraj.shop/cadastro?token=tok123',
      }),
    });

    render(
      <BussolaInviteSection
        mapping={{
          bussola_auto_create_invite: true,
          bussola_invite_role: 'admin',
          bussola_validity_type: '48h',
          bussola_custom_api_key: '',
        }}
        mIndex={0}
        updateMapping={vi.fn()}
      />
    );

    fireEvent.click(screen.getByTestId('bussola-invite-accordion-toggle'));
    fireEvent.click(screen.getByRole('button', { name: /Testar Geração de Link/i }));

    await waitFor(() => {
      expect(screen.getByText(/Link gerado:/i)).toBeInTheDocument();
    });

    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/settings/test-bussola-connection'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({
          api_url: null,
          api_key: null,
          role: 'admin',
          validity_type: '48h',
          access_days: null,
          request_limit_mode: 'strict',
          max_total_requests: null,
          daily_request_limit: null,
          allow_multiple_profiles: false,
          max_extra_profiles: null,
        }),
      }),
      1
    );
  });

  it('exibe mensagem de erro quando o teste de geração de link falha', async () => {
    vi.spyOn(AuthContext, 'fetchWithAuth').mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        success: false,
        status: 401,
        error: 'Chave inválida',
      }),
    });

    render(
      <BussolaInviteSection
        mapping={{
          bussola_auto_create_invite: true,
          bussola_invite_role: 'client',
          bussola_validity_type: 'never',
          bussola_custom_api_key: 'chave_errada',
        }}
        mIndex={0}
        updateMapping={vi.fn()}
      />
    );

    fireEvent.click(screen.getByTestId('bussola-invite-accordion-toggle'));
    fireEvent.click(screen.getByRole('button', { name: /Testar Geração de Link/i }));

    await waitFor(() => {
      expect(screen.getByText(/Chave inválida/i)).toBeInTheDocument();
    });
  });

  it('oculta o campo de API Key personalizada quando hideCustomApiKey é true', () => {
    render(
      <BussolaInviteSection
        mapping={{
          bussola_auto_create_invite: true,
          bussola_invite_role: 'client',
          bussola_validity_type: 'never',
        }}
        mIndex={0}
        updateMapping={vi.fn()}
        hideCustomApiKey={true}
      />
    );

    expect(screen.queryByText(/API Key Personalizada da Bússola/i)).not.toBeInTheDocument();
    expect(screen.queryByPlaceholderText(/Deixe em branco para usar a chave padrão das Configurações/i)).not.toBeInTheDocument();
  });

  it('permite ativar múltiplas pessoas, editar limite de perfis extras e limites de IA', () => {
    const updateMapping = vi.fn();
    const { rerender } = render(
      <BussolaInviteSection
        mapping={{
          bussola_auto_create_invite: true,
          bussola_invite_role: 'client',
          bussola_validity_type: 'never',
          bussola_allow_multiple_profiles: false,
          bussola_request_limit_mode: 'strict',
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    fireEvent.click(screen.getByTestId('bussola-invite-accordion-toggle'));
    const multiToggle = screen.getByLabelText(/Permitir cadastrar múltiplas pessoas/i);
    expect(multiToggle).not.toBeChecked();
    expect(screen.queryByLabelText(/Máximo de perfis extras/i)).not.toBeInTheDocument();

    fireEvent.click(multiToggle);
    expect(updateMapping).toHaveBeenCalledWith(0, 'bussola_allow_multiple_profiles', true);

    rerender(
      <BussolaInviteSection
        mapping={{
          bussola_auto_create_invite: true,
          bussola_invite_role: 'client',
          bussola_validity_type: 'never',
          bussola_allow_multiple_profiles: true,
          bussola_max_extra_profiles: 3,
          bussola_request_limit_mode: 'strict',
          bussola_access_days: 365,
          bussola_max_total_requests: 300,
          bussola_daily_request_limit: 5,
        }}
        mIndex={0}
        updateMapping={updateMapping}
      />
    );

    const maxProfilesInput = screen.getByLabelText(/Máximo de perfis extras/i);
    fireEvent.change(maxProfilesInput, { target: { value: '5' } });
    expect(updateMapping).toHaveBeenCalledWith(0, 'bussola_max_extra_profiles', 5);

    fireEvent.change(maxProfilesInput, { target: { value: '' } });
    expect(updateMapping).toHaveBeenCalledWith(0, 'bussola_max_extra_profiles', null);

    fireEvent.click(screen.getByRole('button', { name: /Franquia \+ Diário/i }));
    expect(updateMapping).toHaveBeenCalledWith(0, 'bussola_request_limit_mode', 'quota_then_daily');

    fireEvent.change(screen.getByLabelText(/Dias de Acesso à IA/i), { target: { value: '180' } });
    expect(updateMapping).toHaveBeenCalledWith(0, 'bussola_access_days', 180);

    fireEvent.change(screen.getByLabelText(/Limite Máximo Total \(IA\)/i), { target: { value: '100' } });
    expect(updateMapping).toHaveBeenCalledWith(0, 'bussola_max_total_requests', 100);

    fireEvent.change(screen.getByLabelText(/Limite Diário \(IA\)/i), { target: { value: '3' } });
    expect(updateMapping).toHaveBeenCalledWith(0, 'bussola_daily_request_limit', 3);
  });

  it('envia limites de IA e múltiplos perfis ao clicar em Testar Geração de Link', async () => {
    const fetchSpy = vi.spyOn(AuthContext, 'fetchWithAuth').mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        success: true,
        message: 'OK',
        invite_url: 'https://bussolaappfront.aryaraj.shop/cadastro?token=adv123',
      }),
    });

    render(
      <BussolaInviteSection
        mapping={{
          bussola_auto_create_invite: true,
          bussola_invite_role: 'client',
          bussola_validity_type: 'never',
          bussola_access_days: 365,
          bussola_request_limit_mode: 'quota_then_daily',
          bussola_max_total_requests: 300,
          bussola_daily_request_limit: 5,
          bussola_allow_multiple_profiles: true,
          bussola_max_extra_profiles: 4,
        }}
        mIndex={0}
        updateMapping={vi.fn()}
      />
    );

    fireEvent.click(screen.getByTestId('bussola-invite-accordion-toggle'));
    fireEvent.click(screen.getByRole('button', { name: /Testar Geração de Link/i }));

    await waitFor(() => {
      expect(screen.getByText(/adv123/i)).toBeInTheDocument();
    });

    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/settings/test-bussola-connection'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({
          api_url: null,
          api_key: null,
          role: 'client',
          validity_type: 'never',
          access_days: 365,
          request_limit_mode: 'quota_then_daily',
          max_total_requests: 300,
          daily_request_limit: 5,
          allow_multiple_profiles: true,
          max_extra_profiles: 4,
        }),
      }),
      1
    );
  });

  it('oculta campos avançados quando showAdvancedLimits é false', () => {
    render(
      <BussolaInviteSection
        mapping={{
          bussola_auto_create_invite: true,
          bussola_invite_role: 'client',
          bussola_validity_type: 'never',
        }}
        mIndex={0}
        updateMapping={vi.fn()}
        showAdvancedLimits={false}
      />
    );

    expect(screen.queryByLabelText(/Permitir cadastrar múltiplas pessoas/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Limites de Uso da IA & Prazo de Acesso/i)).not.toBeInTheDocument();
  });
});
