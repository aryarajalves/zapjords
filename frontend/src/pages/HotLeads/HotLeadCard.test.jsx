import React from 'react';
import { render, screen, fireEvent, act } from '@testing-library/react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import HotLeadCard from './HotLeadCard';

const lead = {
    id: 1, contact_name: 'Fulano', contact_phone: '5511999999999', alert_name: 'Interesse',
    priority: 'Alta', context_message: '', assigned_user_id: null, created_at: new Date().toISOString(),
};

describe('HotLeadCard', () => {
    afterEach(() => { vi.useRealTimers(); localStorage.clear(); });

    it('tem um único botão de conversa e não abre o WhatsApp externo', () => {
        render(<HotLeadCard lead={lead} user={{ role: 'super_admin' }} sellers={[]} onAssignSeller={() => {}} onRequestDelete={() => {}} />);
        expect(screen.getAllByTitle('Abrir conversa no Atendimento')).toHaveLength(1);
        expect(document.querySelector('a[href*="wa.me"]')).toBeNull();
        expect(screen.queryByTitle('Chamar no WhatsApp')).toBeNull();
    });

    it('abre a conversa do contato no Atendimento do ZapJords', () => {
        vi.useFakeTimers();
        const nav = vi.fn();
        const sel = vi.fn();
        window.addEventListener('navigate-view', nav);
        window.addEventListener('select-chat-convo', sel);
        const openSpy = vi.spyOn(window, 'open').mockImplementation(() => null);
        render(<HotLeadCard lead={lead} user={{ role: 'super_admin' }} sellers={[]} onAssignSeller={() => {}} onRequestDelete={() => {}} />);
        fireEvent.click(screen.getByTitle('Abrir conversa no Atendimento'));
        act(() => { vi.advanceTimersByTime(200); });
        expect(nav.mock.calls[0][0].detail).toBe('chat_conversations');
        expect(sel.mock.calls[0][0].detail).toEqual({ phone: '5511999999999', contact_name: 'Fulano' });
        expect(localStorage.getItem('crm_target_chat_phone')).toBe('5511999999999');
        expect(openSpy).not.toHaveBeenCalled();
        window.removeEventListener('navigate-view', nav);
        window.removeEventListener('select-chat-convo', sel);
    });
});
