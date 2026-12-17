import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import WhatsappNameCell from './WhatsappNameCell';
import VariableActionModal from './VariableActionModal';
import ContactTableToolbar from './ContactTable/ContactTableToolbar';

vi.mock('react-hot-toast', () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

describe('Nome do WhatsApp na lista de disparo', () => {
    it('mostra o nome ou o motivo de não ter nome', () => {
        const { rerender } = render(<WhatsappNameCell info={{ status: 'found', name: 'Douglas' }} />);
        expect(screen.getByText('Douglas')).toBeInTheDocument();
        rerender(<WhatsappNameCell info={{ status: 'no_name', name: null }} />);
        expect(screen.getByText(/Sem nome no WhatsApp/i)).toBeInTheDocument();
        rerender(<WhatsappNameCell info={{ status: 'no_chat', name: null }} />);
        expect(screen.getByText(/Nunca escreveu/i)).toBeInTheDocument();
    });

    it('exibe o filtro "Sem nome no WhatsApp" quando a consulta está ativa', () => {
        const toggle = vi.fn();
        render(
            <ContactTableToolbar
                showWaNames
                toggleShowWaNames={vi.fn()}
                toggleShowContactTags={vi.fn()}
                toggleQuickVarFilter={toggle}
                quickFilterStats={{ empty: 0, numeric: 0, not_real_name: 0, no_wa_name: 3 }}
            />
        );
        fireEvent.click(screen.getByRole('button', { name: /Sem nome no WhatsApp/i }));
        expect(toggle).toHaveBeenCalledWith('no_wa_name');
    });

    it('preenche variáveis vazias/sem nome com o nome do WhatsApp', () => {
        let contacts = [
            { phone: '5511900000001', vars: { '1': '' } },
            { phone: '5511900000002', vars: { '1': '5511900000002' } },
            { phone: '5511900000003', vars: { '1': 'Maria' } },
            { phone: '5511900000004', vars: { '1': '' } },
        ];
        const setContacts = (fn) => { contacts = fn(contacts); };
        const waNamesMap = {
            '5511900000001': { status: 'found', name: 'Ana' },
            '5511900000002': { status: 'found', name: 'Bruno' },
            '5511900000003': { status: 'found', name: 'Outra' },
            '5511900000004': { status: 'no_chat', name: null },
        };
        render(
            <VariableActionModal isOpen onClose={vi.fn()} varKey="1" varLabel="{{1}}"
                contacts={contacts} setContacts={setContacts} onSetFilter={vi.fn()} waNamesMap={waNamesMap} />
        );
        fireEvent.click(screen.getByRole('button', { name: /Usar o nome do WhatsApp em 2/i }));
        expect(contacts.map(c => c.vars['1'])).toEqual(['Ana', 'Bruno', 'Maria', '']);
    });
});
