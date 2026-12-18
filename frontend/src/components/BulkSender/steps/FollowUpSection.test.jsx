import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import FollowUpSection from './FollowUpSection';

describe('FollowUpSection Component Tests', () => {
    const mockTemplates = [
        {
            name: 'template_oferta',
            category: 'MARKETING',
            language: 'pt_BR',
            components: [
                {
                    type: 'BUTTONS',
                    buttons: [
                        { type: 'QUICK_REPLY', text: 'Quero Desconto' },
                        { type: 'QUICK_REPLY', text: 'Não tenho interesse' }
                    ]
                }
            ]
        }
    ];

    const mockFunnels = [
        { id: 10, name: 'Funil Black Friday' }
    ];

    it('deve renderizar o cabeçalho com badge 03 e estar desativado inicialmente', () => {
        render(
            <FollowUpSection
                isFollowupEnabled={false}
                setIsFollowupEnabled={vi.fn()}
                followups={[]}
                setFollowups={vi.fn()}
                stopTags={[]}
                setStopTags={vi.fn()}
                templates={mockTemplates}
                funnels={mockFunnels}
            />
        );

        expect(screen.getByText('03')).toBeDefined();
        expect(screen.getByText('Sequência de Follow-up')).toBeDefined();
        expect(screen.getByText('Desativado')).toBeDefined();
    });

    it('deve chamar setIsFollowupEnabled(true) e inicializar primeira etapa ao clicar no toggle', () => {
        const setIsFollowupEnabled = vi.fn();
        const setFollowups = vi.fn();

        render(
            <FollowUpSection
                isFollowupEnabled={false}
                setIsFollowupEnabled={setIsFollowupEnabled}
                followups={[]}
                setFollowups={setFollowups}
                stopTags={[]}
                setStopTags={vi.fn()}
                templates={mockTemplates}
                funnels={mockFunnels}
            />
        );

        const checkbox = screen.getByRole('checkbox');
        fireEvent.click(checkbox);

        expect(setIsFollowupEnabled).toHaveBeenCalledWith(true);
        expect(setFollowups).toHaveBeenCalled();
    });

    it('quando ativado, deve exibir regras de qualificação, gerenciador de tags e card compacto (sem abrir modal)', () => {
        const followups = [
            {
                id: 1,
                template_name: 'template_oferta',
                language: 'pt_BR',
                schedule_type: 'relative',
                relative_delay_hours: 24,
                button_actions: {}
            }
        ];

        render(
            <FollowUpSection
                isFollowupEnabled={true}
                setIsFollowupEnabled={vi.fn()}
                followups={followups}
                setFollowups={vi.fn()}
                stopTags={['comprou']}
                setStopTags={vi.fn()}
                templates={mockTemplates}
                funnels={mockFunnels}
                chatwootLabels={['vip', 'duvidas']}
            />
        );

        expect(screen.getByText('Ativado')).toBeDefined();
        expect(screen.getByText('Regras Automáticas de Qualificação e Parada')).toBeDefined();
        expect(screen.getByText('comprou')).toBeDefined();
        expect(screen.getByText('#1')).toBeDefined();
        expect(screen.getByText('template_oferta')).toBeDefined();
        expect(screen.getByText('24h após o anterior')).toBeDefined();
        // O modal permanece fechado até clicar no card
        expect(screen.queryByTestId('followup-step-modal')).toBeNull();

        // Ao clicar no card compacto, abre o modal grande com prévia e ações de botões
        fireEvent.click(screen.getByTestId('followup-step-card-0'));
        expect(screen.getByTestId('followup-step-modal')).toBeDefined();
        expect(screen.getAllByText('Quero Desconto').length).toBeGreaterThanOrEqual(2);
        expect(screen.getAllByText('Não tenho interesse').length).toBeGreaterThanOrEqual(2);
    });

    it('ao clicar ou focar no input de etiquetas de parada, deve abrir o dropdown com as opções', () => {
        const setStopTags = vi.fn();

        render(
            <FollowUpSection
                isFollowupEnabled={true}
                setIsFollowupEnabled={vi.fn()}
                followups={[]}
                setFollowups={vi.fn()}
                stopTags={[]}
                setStopTags={setStopTags}
                templates={mockTemplates}
                funnels={mockFunnels}
                chatwootLabels={['vip', 'duvidas']}
            />
        );

        const input = screen.getByPlaceholderText(/ver etiquetas ou digite para filtrar/i);
        fireEvent.focus(input);

        // Deve exibir as opções no dropdown
        expect(screen.getByText('vip')).toBeDefined();
        expect(screen.getByText('duvidas')).toBeDefined();

        // Clicar em uma opção deve chamar setStopTags
        fireEvent.mouseDown(screen.getByText('vip'));
        expect(setStopTags).toHaveBeenCalled();
    });

    it('deve permitir adicionar nova etiqueta personalizada via botão Adicionar', () => {
        const setStopTags = vi.fn();

        render(
            <FollowUpSection
                isFollowupEnabled={true}
                setIsFollowupEnabled={vi.fn()}
                followups={[]}
                setFollowups={vi.fn()}
                stopTags={[]}
                setStopTags={setStopTags}
                templates={mockTemplates}
                funnels={mockFunnels}
            />
        );

        const input = screen.getByPlaceholderText(/ver etiquetas ou digite para filtrar/i);
        fireEvent.change(input, { target: { value: 'cliente_fechado' } });

        const addBtn = screen.getByText('Adicionar');
        fireEvent.click(addBtn);

        expect(setStopTags).toHaveBeenCalled();
    });

    it('deve adicionar nova etapa e abrir o modal ao clicar em + Adicionar follow-up', () => {
        const Wrapper = () => {
            const [steps, setSteps] = React.useState([
                {
                    id: 1,
                    template_name: 'template_oferta',
                    language: 'pt_BR',
                    schedule_type: 'relative',
                    relative_delay_hours: 24,
                    button_actions: {}
                }
            ]);
            return (
                <FollowUpSection
                    isFollowupEnabled={true}
                    setIsFollowupEnabled={vi.fn()}
                    followups={steps}
                    setFollowups={setSteps}
                    stopTags={[]}
                    setStopTags={vi.fn()}
                    templates={mockTemplates}
                    funnels={mockFunnels}
                />
            );
        };

        render(<Wrapper />);
        fireEvent.click(screen.getByTestId('add-followup-step-btn'));

        expect(screen.getByTestId('followup-step-card-1')).toBeDefined();
        expect(screen.getByText('Follow-up Etapa 2 de 2')).toBeDefined();
    });

    it('deve exibir seletor de funil pesquisável dentro do modal quando a ação do botão for bloqueio', () => {
        const followups = [
            {
                id: 1,
                template_name: 'template_oferta',
                language: 'pt_BR',
                schedule_type: 'relative',
                relative_delay_hours: 24,
                button_actions: {
                    'Não tenho interesse': { type: 'block', funnel_id: null, activate_agent: false }
                }
            }
        ];

        render(
            <FollowUpSection
                isFollowupEnabled={true}
                setIsFollowupEnabled={vi.fn()}
                followups={followups}
                setFollowups={vi.fn()}
                stopTags={[]}
                setStopTags={vi.fn()}
                templates={mockTemplates}
                funnels={mockFunnels}
            />
        );

        fireEvent.click(screen.getByTestId('followup-step-card-0'));

        // Deve exibir o seletor de funil mesmo sendo bloqueio
        expect(screen.getByText('Funil a disparar —')).toBeDefined();
        expect(screen.getByText('Nenhum funil (apenas bloquear contato)')).toBeDefined();
        expect(screen.getByText(/O contato será adicionado à lista de bloqueados automaticamente/i)).toBeDefined();

        // Ao clicar para abrir o dropdown de funil, deve listar o funil disponível
        const funnelTrigger = screen.getByText('Nenhum funil (apenas bloquear contato)');
        fireEvent.click(funnelTrigger);
        expect(screen.getByText('Funil Black Friday')).toBeDefined();
    });

    it('navega entre etapas com setas, duplica, altera horário comercial por etapa e remove com confirmação', () => {
        const Wrapper = () => {
            const [steps, setSteps] = React.useState([
                {
                    id: 1,
                    template_name: 'template_oferta',
                    language: 'pt_BR',
                    schedule_type: 'relative',
                    relative_delay_hours: 13,
                    button_actions: {},
                    business_hours: { enabled: false, start: '08:00', end: '18:00', days: [0, 1, 2, 3, 4, 5, 6] }
                },
                {
                    id: 2,
                    template_name: 'template_oferta',
                    language: 'pt_BR',
                    schedule_type: 'relative',
                    relative_delay_hours: 24,
                    button_actions: {},
                    business_hours: { enabled: false, start: '08:00', end: '18:00', days: [0, 1, 2, 3, 4, 5, 6] }
                }
            ]);
            return (
                <FollowUpSection
                    isFollowupEnabled={true}
                    setIsFollowupEnabled={vi.fn()}
                    followups={steps}
                    setFollowups={setSteps}
                    stopTags={[]}
                    setStopTags={vi.fn()}
                    templates={mockTemplates}
                    funnels={mockFunnels}
                />
            );
        };

        render(<Wrapper />);
        fireEvent.click(screen.getByTestId('followup-step-card-0'));
        expect(screen.getByText('Follow-up Etapa 1 de 2')).toBeDefined();

        // Não fecha ao clicar no backdrop escuro
        fireEvent.click(screen.getByTestId('followup-step-modal'));
        expect(screen.getByTestId('followup-step-modal')).toBeDefined();

        // Ativa horário comercial só na Etapa 1
        fireEvent.click(screen.getByRole('switch'));
        expect(screen.getByText('08:00–18:00')).toBeDefined();

        // Avança para Etapa 2 pela seta: horário comercial da Etapa 2 continua desligado
        fireEvent.click(screen.getByLabelText('Próxima etapa'));
        expect(screen.getByText('Follow-up Etapa 2 de 2')).toBeDefined();
        expect(screen.getByRole('switch')).toHaveAttribute('aria-checked', 'false');

        // Duplica Etapa 2 -> cópia vem com template em branco ("Selecionar template...") e passa para Etapa 3 de 3
        fireEvent.click(screen.getByTitle('Duplicar esta etapa'));
        expect(screen.getByText('Follow-up Etapa 3 de 3')).toBeDefined();
        expect(screen.getByTestId('followup-step-card-2').textContent).toContain('Selecionar template...');

        // Remove Etapa 3 via popup de confirmação (não fecha ao clicar fora, fecha via Cancelar ou Remover)
        fireEvent.click(screen.getByTitle('Remover esta etapa'));
        expect(screen.getByTestId('followup-delete-confirm-modal')).toBeDefined();
        fireEvent.click(screen.getByText('Remover Etapa'));
        expect(screen.getByText('Follow-up Etapa 2 de 2')).toBeDefined();

        // Fecha com ESC
        fireEvent.keyDown(window, { key: 'Escape' });
        expect(screen.queryByTestId('followup-step-modal')).toBeNull();
    });
});
