import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import ContactTabContent from './ContactTabContent';

vi.mock('../ContactSaveFieldsSection', () => ({ default: () => null }));

describe('ContactTabContent - campo único de etiquetas', () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => [{ id: 7, name: 'Vendas', label_names: ['Comprador'] }],
    });
  });

  it('mostra um só campo "Etiquetas" juntando conversa + internas sem repetir', () => {
    const mapping = { chatwoot_label: ['Comprador', 'VIP'], internal_tags: 'vip, Aluno' };
    render(<ContactTabContent mapping={mapping} mIndex={0} updateMapping={vi.fn()} chatwootLabels={[]} existingInternalTags={[]} />);

    expect(screen.getByText(/^Etiquetas$/)).toBeInTheDocument();
    expect(screen.queryByText(/Etiquetas Internas/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Chat Local/i)).not.toBeInTheDocument();
    expect(screen.getByText('Comprador')).toBeInTheDocument();
    expect(screen.getByText('VIP')).toBeInTheDocument();
    expect(screen.getByText('Aluno')).toBeInTheDocument();
    expect(screen.queryByText('vip')).not.toBeInTheDocument();
  });

  it('ao escolher etiqueta grava tudo em chatwoot_label e limpa internal_tags', async () => {
    const updateMapping = vi.fn();
    const mapping = { chatwoot_label: [], internal_tags: 'Aluno' };
    render(<ContactTabContent mapping={mapping} mIndex={2} updateMapping={updateMapping} chatwootLabels={[{ title: 'Comprador' }]} existingInternalTags={['Aluno']} />);

    fireEvent.click(screen.getByText('Aluno').closest('[role="button"]'));
    await waitFor(() => expect(screen.getByTestId('label-multiselect-folder-7')).toBeInTheDocument());
    fireEvent.click(screen.getAllByText('Comprador').pop());

    expect(updateMapping).toHaveBeenCalledWith(2, { chatwoot_label: ['Aluno', 'Comprador'], internal_tags: '' });
  });

  it('renderiza o menu de etiquetas acima do modal de integração (z-[100000])', async () => {
    const mapping = { chatwoot_label: [], internal_tags: '' };
    render(<ContactTabContent mapping={mapping} mIndex={0} updateMapping={vi.fn()} chatwootLabels={[{ title: 'Comprador' }]} existingInternalTags={[]} />);

    fireEvent.click(screen.getByText('Adicione etiquetas...').closest('[role="button"]'));
    const menu = await screen.findByTestId('label-multiselect-menu');
    expect(menu.className).toContain('z-[100000]');
  });
});
