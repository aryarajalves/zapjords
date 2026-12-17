import React, { createRef } from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';

import LabelFoldersMenu from './LabelFoldersMenu';

const setup = (props = {}) => {
    const anchorRef = createRef();
    const onClose = vi.fn();
    const utils = render(
        <div data-testid="container">
            <button ref={anchorRef}>anchor</button>
            <LabelFoldersMenu
                label={{ id: 1, name: 'Tag' }}
                folders={[{ id: 10, name: 'Pasta A' }]}
                currentIds={[]}
                onSave={vi.fn()}
                onClose={onClose}
                anchorRef={anchorRef}
                {...props}
            />
        </div>
    );
    return { ...utils, onClose };
};

describe('LabelFoldersMenu', () => {
    it('renderiza em portal no body com posição fixa', () => {
        setup();
        const menu = screen.getByTestId('label-folders-menu');
        expect(screen.getByTestId('container').contains(menu)).toBe(false);
        expect(menu.parentElement).toBe(document.body);
        expect(menu.className).toContain('fixed');
    });

    it('fecha com Esc sem propagar o evento', () => {
        const { onClose } = setup();
        const outer = vi.fn();
        window.addEventListener('keydown', outer);
        fireEvent.keyDown(document.body, { key: 'Escape' });
        window.removeEventListener('keydown', outer);
        expect(onClose).toHaveBeenCalledTimes(1);
        expect(outer).not.toHaveBeenCalled();
    });

    it('não fecha ao clicar no botão âncora', () => {
        const { onClose } = setup();
        fireEvent.mouseDown(screen.getByText('anchor'));
        expect(onClose).not.toHaveBeenCalled();
        fireEvent.mouseDown(document.body);
        expect(onClose).toHaveBeenCalledTimes(1);
    });
});
