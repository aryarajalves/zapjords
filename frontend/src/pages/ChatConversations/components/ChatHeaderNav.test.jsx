import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import ChatHeaderNav from './ChatHeaderNav';

const openMenu = () => fireEvent.click(screen.getByTestId('chat-header-more-options-btn'));

describe('ChatHeaderNav Component', () => {
    const defaultProps = {
        activeClient: { id: 1, name: 'Crassus' },
        user: { role: 'admin' },
        onClose: vi.fn(),
        onNavigate: vi.fn(),
        onOpenAutoTagRules: vi.fn()
    };

    it('mostra só Regras e "Mais opções" na barra; os atalhos ficam escondidos até abrir o dropdown', () => {
        render(<ChatHeaderNav {...defaultProps} />);

        expect(screen.getByText('Painel de Atendimento')).toBeInTheDocument();
        expect(screen.getByText('Cliente: Crassus')).toBeInTheDocument();
        expect(screen.getByTestId('chat-header-auto-tag-rules-btn')).toBeInTheDocument();
        expect(screen.getByTestId('chat-header-more-options-btn')).toBeInTheDocument();

        expect(screen.queryByTestId('chat-header-more-options-menu')).not.toBeInTheDocument();
        expect(screen.queryByText('Kanban')).not.toBeInTheDocument();
        expect(screen.queryByText('Integração Webhook')).not.toBeInTheDocument();
    });

    it('ao abrir "Mais opções" lista todos os atalhos de navegação incluindo o Kanban', () => {
        render(<ChatHeaderNav {...defaultProps} />);
        openMenu();

        expect(screen.getByTestId('chat-header-more-options-menu')).toBeInTheDocument();
        expect(screen.getByText('Integração Webhook')).toBeInTheDocument();
        expect(screen.getByText('Disparo em Massa')).toBeInTheDocument();
        expect(screen.getByText('Histórico de Disparos')).toBeInTheDocument();
        expect(screen.getByText('Funis')).toBeInTheDocument();
        expect(screen.getByText('Kanban')).toBeInTheDocument();
        expect(screen.getByText('Contatos')).toBeInTheDocument();
    });

    it('ao clicar em Kanban chama onNavigate com "sales_kanban" e fecha o dropdown', () => {
        const onNavigate = vi.fn();
        render(<ChatHeaderNav {...defaultProps} onNavigate={onNavigate} />);
        openMenu();

        fireEvent.click(screen.getByText('Kanban'));

        expect(onNavigate).toHaveBeenCalledWith('sales_kanban');
        expect(screen.queryByTestId('chat-header-more-options-menu')).not.toBeInTheDocument();
    });

    it('ao clicar em Disparo em Massa chama onClose (volta para a tela principal)', () => {
        const onClose = vi.fn();
        const onNavigate = vi.fn();
        render(<ChatHeaderNav {...defaultProps} onClose={onClose} onNavigate={onNavigate} />);
        openMenu();

        fireEvent.click(screen.getByText('Disparo em Massa'));

        expect(onClose).toHaveBeenCalled();
        expect(onNavigate).not.toHaveBeenCalled();
    });

    it('ao clicar no botão de fechar (X) chama onClose e possui classes seguras contra flickering', () => {
        const onClose = vi.fn();
        render(<ChatHeaderNav {...defaultProps} onClose={onClose} />);

        const closeBtn = screen.getByTitle('Fechar painel de atendimento');
        expect(closeBtn).toHaveAttribute('type', 'button');
        expect(closeBtn.className).toContain('transition-colors');
        expect(closeBtn.className).toContain('shrink-0');
        fireEvent.click(closeBtn);

        expect(onClose).toHaveBeenCalled();
    });

    it('usuário com role "vendedor" vê apenas atalhos permitidos e não vê Funis nem Integração Webhook', () => {
        render(<ChatHeaderNav {...defaultProps} user={{ role: 'vendedor' }} />);
        openMenu();

        expect(screen.getByText('Kanban')).toBeInTheDocument();
        expect(screen.getByText('Disparo em Massa')).toBeInTheDocument();
        expect(screen.queryByText('Funis')).not.toBeInTheDocument();
        expect(screen.queryByText('Integração Webhook')).not.toBeInTheDocument();
    });

    it('vendedor não vê o botão Regras', () => {
        render(<ChatHeaderNav {...defaultProps} user={{ role: 'vendedor' }} />);
        expect(screen.queryByTestId('chat-header-auto-tag-rules-btn')).not.toBeInTheDocument();
    });

    it('fecha o dropdown com ESC e ao clicar fora', () => {
        render(<ChatHeaderNav {...defaultProps} />);

        openMenu();
        fireEvent.keyDown(window, { key: 'Escape' });
        expect(screen.queryByTestId('chat-header-more-options-menu')).not.toBeInTheDocument();

        openMenu();
        fireEvent.click(document.querySelector('.fixed.inset-0'));
        expect(screen.queryByTestId('chat-header-more-options-menu')).not.toBeInTheDocument();
    });

    it('o botão "Mais opções" fica disponível também no celular (sem classe hidden)', () => {
        render(<ChatHeaderNav {...defaultProps} />);
        const btn = screen.getByTestId('chat-header-more-options-btn');
        expect(btn.className).not.toContain('hidden ');
        expect(btn.className.split(' ')).not.toContain('hidden');
    });
});
