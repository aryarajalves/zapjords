import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import AutoTagRuleForm from './AutoTagRuleForm';

describe('AutoTagRuleForm (cadastro único de etiquetas)', () => {
  it('junta etiquetas antigas de contato e conversa numa lista só e salva sem duplicar', () => {
    const onSave = vi.fn();
    render(
      <AutoTagRuleForm
        editingRule={{
          id: 1,
          name: 'Regra',
          keywords: ['oi'],
          conversation_labels: ['lead_bussola'],
          contact_tags: ['interesse_bussola', 'LEAD_BUSSOLA'],
        }}
        onCancel={vi.fn()}
        onSave={onSave}
      />
    );

    expect(screen.queryByText(/Etiquetas no Contato/i)).not.toBeInTheDocument();
    expect(screen.getByText('lead_bussola')).toBeInTheDocument();
    expect(screen.getByText('interesse_bussola')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Salvar|Atualizar|Criar/i }));
    const payload = onSave.mock.calls[0][0];
    expect(payload.conversation_labels).toEqual(['lead_bussola', 'interesse_bussola']);
    expect(payload.contact_tags).toEqual([]);
  });
});
