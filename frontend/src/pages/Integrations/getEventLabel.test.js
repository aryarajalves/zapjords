import { describe, it, expect } from 'vitest';
import { getEventLabel } from './constants';

describe('getEventLabel', () => {
  it('traduz eventos conhecidos para português', () => {
    expect(getEventLabel('saw_offer')).toBe('Viu a Oferta (LiveFlow)');
    expect(getEventLabel('compra_aprovada')).toBe('Compra Aprovada');
  });
  it('deixa eventos desconhecidos legíveis', () => {
    expect(getEventLabel('evento_novo_x')).toBe('Evento novo x');
  });
  it('usa o fallback quando não há evento', () => {
    expect(getEventLabel(null, 'Disparo')).toBe('Disparo');
  });
});
