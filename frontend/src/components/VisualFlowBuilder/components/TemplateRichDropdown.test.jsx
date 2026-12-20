import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import TemplateRichDropdown, { extractTemplateMeta } from './TemplateRichDropdown';

const sampleTemplates = [
    {
        name: 'disparo_vip',
        language: 'pt_BR',
        category: 'MARKETING',
        is_pinned: true,
        components: [
            { type: 'HEADER', format: 'IMAGE' },
            { type: 'BODY', text: 'Oi {{1}}, seu código é {{2}}' },
            { type: 'BUTTONS', buttons: [{ type: 'QUICK_REPLY', text: 'Quero' }] },
        ],
    },
    {
        name: 'aviso_entrega',
        language: 'pt_BR',
        category: 'UTILITY',
        is_pinned: false,
        components: [{ type: 'BODY', text: 'Seu pedido saiu!' }],
    },
];

describe('TemplateRichDropdown', () => {
    it('extrai corretamente categoria, mídia, variáveis e botões', () => {
        expect(extractTemplateMeta(sampleTemplates[0])).toEqual({
            category: 'MARKETING',
            mediaType: 'IMAGE',
            varsCount: 2,
            buttonsCount: 1,
        });
        expect(extractTemplateMeta(sampleTemplates[1])).toEqual({
            category: 'UTILITY',
            mediaType: null,
            varsCount: 0,
            buttonsCount: 0,
        });
    });

    it('abre dropdown compacto com badges, filtra por busca e seleciona template', () => {
        const onChange = vi.fn();
        render(<TemplateRichDropdown templates={sampleTemplates} value="" onChange={onChange} />);

        fireEvent.click(screen.getByRole('button', { name: /Selecione um Template/i }));
        expect(screen.getByText('MARKETING')).toBeInTheDocument();
        expect(screen.getByText('UTILITY')).toBeInTheDocument();
        expect(screen.getByText('Img')).toBeInTheDocument();
        expect(screen.getByText('2 var')).toBeInTheDocument();
        expect(screen.getByText('1 btn')).toBeInTheDocument();

        const search = screen.getByPlaceholderText('Buscar template...');
        fireEvent.change(search, { target: { value: 'aviso' } });
        expect(screen.queryByText(/disparo_vip/)).not.toBeInTheDocument();

        fireEvent.click(screen.getByText(/aviso_entrega/));
        expect(onChange).toHaveBeenCalledWith('aviso_entrega');
    });
});
