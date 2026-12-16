import React, { useState } from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import AbVariablesSection from './AbVariablesSection';
import {
  copyMappingFromA,
  countAbTemplateVars,
  countUnmapped,
  findUnmappedAbVariants,
  getVariantVariablesMapping,
} from './abVariablesUtils';

vi.mock('react-hot-toast', () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
vi.mock('../../../../components/BulkSender/common/MediaHeaderUploader', () => ({
  default: ({ format }) => <div data-testid={`media-uploader-${format}`} />,
}));

const TEMPLATES = [
  { id: 1, name: 'tpl_a', body_text: 'Oi {{1}}, seu acesso {{2}}', components: [] },
  {
    id: 2,
    name: 'tpl_b',
    body_text: 'Olá {{1}}, link {{2}}',
    components: [{ type: 'HEADER', format: 'IMAGE' }],
  },
];

const baseMapping = () => ({
  id: 10,
  template_id: 1,
  template_name: 'tpl_a',
  variables_mapping: [
    { key: '1', value: 'name', type: 'body' },
    { key: '2', value: 'email', type: 'body' },
  ],
  ab_test_config: {
    enabled: true,
    variants: [
      { key: 'A', template_name: 'tpl_a', weight: 50 },
      { key: 'B', template_name: 'tpl_b', weight: 50 },
    ],
  },
});

describe('abVariablesUtils', () => {
  it('Variante A usa o mapeamento principal e B o próprio', () => {
    const m = baseMapping();
    m.ab_test_config.variants[1].variables_mapping = [{ key: '1', value: 'phone', type: 'body' }];
    expect(getVariantVariablesMapping(m, m.ab_test_config.variants[0])).toBe(m.variables_mapping);
    expect(getVariantVariablesMapping(m, m.ab_test_config.variants[1])[0].value).toBe('phone');
  });

  it('soma as variáveis de todas as variantes para o contador da aba', () => {
    expect(countAbTemplateVars(baseMapping(), TEMPLATES)).toBe(4);
  });

  it('conta variáveis e mídia sem mapear e lista as variantes incompletas', () => {
    const m = baseMapping();
    expect(countUnmapped(m.variables_mapping, TEMPLATES[0])).toBe(0);
    // B: 2 variáveis + 1 mídia sem mapear
    expect(countUnmapped([], TEMPLATES[1])).toBe(3);
    expect(findUnmappedAbVariants(m, TEMPLATES)).toEqual([{ key: 'B', template_name: 'tpl_b', missing: 3 }]);
    expect(findUnmappedAbVariants({ ...m, ab_test_config: null }, TEMPLATES)).toEqual([]);
  });

  it('copia da A só as variáveis existentes no destino e a mídia só se o formato for igual', () => {
    const main = [
      { key: '1', value: 'name', type: 'body' },
      { key: '3', value: 'phone', type: 'body' },
      { key: '0', value: 'custom', custom_value: 'https://x/img.png', type: 'header' },
    ];
    const tplImg = { body_text: 'Oi {{1}}', components: [{ type: 'HEADER', format: 'IMAGE' }] };
    const tplVideo = { body_text: 'Oi {{1}}', components: [{ type: 'HEADER', format: 'VIDEO' }] };
    expect(copyMappingFromA(main, tplImg, tplImg).map((e) => e.key)).toEqual(['1', '0']);
    expect(copyMappingFromA(main, tplVideo, tplImg).map((e) => e.key)).toEqual(['1']);
  });
});

function Harness({ onChange }) {
  const [mapping, setMapping] = useState(baseMapping());
  const updateMapping = (_idx, field, value) => {
    const next = typeof field === 'object' ? { ...mapping, ...field } : { ...mapping, [field]: value };
    setMapping(next);
    onChange(next);
  };
  return (
    <AbVariablesSection
      mapping={mapping}
      mIndex={0}
      updateMapping={updateMapping}
      updateVariable={vi.fn()}
      addVariable={vi.fn()}
      removeVariable={vi.fn()}
      customFieldsMapping={{}}
      templates={TEMPLATES}
    />
  );
}

describe('AbVariablesSection', () => {
  it('mostra uma seção por variante, com o status de mapeamento de cada uma', () => {
    render(<Harness onChange={vi.fn()} />);
    expect(screen.getByTestId('ab-variables-variant-A').textContent).toContain('tpl_a');
    expect(screen.getByTestId('ab-variables-variant-A').textContent).toContain('Completo');
    expect(screen.getByTestId('ab-variables-missing-B').textContent).toContain('3 sem mapear');
    // Só a B tem o botão de copiar e o uploader de mídia do próprio template
    expect(screen.queryByTestId('ab-variables-copy-a-A')).toBeNull();
    expect(screen.getByTestId('media-uploader-IMAGE')).toBeTruthy();
  });

  it('"Copiar mapeamento da A" grava o mapeamento dentro da variante B', () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    fireEvent.click(screen.getByTestId('ab-variables-copy-a-B'));

    const saved = onChange.mock.calls.at(-1)[0];
    expect(saved.variables_mapping).toHaveLength(2); // A intacto
    expect(saved.ab_test_config.variants[1].variables_mapping.map((v) => v.value)).toEqual(['name', 'email']);
    // Restou só a mídia de cabeçalho sem mapear
    expect(screen.getByTestId('ab-variables-missing-B').textContent).toContain('1 sem mapear');
  });
});
