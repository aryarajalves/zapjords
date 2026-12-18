import { describe, it, expect } from 'vitest';

import { toDateTimeLocalValue } from './dateTimeLocal';

describe('toDateTimeLocalValue', () => {
    it('formata no horário local do navegador (não em UTC)', () => {
        const d = new Date(2026, 11, 17, 19, 5); // 17/12/2026 19:05 local
        expect(toDateTimeLocalValue(d)).toBe('2026-12-17T19:05');
    });

    it('completa com zero à esquerda mês, dia, hora e minuto', () => {
        const d = new Date(2026, 0, 3, 4, 7);
        expect(toDateTimeLocalValue(d)).toBe('2026-01-03T04:07');
    });
});
