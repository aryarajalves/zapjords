import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { ScheduleCard } from './ScheduleCard';
import { ViewMessageModal } from './ViewMessageModal';

vi.mock('../BulkSender/common/MediaHeaderUploader', () => ({
  default: () => <div data-testid="mock-media" />,
}));
vi.mock('../BulkSender/common/TemplatePreview', () => ({
  default: () => <div data-testid="mock-preview" />,
}));

const MOCK_TEMPLATES = [
  { name: 'tpl_util_a', category: 'UTILITY', status: 'APPROVED', language: 'pt_BR', is_pinned: true, components: [{ type: 'BODY', text: 'Oi {{1}}' }] },
  { name: 'tpl_util_b', category: 'UTILITY', status: 'APPROVED', language: 'pt_BR', is_pinned: false, components: [{ type: 'BODY', text: 'Olá {{1}}' }] },
];

describe('Disparo Recorrente - Teste A/B e Edição de Template', () => {
  it('renders A/B badge and variant summary on ScheduleCard', () => {
    const schedule = {
      id: 10,
      is_active: true,
      frequency: 'weekly',
      scheduled_time: '09:00',
      days_of_week: [{ day: 0, time: '09:00' }],
      template_name: 'tpl_util_a',
      abort_on_utility_to_marketing: true,
      ab_test_config: {
        enabled: true,
        variants: [
          { key: 'A', template_name: 'tpl_util_a', weight: 50 },
          { key: 'B', template_name: 'tpl_util_b', weight: 50 },
        ],
      },
    };

    render(
      <ScheduleCard
        schedule={schedule}
        onTrigger={vi.fn()}
        onFetchContacts={vi.fn()}
        onOpenEdit={vi.fn()}
        onToggleStatus={vi.fn()}
        onConfirmDelete={vi.fn()}
        onViewMessage={vi.fn()}
      />
    );

    expect(screen.getByTestId('recurring-ab-badge').textContent).toContain('Teste A/B (2)');
    expect(screen.getByText(/A: tpl_util_a • B: tpl_util_b/i)).toBeTruthy();
  });

  it('allows enabling A/B test in ViewMessageModal edit mode and saving variants', () => {
    const onSave = vi.fn();
    const schedule = {
      id: 11,
      template_name: 'tpl_util_a',
      template_language: 'pt_BR',
      template_components: [],
      abort_on_utility_to_marketing: true,
    };

    render(
      <ViewMessageModal
        viewingMessageSchedule={schedule}
        onClose={vi.fn()}
        onSave={onSave}
        templates={MOCK_TEMPLATES}
        funnels={[]}
      />
    );

    // Entra no modo de edição
    fireEvent.click(screen.getByText(/Alterar Mensagem/i));
    // Liga o Teste A/B
    fireEvent.click(screen.getByTestId('recurring-edit-ab-toggle'));

    // Seleciona Variante B no dropdown compacto
    fireEvent.click(screen.getByTestId('ab-dropdown-trigger-B'));
    fireEvent.click(screen.getByTestId('ab-dropdown-option-B-tpl_util_b'));

    // Salva
    fireEvent.click(screen.getByText(/Salvar Alterações/i));

    expect(onSave).toHaveBeenCalledTimes(1);
    const [savedId, savedPayload] = onSave.mock.calls[0];
    expect(savedId).toBe(11);
    expect(savedPayload.ab_test_config.enabled).toBe(true);
    expect(savedPayload.ab_test_config.variants.map((v) => v.template_name)).toEqual(['tpl_util_a', 'tpl_util_b']);
    expect(savedPayload.abort_on_utility_to_marketing).toBe(true);
  });
});
