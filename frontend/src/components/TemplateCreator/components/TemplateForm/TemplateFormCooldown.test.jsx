import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import React from 'react';
import { render, screen, renderHook, act } from '@testing-library/react';
import { toast } from 'react-hot-toast';

import {
  parseMetaDeleteCooldownSeconds,
  formatCooldownTimer,
} from '../../utils/templateUtils';
import TemplateForm from './index';
import { useTemplateFormData } from '../../hooks/templateCreator/useTemplateFormData';
import { fetchWithAuth } from '../../../../AuthContext';

vi.mock('react-hot-toast', () => ({
  toast: {
    error: vi.fn(),
    success: vi.fn(),
    loading: vi.fn(() => 'toast-id'),
    dismiss: vi.fn(),
  },
}));

vi.mock('../../../../AuthContext', () => ({
  fetchWithAuth: vi.fn(),
}));

describe('Cooldown de envio de template da Meta', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('detecta tempo de cooldown nas mensagens de exclusão em andamento da Meta', () => {
    const msgLessThanMin =
      'Você não pode alterar a categoria deste modelo de mensagem enquanto o conteúdo existente em Portuguese (BR) estiver sendo excluído. Tente novamente em less than 1 minute ou use MARKETING como categoria.';
    expect(parseMetaDeleteCooldownSeconds(msgLessThanMin)).toBe(60);
    expect(parseMetaDeleteCooldownSeconds('Template em exclusão. Tente novamente em 2 minutos.')).toBe(120);
    expect(parseMetaDeleteCooldownSeconds('Erro genérico de validação')).toBe(0);
    expect(formatCooldownTimer(60)).toBe('01:00');
    expect(formatCooldownTimer(45)).toBe('45s');
  });

  it('desabilita o botão Enviar para Aprovação durante o cooldown e reabilita quando zera', () => {
    const baseLogic = {
      formData: {
        name: 'meu_template',
        category: 'UTILITY',
        language: 'pt_BR',
        header_type: 'NONE',
        header_text: '',
        header_media_url: '',
        body_text: 'Olá!',
        footer_text: '',
        buttons: [],
      },
      setFormData: vi.fn(),
      editingId: null,
      loading: false,
      submitCooldownSeconds: 45,
      handleSubmit: vi.fn(),
      setIsGuideOpen: vi.fn(),
      resetForm: vi.fn(),
      mediaUploading: false,
      mediaCache: { IMAGE: {}, VIDEO: {}, DOCUMENT: {} },
      fileInputRef: { current: null },
      handleMediaUpload: vi.fn(),
      fixBodyTextForMeta: vi.fn(),
      setIsBodyExpanded: vi.fn(),
      handleAddButton: vi.fn(),
      removeButton: vi.fn(),
      updateButton: vi.fn(),
    };

    const { rerender } = render(<TemplateForm logic={baseLogic} />);
    const btnDisabled = screen.getByRole('button', { name: /Aguarde 45s para reenviar/i });
    expect(btnDisabled).toBeDisabled();

    rerender(<TemplateForm logic={{ ...baseLogic, submitCooldownSeconds: 0 }} />);
    const btnEnabled = screen.getByRole('button', { name: /Enviar para Aprovação/i });
    expect(btnEnabled).not.toBeDisabled();
  });

  it('inicia contagem regressiva de 60s ao receber erro de exclusão da Meta e notifica ao terminar', async () => {
    vi.useFakeTimers();
    fetchWithAuth.mockResolvedValueOnce({
      ok: false,
      json: async () => ({
        detail:
          'Você não pode alterar a categoria deste modelo de mensagem enquanto o conteúdo existente em Portuguese (BR) estiver sendo excluído. Tente novamente em less than 1 minute ou use MARKETING como categoria.',
      }),
    });

    const { result } = renderHook(() =>
      useTemplateFormData({
        activeClient: { id: 1 },
        fetchTemplates: vi.fn(),
        onSuccess: vi.fn(),
      })
    );

    act(() => {
      result.current.setFormData((prev) => ({
        ...prev,
        name: 'compra_aprovada_appbussola_oficial',
        category: 'UTILITY',
        body_text: 'Olá, acesso liberado!',
      }));
    });

    await act(async () => {
      await result.current.handleSubmit({ preventDefault: vi.fn() });
    });

    expect(result.current.submitCooldownSeconds).toBe(60);

    await act(async () => {
      vi.advanceTimersByTime(60000);
    });

    expect(result.current.submitCooldownSeconds).toBe(0);
    expect(toast.success).toHaveBeenCalledWith(
      'Já é possível enviar o template novamente para aprovação!'
    );
  });
});
