import { describe, it, expect } from 'vitest';
import { findMissingNameVars, getContactName } from './nameVariableCheck';

const reqVars = [{ key: 'BODY_0', label: '{{1}}' }, { key: 'BODY_1', label: '{{2}}' }];

describe('findMissingNameVars', () => {
    it('bloqueia {{primeiro_nome}} global para contato sem nome', () => {
        const contacts = [
            { phone: '5511900000001', name: 'Ana', vars: {} },
            { phone: '5511900000002', name: '', vars: {} },
            { phone: '5511900000003', name: '5511900000003', vars: {} },
        ];
        const res = findMissingNameVars(reqVars, contacts, { BODY_0: '{{primeiro_nome}}', BODY_1: 'Promo' });
        expect(res).toEqual([{ label: '{{1}}', count: 2 }]);
    });

    it('não bloqueia quando o contato tem valor próprio preenchido ou nome nas vars', () => {
        const contacts = [
            { phone: '5511900000002', name: '', vars: { BODY_0: 'Amigo' } },
            { phone: '5511900000004', name: null, vars: { nome: 'Carla' } },
        ];
        expect(findMissingNameVars(reqVars, contacts, { BODY_0: '{{nome}}' })).toEqual([]);
    });

    it('considera o valor por contato com token de nome e o atalho "1"', () => {
        const contacts = [{ phone: '5511900000005', vars: { BODY_0: 'Oi {{NOME}}', BODY_1: '1' } }];
        expect(findMissingNameVars(reqVars, contacts, {})).toEqual([
            { label: '{{1}}', count: 1 },
            { label: '{{2}}', count: 1 },
        ]);
    });

    it('getContactName ignora placeholders', () => {
        expect(getContactName({ phone: '1', name: '{{nome}}' })).toBe('');
        expect(getContactName({ phone: '1', name: ' João ' })).toBe('João');
    });
});
