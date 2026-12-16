import React, { useState } from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import StressAbTestSection from './StressAbTestSection';

function Wrapper() {
  const [enabled, setEnabled] = useState(false);
  const [variants, setVariants] = useState([
    { key: 'A', template_name: 'template_a', weight: 50 },
    { key: 'B', template_name: 'template_b', weight: 50 },
  ]);
  const [simMode, setSimMode] = useState('none');
  const [simAfter, setSimAfter] = useState(5);

  return (
    <StressAbTestSection
      abTestEnabled={enabled}
      setAbTestEnabled={setEnabled}
      abVariants={variants}
      setAbVariants={setVariants}
      abSimulateBlockMode={simMode}
      setAbSimulateBlockMode={setSimMode}
      abSimulateBlockAfter={simAfter}
      setAbSimulateBlockAfter={setSimAfter}
    />
  );
}

describe('StressAbTestSection', () => {
  it('toggles A/B mode, adds up to 4 variants and enables #132015 block simulation', () => {
    render(<Wrapper />);
    expect(screen.queryByTestId('stress-ab-sim-block-mode')).toBeNull();

    fireEvent.click(screen.getByTestId('stress-ab-toggle'));
    expect(screen.getByTestId('stress-ab-sim-block-mode')).toBeTruthy();

    fireEvent.click(screen.getByTestId('stress-ab-add-variant'));
    fireEvent.click(screen.getByTestId('stress-ab-add-variant'));
    expect(screen.queryByTestId('stress-ab-add-variant')).toBeNull();
    expect(screen.getByText(/Variantes: 4\/4 • Soma: 100%/i)).toBeTruthy();

    fireEvent.change(screen.getByTestId('stress-ab-sim-block-mode'), { target: { value: 'variant_A' } });
    expect(screen.getByLabelText('Envios antes de simular bloqueio')).toBeTruthy();
  });
});
