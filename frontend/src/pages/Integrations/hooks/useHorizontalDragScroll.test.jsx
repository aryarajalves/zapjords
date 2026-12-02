import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { useHorizontalDragScroll } from './useHorizontalDragScroll';

function TestScrollBox({ onButtonClick }) {
  const { isDragging, dragScrollProps } = useHorizontalDragScroll();
  return (
    <div
      {...dragScrollProps}
      data-testid="scroll-box"
      data-dragging={String(isDragging)}
    >
      <button type="button" onClick={onButtonClick}>
        Copiar Link
      </button>
      <input aria-label="Campo" />
    </div>
  );
}

describe('useHorizontalDragScroll', () => {
  it('rola horizontalmente ao segurar botão esquerdo e arrastar para esquerda/direita', () => {
    render(<TestScrollBox onButtonClick={vi.fn()} />);
    const box = screen.getByTestId('scroll-box');
    box.scrollLeft = 100;

    fireEvent.mouseDown(box, { button: 0, clientX: 200 });
    fireEvent.mouseMove(window, { clientX: 120 });

    expect(box).toHaveAttribute('data-dragging', 'true');
    expect(box.scrollLeft).toBe(180);

    fireEvent.mouseMove(window, { clientX: 250 });
    expect(box.scrollLeft).toBe(50);

    fireEvent.mouseUp(window);
    expect(box).toHaveAttribute('data-dragging', 'false');
  });

  it('não ativa arraste nem bloqueia clique quando movimento é menor ou igual ao threshold (5px)', () => {
    const onButtonClick = vi.fn();
    render(<TestScrollBox onButtonClick={onButtonClick} />);
    const box = screen.getByTestId('scroll-box');
    const btn = screen.getByRole('button', { name: /Copiar Link/i });
    box.scrollLeft = 40;

    fireEvent.mouseDown(btn, { button: 0, clientX: 100 });
    fireEvent.mouseMove(window, { clientX: 104 });

    expect(box).toHaveAttribute('data-dragging', 'false');
    expect(box.scrollLeft).toBe(40);

    fireEvent.mouseUp(window);
    fireEvent.click(btn);
    expect(onButtonClick).toHaveBeenCalledTimes(1);
  });

  it('suprime clique acidental em botão após arrastar mais de 5px', () => {
    const onButtonClick = vi.fn();
    render(<TestScrollBox onButtonClick={onButtonClick} />);
    const box = screen.getByTestId('scroll-box');
    const btn = screen.getByRole('button', { name: /Copiar Link/i });
    box.scrollLeft = 10;

    fireEvent.mouseDown(btn, { button: 0, clientX: 100 });
    fireEvent.mouseMove(window, { clientX: 60 });
    expect(box).toHaveAttribute('data-dragging', 'true');
    expect(box.scrollLeft).toBe(50);

    fireEvent.mouseUp(window);
    fireEvent.click(btn);
    expect(onButtonClick).not.toHaveBeenCalled();

    // Clique subsequente normal volta a funcionar
    fireEvent.click(btn);
    expect(onButtonClick).toHaveBeenCalledTimes(1);
  });

  it('ignora botão direito do mouse', () => {
    render(<TestScrollBox onButtonClick={vi.fn()} />);
    const box = screen.getByTestId('scroll-box');
    box.scrollLeft = 30;

    fireEvent.mouseDown(box, { button: 2, clientX: 150 });
    fireEvent.mouseMove(window, { clientX: 50 });

    expect(box).toHaveAttribute('data-dragging', 'false');
    expect(box.scrollLeft).toBe(30);
  });

  it('não inicia arraste quando mousedown ocorre dentro de input', () => {
    render(<TestScrollBox onButtonClick={vi.fn()} />);
    const box = screen.getByTestId('scroll-box');
    const input = screen.getByLabelText(/Campo/i);
    box.scrollLeft = 30;

    fireEvent.mouseDown(input, { button: 0, clientX: 150 });
    fireEvent.mouseMove(window, { clientX: 50 });

    expect(box).toHaveAttribute('data-dragging', 'false');
    expect(box.scrollLeft).toBe(30);
  });
});
