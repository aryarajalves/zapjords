import React, { useState } from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ConfigurationStep from './ConfigurationStep';

vi.mock('./TemplateSelectionSection', () => ({
    default: () => <div data-testid="mock-template-selection" />,
}));

vi.mock('./AbTestConfigSection', () => ({
    default: () => <div data-testid="mock-ab-section" />,
}));

const TEMPLATES = [
    { name: 'tpl_util', category: 'UTILITY', status: 'APPROVED', components: [] },
    { name: 'tpl_mkt', category: 'MARKETING', status: 'APPROVED', components: [] },
];

function RenderStep({ initialTemplate, abEnabled = false, initialVariants = [] }) {
    const [guard, setGuard] = useState(true);
    return (
        <ConfigurationStep
            selectedTemplate={initialTemplate}
            selectedTemplateObj={TEMPLATES.find((t) => t.name === initialTemplate)}
            templates={TEMPLATES}
            templateParams={{}}
            abTestEnabled={abEnabled}
            setAbTestEnabled={vi.fn()}
            abVariants={initialVariants}
            setAbVariants={vi.fn()}
            abortOnUtilityToMarketing={guard}
            setAbortOnUtilityToMarketing={setGuard}
            setStep={vi.fn()}
        />
    );
}

describe('ConfigurationStep - Proteção Utilidade -> Marketing', () => {
    it('shows utility guard toggle enabled by default when UTILITY template is selected and toggles state', () => {
        render(<RenderStep initialTemplate="tpl_util" />);
        expect(screen.getByTestId('utility-guard-toggle-card')).toBeTruthy();

        const btn = screen.getByTestId('utility-guard-toggle-btn');
        expect(btn.textContent).toContain('Ativada');

        fireEvent.click(btn);
        expect(btn.textContent).toContain('Desativada');
    });

    it('hides utility guard toggle when only MARKETING template is selected', () => {
        render(<RenderStep initialTemplate="tpl_mkt" />);
        expect(screen.queryByTestId('utility-guard-toggle-card')).toBeNull();
    });

    it('shows utility guard toggle in A/B mode when at least one variant is UTILITY', () => {
        render(
            <RenderStep
                initialTemplate="tpl_mkt"
                abEnabled={true}
                initialVariants={[
                    { key: 'A', template_name: 'tpl_mkt', weight: 50 },
                    { key: 'B', template_name: 'tpl_util', weight: 50 },
                ]}
            />
        );
        expect(screen.getByTestId('utility-guard-toggle-card')).toBeTruthy();
    });
});
