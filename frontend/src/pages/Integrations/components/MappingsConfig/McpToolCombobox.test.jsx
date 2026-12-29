import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import McpToolCombobox from './McpToolCombobox';

const SAMPLE_TOOLS = [
  { name: 'create_student', description: 'Cria aluno' },
  { name: 'grant_course_access', description: 'Libera curso' },
];

describe('McpToolCombobox - posicionamento imediato sem piscar em (0, 0)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('calcula a posição síncrona ao abrir e nunca renderiza em top: 0, left: 0', () => {
    // Espiona as posições intermediárias durante o primeiro render do portal
    const observedPositions = [];
    const origCreateElement = document.createElement.bind(document);

    render(
      <McpToolCombobox
        tools={SAMPLE_TOOLS}
        value="create_student"
        onChange={vi.fn()}
        ariaLabel="Ferramenta MCP"
      />
    );

    const trigger = screen.getByRole('button', { name: 'Ferramenta MCP' });
    vi.spyOn(trigger, 'getBoundingClientRect').mockReturnValue({
      top: 220,
      bottom: 256,
      left: 480,
      right: 840,
      width: 360,
      height: 36,
      x: 480,
      y: 220,
      toJSON: () => {},
    });

    const origAppendChild = document.body.appendChild.bind(document.body);
    vi.spyOn(document.body, 'appendChild').mockImplementation((node) => {
      if (node?.nodeType === 1 && node.style?.position === 'fixed') {
        observedPositions.push({ top: node.style.top, left: node.style.left });
      }
      return origAppendChild(node);
    });

    fireEvent.click(trigger);

    expect(observedPositions.length).toBeGreaterThan(0);
    // No primeiro instante em que entra no DOM, já deve estar em left: 480px e top: 260px (nunca 0px, 0px!)
    expect(observedPositions[0].left).toBe('480px');
    expect(observedPositions[0].top).toBe('260px');
  });

  it('abre acima do botão quando próximo ao rodapé da janela', () => {
    Object.defineProperty(window, 'innerHeight', { writable: true, configurable: true, value: 760 });
    Object.defineProperty(window, 'innerWidth', { writable: true, configurable: true, value: 1280 });

    render(
      <McpToolCombobox
        tools={SAMPLE_TOOLS}
        value="create_student"
        onChange={vi.fn()}
        ariaLabel="Ferramenta MCP"
      />
    );

    const trigger = screen.getByRole('button', { name: 'Ferramenta MCP' });
    vi.spyOn(trigger, 'getBoundingClientRect').mockReturnValue({
      top: 680,
      bottom: 716,
      left: 400,
      right: 760,
      width: 360,
      height: 36,
      x: 400,
      y: 680,
      toJSON: () => {},
    });

    fireEvent.click(trigger);
    const listbox = screen.getByRole('listbox');
    const portalEl = listbox.parentElement;
    const topPx = parseFloat(portalEl.style.top);
    // Deve abrir acima do trigger (top < 680) e não cobrindo o botão
    expect(topPx).toBeLessThan(680);
    expect(topPx + 280).toBeLessThanOrEqual(680);
  });
});
