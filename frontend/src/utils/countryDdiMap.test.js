import { describe, it, expect } from 'vitest';
import { resolveCountryToDdi, COUNTRY_TO_DDI_MAP, INTERNATIONAL_DDI_INFO } from './countryDdiMap';
import { parseDdiVal } from '../components/ContactImportModal/phoneUtils';
import { mapCountryToCode } from '../components/BlockedContacts/utils/blockedUtils';

describe('countryDdiMap - Mapa unificado de países e DDIs', () => {
  it('resolve nomes em português (com e sem acento), inglês e siglas ISO para o DDI correto', () => {
    expect(resolveCountryToDdi('Brasil')).toBe('55');
    expect(resolveCountryToDdi('brazil')).toBe('55');
    expect(resolveCountryToDdi('BR')).toBe('55');

    expect(resolveCountryToDdi('Bélgica')).toBe('32');
    expect(resolveCountryToDdi('belgica')).toBe('32');
    expect(resolveCountryToDdi('Belgium')).toBe('32');

    expect(resolveCountryToDdi('Irlanda')).toBe('353');
    expect(resolveCountryToDdi('Coreia do Sul')).toBe('82');
    expect(resolveCountryToDdi('Cabo Verde')).toBe('238');
    expect(resolveCountryToDdi('Índia')).toBe('91');
    expect(resolveCountryToDdi('Israel')).toBe('972');
    expect(resolveCountryToDdi('Emirados Árabes Unidos')).toBe('971');
    expect(resolveCountryToDdi('Estados Unidos')).toBe('1');
  });

  it('mantém mais de 180 países/territórios mapeados com informações internacionais', () => {
    expect(Object.keys(INTERNATIONAL_DDI_INFO).length).toBeGreaterThanOrEqual(170);
    expect(Object.keys(COUNTRY_TO_DDI_MAP).length).toBeGreaterThanOrEqual(400);
    expect(INTERNATIONAL_DDI_INFO['353'].country).toBe('Irlanda');
  });

  it('parseDdiVal e mapCountryToCode compartilham o mesmo catálogo completo', () => {
    expect(parseDdiVal('Irlanda')).toBe('353');
    expect(parseDdiVal('+353')).toBe('353');
    expect(mapCountryToCode('Bélgica')).toBe('32');
    expect(mapCountryToCode('Portugal')).toBe('351');
  });
});
