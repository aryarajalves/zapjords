import { describe, it, expect } from 'vitest';
import { hasInvalidMetaFormat, fixMetaFormat, computeBodyLength, getMetaCellIssue, contactHasMetaIssue } from './metaTemplateRules';

describe('Regras da Meta para variáveis', () => {
  it('detecta quebra de linha, tab e mais de 4 espaços seguidos', () => {
    expect(hasInvalidMetaFormat('Ana\nSilva')).toBe(true);
    expect(hasInvalidMetaFormat('Ana\tSilva')).toBe(true);
    expect(hasInvalidMetaFormat('Ana     Silva')).toBe(true);
    expect(hasInvalidMetaFormat('Ana    Silva')).toBe(false);
    expect(hasInvalidMetaFormat('Ana Silva')).toBe(false);
    expect(hasInvalidMetaFormat(null)).toBe(false);
    expect(fixMetaFormat(' Ana\n\tSilva     Souza ')).toBe('Ana Silva Souza');
  });

  it('calcula o corpo final e avisa acima de 1024 caracteres', () => {
    const body = 'Olá {{1}}, tudo bem?';
    expect(computeBodyLength(body, () => 'Ana')).toBe('Olá Ana, tudo bem?'.length);
    const col = { key: 'BODY_0', bodyText: body };
    expect(getMetaCellIssue({ vars: { BODY_0: 'Ana' } }, col)).toBeNull();
    expect(getMetaCellIssue({ vars: { BODY_0: 'a'.repeat(1010) } }, col)).toMatch(/1024|1.024/);
    expect(getMetaCellIssue({ vars: { BODY_0: 'Ana\nB' } }, col)).toMatch(/132018/);
    expect(contactHasMetaIssue({ vars: { '1': 'ok' } }, [{ key: '1' }])).toBe(false);
  });
});
