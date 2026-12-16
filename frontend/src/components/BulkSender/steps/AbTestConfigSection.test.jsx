import React, { useState } from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import AbTestConfigSection from './AbTestConfigSection';
import { extractAbCombinedVariables } from '../hooks/bulkSender/templateUtils';

vi.mock('../common/MediaHeaderUploader', () => ({
    default: ({ format }) => <div data-testid={`mock-media-uploader-${format}`}>Media Uploader ({format})</div>,
}));

vi.mock('../common/TemplatePreview', () => ({
    default: ({ template }) => <div data-testid={`mock-preview-${template?.name}`}>Preview {template?.name}</div>,
}));

const MOCK_TEMPLATES = [
    { name: 'z_template_comum', category: 'MARKETING', status: 'APPROVED', language: 'pt_BR', is_pinned: false, components: [{ type: 'BODY', text: 'Oi!' }] },
    { name: 'a_template_normal', category: 'UTILITY', status: 'APPROVED', language: 'pt_BR', is_pinned: false, components: [{ type: 'BODY', text: 'Olá!' }] },
    {
        name: 'm_template_fixado_imagem',
        category: 'MARKETING',
        status: 'APPROVED',
        language: 'pt_BR',
        is_pinned: true,
        components: [
            { type: 'HEADER', format: 'IMAGE' },
            { type: 'BODY', text: 'Oi {{1}}, confira a oferta {{2}}!' },
        ],
    },
    { name: 'b_template_fixado', category: 'MARKETING', status: 'APPROVED', language: 'pt_BR', is_pinned: true, components: [{ type: 'BODY', text: 'Fixado!' }, { type: 'BUTTONS', buttons: [{ type: 'QUICK_REPLY', text: 'Sim' }] }] },
];

function Wrapper({ onPrimaryTemplateChange = vi.fn(), onPrimaryParamChange = vi.fn() }) {
    const [variants, setVariants] = useState([
        { key: 'A', template_name: '', language: 'pt_BR', weight: 50, params: {} },
        { key: 'B', template_name: '', language: 'pt_BR', weight: 50, params: {} },
    ]);
    return (
        <AbTestConfigSection
            templates={MOCK_TEMPLATES}
            abVariants={variants}
            setAbVariants={setVariants}
            onPrimaryTemplateChange={onPrimaryTemplateChange}
            onPrimaryParamChange={onPrimaryParamChange}
        />
    );
}

describe('AbTestConfigSection', () => {
    it('renders initial A and B variants with 50/50 split and failover banner', () => {
        render(<Wrapper />);
        expect(screen.getByTestId('ab-variant-row-A')).toBeTruthy();
        expect(screen.getByTestId('ab-variant-row-B')).toBeTruthy();
        expect(screen.getByText(/Failover Automático Ativo/i)).toBeTruthy();
        expect(screen.getByText(/Soma: 100%/i)).toBeTruthy();
    });

    it('lists pinned templates first in the compact dropdown and filters by typing', () => {
        render(<Wrapper />);
        fireEvent.click(screen.getByTestId('ab-dropdown-trigger-A'));

        const menu = screen.getByTestId('ab-dropdown-menu-A');
        const optionButtons = Array.from(menu.querySelectorAll('button[data-testid^="ab-dropdown-option-A-"]'));
        const names = optionButtons.map((btn) => btn.getAttribute('data-testid').replace('ab-dropdown-option-A-', ''));

        // Fixados (b_template_fixado, m_template_fixado_imagem) devem vir antes dos não fixados
        expect(names.slice(0, 2)).toEqual(['b_template_fixado', 'm_template_fixado_imagem']);
        expect(names.slice(2)).toEqual(['a_template_normal', 'z_template_comum']);

        // Filtro digitável
        const searchInput = screen.getByLabelText('Filtrar template da Variante A');
        fireEvent.change(searchInput, { target: { value: 'imagem' } });

        const filteredButtons = Array.from(menu.querySelectorAll('button[data-testid^="ab-dropdown-option-A-"]'));
        expect(filteredButtons).toHaveLength(1);
        expect(filteredButtons[0].getAttribute('data-testid')).toBe('ab-dropdown-option-A-m_template_fixado_imagem');
    });

    it('renders the dropdown menu in a portal on document.body so it is never clipped', () => {
        const { container } = render(<Wrapper />);
        fireEvent.click(screen.getByTestId('ab-dropdown-trigger-A'));

        const menu = screen.getByTestId('ab-dropdown-menu-A');
        expect(menu.parentElement).toBe(document.body);
        expect(container.contains(menu)).toBe(false);
        expect(menu.className).toContain('fixed');

        // Clicar numa opção do portal não fecha antes de selecionar
        fireEvent.mouseDown(menu);
        expect(screen.getByTestId('ab-dropdown-menu-A')).toBeTruthy();

        // Clicar fora fecha
        fireEvent.mouseDown(document.body);
        expect(screen.queryByTestId('ab-dropdown-menu-A')).toBeNull();
    });

    it('shows MediaHeaderUploader when selected template has media header and toggles collapsible preview', () => {
        const onPrimary = vi.fn();
        render(<Wrapper onPrimaryTemplateChange={onPrimary} />);

        fireEvent.click(screen.getByTestId('ab-dropdown-trigger-A'));
        fireEvent.click(screen.getByTestId('ab-dropdown-option-A-m_template_fixado_imagem'));

        expect(onPrimary).toHaveBeenCalledWith({ target: { value: 'm_template_fixado_imagem' } });
        expect(screen.getByTestId('ab-media-uploader-A')).toBeTruthy();
        expect(screen.getByTestId('mock-media-uploader-IMAGE')).toBeTruthy();

        // Prévia começa recolhida e abre ao clicar no botão Prévia
        expect(screen.queryByTestId('ab-preview-box-A')).toBeNull();
        fireEvent.click(screen.getByTestId('ab-preview-toggle-A'));
        expect(screen.getByTestId('ab-preview-box-A')).toBeTruthy();
        expect(screen.getByTestId('mock-preview-m_template_fixado_imagem')).toBeTruthy();
    });

    it('allows adding up to 4 variants (A, B, C, D) and hides add button at 4', () => {
        render(<Wrapper />);
        fireEvent.click(screen.getByTestId('ab-add-variant-btn'));
        expect(screen.getByTestId('ab-variant-row-C')).toBeTruthy();

        fireEvent.click(screen.getByTestId('ab-add-variant-btn'));
        expect(screen.getByTestId('ab-variant-row-D')).toBeTruthy();

        expect(screen.queryByTestId('ab-add-variant-btn')).toBeNull();
        expect(screen.getByText(/Soma: 100%/i)).toBeTruthy();
    });

    it('recalculates equal weights when clicking Dividir igualmente', () => {
        render(<Wrapper />);
        const weightA = screen.getByLabelText('Porcentagem da Variante A');
        fireEvent.change(weightA, { target: { value: '80' } });

        fireEvent.click(screen.getByText(/Dividir igualmente/i));
        expect(screen.getByLabelText('Porcentagem da Variante A').value).toBe('50');
        expect(screen.getByLabelText('Porcentagem da Variante B').value).toBe('50');
    });

    it('disables already selected templates in other variants and displays variable count badge', () => {
        render(<Wrapper />);

        // Abre dropdown A: a opção mostra um único selo com a contagem de variáveis
        fireEvent.click(screen.getByTestId('ab-dropdown-trigger-A'));
        const varBadgeInOption = screen.getByTestId('ab-option-var-badge-A-m_template_fixado_imagem');
        expect(varBadgeInOption.textContent).toBe('2 var.');
        expect(varBadgeInOption.getAttribute('title')).toContain('{{1}}, {{2}}');
        expect(screen.getByTestId('ab-option-btn-badge-A-b_template_fixado').textContent).toBe('🔘 1 botão');
        expect(screen.queryByTestId('ab-option-btn-badge-A-m_template_fixado_imagem')).toBeNull();

        // Seleciona m_template_fixado_imagem: o botão selecionado não tem mais selos
        fireEvent.click(screen.getByTestId('ab-dropdown-option-A-m_template_fixado_imagem'));
        expect(screen.queryByTestId('ab-selected-var-badge-A')).toBeNull();
        expect(screen.getByTestId('ab-dropdown-trigger-A').textContent).toBe('m_template_fixado_imagem');

        // Abre dropdown B e garante que m_template_fixado_imagem está desabilitado ("Em uso")
        fireEvent.click(screen.getByTestId('ab-dropdown-trigger-B'));
        const optionInB = screen.getByTestId('ab-dropdown-option-B-m_template_fixado_imagem');
        expect(optionInB.disabled).toBe(true);
        expect(optionInB.textContent).toContain('Em uso');
    });

    it('shows a single details button that opens a popup with variables, media, category and buttons', () => {
        render(<Wrapper />);
        expect(screen.queryByTestId('ab-details-btn-A')).toBeNull();

        fireEvent.click(screen.getByTestId('ab-dropdown-trigger-A'));
        fireEvent.click(screen.getByTestId('ab-dropdown-option-A-m_template_fixado_imagem'));

        // 2 variáveis + 1 mídia = 3 detalhes
        const detailsBtn = screen.getByTestId('ab-details-btn-A');
        expect(detailsBtn.textContent).toContain('3 detalhes');

        fireEvent.click(detailsBtn);
        const modal = screen.getByTestId('ab-details-modal-A');
        expect(modal.textContent).toContain('m_template_fixado_imagem');
        expect(modal.textContent).toContain('MARKETING');
        expect(modal.textContent).toContain('Imagem');
        expect(screen.getByTestId('ab-details-vars-A').textContent).toBe('{{1}}{{2}}');

        fireEvent.click(screen.getByLabelText('Fechar detalhes'));
        expect(screen.queryByTestId('ab-details-modal-A')).toBeNull();
    });

    it('renders the dropdown menu above modals (z-index higher than z-[10000])', () => {
        render(<Wrapper />);
        fireEvent.click(screen.getByTestId('ab-dropdown-trigger-B'));
        expect(screen.getByTestId('ab-dropdown-menu-B').className).toContain('z-[100000]');
    });

    it('extractAbCombinedVariables unifies variables from all A/B variants (e.g. A has {{1}}, B has {{1}} and {{2}})', () => {
        const templates = [
            { name: 'tpl_a', components: [{ type: 'BODY', text: 'Oi {{1}}' }] },
            { name: 'tpl_b', components: [{ type: 'BODY', text: 'Olá {{1}}, seu código é {{2}}' }] },
        ];
        const variants = [
            { key: 'A', template_name: 'tpl_a', params: {} },
            { key: 'B', template_name: 'tpl_b', params: {} },
        ];

        const combined = extractAbCombinedVariables(variants, templates);
        expect(combined).toEqual([
            { key: 'BODY_0', label: '{{1}} (Var. A, B)' },
            { key: 'BODY_1', label: '{{2}} (Var. B)' },
        ]);
    });
});
