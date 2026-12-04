import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import TriggerBulkInfo from './TriggerHistory/components/TriggerTableRow/components/TriggerBulkInfo';
import TriggerCostSummary from './TriggerHistory/components/TriggerCostSummary';
import { MessageTemplateBadge } from '../pages/ChatConversations/components/ChatMessageBubble/MessageTemplateContent';

describe('Badges de Disparo Mock (Teste)', () => {
  it('deve exibir badge Mock (Teste) no histórico de disparos quando is_mock for true', () => {
    const trigger = {
      id: 10,
      is_bulk: true,
      is_mock: true,
      template_name: 'recepcao_manychat',
      template_category: 'MARKETING',
      total_sent: 1,
      total_delivered: 1,
      total_cost: 0.35,
      total_paid_templates: 1,
    };

    render(
      <table>
        <tbody>
          <tr>
            <td>
              <TriggerBulkInfo
                triggerWithActions={trigger}
                hasInteractionTracking={false}
                handleViewContacts={() => {}}
                handleSyncStats={() => {}}
                fetchChildren={() => {}}
              />
            </td>
          </tr>
        </tbody>
      </table>
    );

    expect(screen.getByTestId('trigger-mock-badge')).toHaveTextContent('Mock (Teste)');
    expect(screen.getByTestId('trigger-mock-cost-summary')).toHaveTextContent('R$ 0.00 real');
  });

  it('não deve exibir badge Mock no resumo de custo quando is_mock for false', () => {
    const trigger = {
      id: 11,
      is_bulk: true,
      is_mock: false,
      total_delivered: 1,
      total_cost: 0.35,
      total_paid_templates: 1,
    };

    render(<TriggerCostSummary triggerWithActions={trigger} hasInteractionTracking={false} />);
    expect(screen.queryByTestId('trigger-mock-cost-summary')).not.toBeInTheDocument();
    expect(screen.getByText(/R\$ 0\.35/)).toBeInTheDocument();
  });

  it('deve exibir badge Teste (Mock) no template renderizado no chat quando isMock for true', () => {
    render(<MessageTemplateBadge templateName="recepcao_manychat" isMock={true} />);
    expect(screen.getByTestId('chat-template-mock-badge')).toHaveTextContent('Teste (Mock)');
  });

  it('não deve exibir badge Teste (Mock) no template do chat quando isMock for false', () => {
    render(<MessageTemplateBadge templateName="recepcao_manychat" isMock={false} />);
    expect(screen.queryByTestId('chat-template-mock-badge')).not.toBeInTheDocument();
  });
});
