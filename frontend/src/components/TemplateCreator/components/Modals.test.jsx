import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';

import Modals from './Modals';

describe('TemplateCreator Modals (modo maximizado)', () => {
  it('insere {{1}} na posição do cursor ao clicar em Adicionar Variável', () => {
    const setFormData = vi.fn();
    render(
      <Modals
        logic={{
          isDeleteModalOpen: false,
          setIsDeleteModalOpen: vi.fn(),
          handleDeleteTemplate: vi.fn(),
          templateToDelete: '',
          isRemoveButtonModalOpen: false,
          setIsRemoveButtonModalOpen: vi.fn(),
          confirmRemoveButton: vi.fn(),
          buttonIndexToRemove: null,
          formData: { body_text: 'Email:  pronto', buttons: [] },
          isBodyExpanded: true,
          setIsBodyExpanded: vi.fn(),
          setFormData,
        }}
      />
    );

    const textarea = screen.getByPlaceholderText('Escreva sua mensagem aqui...');
    textarea.setSelectionRange(7, 7);

    fireEvent.click(screen.getByRole('button', { name: /Adicionar Variável/i }));

    expect(setFormData).toHaveBeenCalledWith(
      expect.objectContaining({
        body_text: 'Email: {{1}} pronto',
      })
    );
  });

  it('calcula o próximo número sequencial quando já existem variáveis no texto', () => {
    const setFormData = vi.fn();
    render(
      <Modals
        logic={{
          isDeleteModalOpen: false,
          setIsDeleteModalOpen: vi.fn(),
          handleDeleteTemplate: vi.fn(),
          templateToDelete: '',
          isRemoveButtonModalOpen: false,
          setIsRemoveButtonModalOpen: vi.fn(),
          confirmRemoveButton: vi.fn(),
          buttonIndexToRemove: null,
          formData: { body_text: 'Olá {{1}}, sua senha é: ', buttons: [] },
          isBodyExpanded: true,
          setIsBodyExpanded: vi.fn(),
          setFormData,
        }}
      />
    );

    const textarea = screen.getByPlaceholderText('Escreva sua mensagem aqui...');
    const endPos = 'Olá {{1}}, sua senha é: '.length;
    textarea.setSelectionRange(endPos, endPos);

    fireEvent.click(screen.getByRole('button', { name: /Adicionar Variável/i }));

    expect(setFormData).toHaveBeenCalledWith(
      expect.objectContaining({
        body_text: 'Olá {{1}}, sua senha é: {{2}}',
      })
    );
  });
});
