import { useRef, useState, useEffect, useCallback } from 'react';

const DRAG_THRESHOLD_PX = 5;

/**
 * Hook para rolagem horizontal segurando o botão esquerdo do mouse (Drag-to-Scroll).
 * Permite iniciar o arraste sobre células e botões sem disparar cliques acidentais ao soltar.
 */
export function useHorizontalDragScroll() {
  const containerRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const stateRef = useRef({
    isDown: false,
    startX: 0,
    scrollLeft: 0,
    hasMoved: false,
  });
  const suppressNextClickRef = useRef(false);

  const handleMouseDown = useCallback((e) => {
    if (e.button !== 0) return;

    const target = e.target;
    if (target?.closest?.('input, textarea, select, [data-no-drag]')) {
      return;
    }

    const container = containerRef.current;
    if (!container) return;

    stateRef.current = {
      isDown: true,
      startX: e.clientX ?? e.pageX ?? 0,
      scrollLeft: container.scrollLeft,
      hasMoved: false,
    };
    suppressNextClickRef.current = false;
  }, []);

  const handleClickCapture = useCallback((e) => {
    if (suppressNextClickRef.current) {
      e.preventDefault();
      e.stopPropagation();
      suppressNextClickRef.current = false;
    }
  }, []);

  useEffect(() => {
    const handleMouseMove = (e) => {
      if (!stateRef.current.isDown) return;
      const container = containerRef.current;
      if (!container) return;

      const currentX = e.clientX ?? e.pageX ?? 0;
      const deltaX = currentX - stateRef.current.startX;

      if (!stateRef.current.hasMoved && Math.abs(deltaX) > DRAG_THRESHOLD_PX) {
        stateRef.current.hasMoved = true;
        setIsDragging(true);
      }

      if (stateRef.current.hasMoved) {
        e.preventDefault();
        container.scrollLeft = stateRef.current.scrollLeft - deltaX;
      }
    };

    const finishDrag = () => {
      if (!stateRef.current.isDown) return;
      const moved = stateRef.current.hasMoved;
      stateRef.current.isDown = false;
      stateRef.current.hasMoved = false;
      setIsDragging(false);

      if (moved) {
        suppressNextClickRef.current = true;
        setTimeout(() => {
          suppressNextClickRef.current = false;
        }, 0);
      }
    };

    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', finishDrag);
    window.addEventListener('blur', finishDrag);

    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', finishDrag);
      window.removeEventListener('blur', finishDrag);
    };
  }, []);

  return {
    containerRef,
    isDragging,
    dragScrollProps: {
      ref: containerRef,
      onMouseDown: handleMouseDown,
      onClickCapture: handleClickCapture,
    },
  };
}
