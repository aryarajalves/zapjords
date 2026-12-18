import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { toast } from 'react-hot-toast';
import TemplateFeatureBadges from './TemplateFeatureBadges';

vi.mock('react-hot-toast', () => ({
    toast: { error: vi.fn(), success: vi.fn() }
}));

vi.mock('../common/MediaHeaderUploader', () => ({
    default: ({ format, handleParamChange }) => (
        <div data-testid="mock-media-uploader">
            <span>Mídia: {format}</span>
            <button type="button" onClick={() => handleParamChange('HEADER_0', 'https://cdn.test/video.mp4')}>
                Simular Upload
            </button>
        </div>
    )
}));
import FollowUpBusinessHours from './FollowUpBusinessHours';
import FollowUpItem from './FollowUpItem';
import FollowUpStepModal from './FollowUpStepModal';
import { getTemplateFeatures } from '../utils/templateFeatures';
import {
    DEFAULT_FOLLOWUP_BUSINESS_HOURS,
    validateBusinessHours,
    toggleBusinessDay
} from '../utils/followupBusinessHours';

const fullTemplate = {
    name: 'promo_video',
    category: 'MARKETING',
    status: 'APPROVED',
    components: [
        { type: 'HEADER', format: 'VIDEO' },
        { type: 'BODY', text: 'Oi {{1}}, sua aula é {{2}}' },
        { type: 'BUTTONS', buttons: [{ type: 'QUICK_REPLY', text: 'Quero' }, { type: 'URL', text: 'Site', url: 'https://x.com/{{1}}' }] }
    ]
};
const plainTemplate = { name: 'simples', status: 'APPROVED', components: [{ type: 'BODY', text: 'Olá!' }] };

describe('getTemplateFeatures', () => {
    it('detecta mídia, botões e variáveis', () => {
        const f = getTemplateFeatures(fullTemplate);
        expect(f.media).toBe('VIDEO');
        expect(f.buttons).toEqual(['Quero', 'Site']);
        expect(f.variables).toEqual(['{{1}}', '{{2}}', 'URL do botão 2']);
    });
    it('template sem nada retorna vazio', () => {
        expect(getTemplateFeatures(plainTemplate)).toEqual({ media: null, buttons: [], variables: [] });
    });
});

describe('TemplateFeatureBadges', () => {
    it('mostra os ícones com tooltip', () => {
        render(<TemplateFeatureBadges template={fullTemplate} />);
        expect(screen.getByTitle('Vídeo no cabeçalho')).toBeInTheDocument();
        expect(screen.getByTitle('2 botão(ões): Quero, Site')).toBeInTheDocument();
        expect(screen.getByTitle(/3 variável\(is\)/)).toBeInTheDocument();
    });
    it('não renderiza nada para template simples', () => {
        const { container } = render(<TemplateFeatureBadges template={plainTemplate} />);
        expect(container).toBeEmptyDOMElement();
    });
});

describe('Horário comercial do follow-up', () => {
    it('valida faixa e dias', () => {
        expect(validateBusinessHours(DEFAULT_FOLLOWUP_BUSINESS_HOURS)).toBeNull();
        expect(validateBusinessHours({ enabled: true, start: '18:00', end: '09:00', days: [0] })).toMatch(/depois do início/);
        expect(validateBusinessHours({ enabled: true, start: '09:00', end: '18:00', days: [] })).toMatch(/dia da semana/);
        expect(toggleBusinessDay([0, 2], 1)).toEqual([0, 1, 2]);
        expect(toggleBusinessDay([0, 1], 1)).toEqual([0]);
    });

    it('padrão vem com todos os dias marcados', () => {
        expect(DEFAULT_FOLLOWUP_BUSINESS_HOURS.days).toEqual([0, 1, 2, 3, 4, 5, 6]);
    });

    it('liga, mostra a faixa e desmarca dia', () => {
        const onChange = vi.fn();
        const { rerender } = render(<FollowUpBusinessHours value={DEFAULT_FOLLOWUP_BUSINESS_HOURS} onChange={onChange} />);
        fireEvent.click(screen.getByRole('switch'));
        expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ enabled: true }));

        rerender(<FollowUpBusinessHours value={{ ...DEFAULT_FOLLOWUP_BUSINESS_HOURS, enabled: true }} onChange={onChange} />);
        fireEvent.click(screen.getByText('Dom'));
        expect(onChange).toHaveBeenLastCalledWith(expect.objectContaining({ days: [0, 1, 2, 3, 4, 5] }));
    });
});

describe('FollowUpItem card compacto e FollowUpStepModal prévia', () => {
    it('card compacto exibe #1, template, momento e ícones de mídia/botões/variáveis', () => {
        const onOpen = vi.fn();
        render(
            <FollowUpItem
                followup={{
                    id: 1,
                    template_name: 'promo_video',
                    schedule_type: 'relative',
                    relative_delay_hours: 13,
                    business_hours: { enabled: true, start: '09:00', end: '18:00', days: [0, 1, 2, 3, 4] }
                }}
                index={0}
                templates={[fullTemplate]}
                onOpen={onOpen}
            />
        );
        expect(screen.getByText('#1')).toBeInTheDocument();
        expect(screen.getByText('promo_video')).toBeInTheDocument();
        expect(screen.getByText('13h após o anterior')).toBeInTheDocument();
        expect(screen.getByText('09:00–18:00')).toBeInTheDocument();
        expect(screen.getByTitle('Vídeo no cabeçalho')).toBeInTheDocument();
        fireEvent.click(screen.getByTestId('followup-step-card-0'));
        expect(onOpen).toHaveBeenCalledTimes(1);
    });

    it('modal grande é renderizado via portal no document.body centralizado na tela', () => {
        const { container } = render(
            <FollowUpStepModal
                isOpen={true}
                followup={{ id: 1, template_name: 'promo_video', schedule_type: 'relative', relative_delay_hours: 24 }}
                index={0}
                totalSteps={1}
                templates={[fullTemplate]}
                onClose={vi.fn()}
                onUpdate={vi.fn()}
                onPrev={vi.fn()}
                onNext={vi.fn()}
                onDuplicate={vi.fn()}
                onRemove={vi.fn()}
            />
        );
        const modal = screen.getByTestId('followup-step-modal');
        expect(container.contains(modal)).toBe(false);
        expect(document.body.contains(modal)).toBe(true);
    });

    it('modal grande mostra a prévia do template escolhido', () => {
        render(
            <FollowUpStepModal
                isOpen={true}
                followup={{ id: 1, template_name: 'promo_video', schedule_type: 'relative', relative_delay_hours: 24 }}
                index={0}
                totalSteps={1}
                templates={[fullTemplate]}
                onClose={vi.fn()}
                onUpdate={vi.fn()}
                onPrev={vi.fn()}
                onNext={vi.fn()}
                onDuplicate={vi.fn()}
                onRemove={vi.fn()}
            />
        );
        expect(screen.getByTestId('followup-preview-0')).toBeInTheDocument();
        expect(screen.getByTestId('followup-preview-0').textContent).toContain('sua aula é');
    });

    it('modal grande sem template não mostra prévia do balão', () => {
        render(
            <FollowUpStepModal
                isOpen={true}
                followup={{ id: 1, template_name: '', schedule_type: 'relative' }}
                index={0}
                totalSteps={1}
                templates={[fullTemplate]}
                onClose={vi.fn()}
                onUpdate={vi.fn()}
                onPrev={vi.fn()}
                onNext={vi.fn()}
                onDuplicate={vi.fn()}
                onRemove={vi.fn()}
            />
        );
        expect(screen.queryByTestId('followup-preview-0')).toBeNull();
        expect(screen.getByText('Nenhum template selecionado')).toBeInTheDocument();
    });

    it('impede Concluir com toast.error se faltar mídia ou variável obrigatória, e permite após preencher', () => {
        toast.error.mockReset();
        const onClose = vi.fn();

        const Wrapper = () => {
            const [step, setStep] = React.useState({
                id: 1,
                template_name: 'promo_video',
                schedule_type: 'relative',
                relative_delay_hours: 24,
                template_params: {}
            });
            return (
                <FollowUpStepModal
                    isOpen={true}
                    followup={step}
                    index={0}
                    totalSteps={1}
                    templates={[fullTemplate]}
                    onClose={onClose}
                    onUpdate={setStep}
                    onPrev={vi.fn()}
                    onNext={vi.fn()}
                    onDuplicate={vi.fn()}
                    onRemove={vi.fn()}
                />
            );
        };

        render(<Wrapper />);
        expect(screen.getByTestId('mock-media-uploader')).toBeInTheDocument();
        expect(screen.getByTestId('followup-var-input-BODY_0')).toBeInTheDocument();
        expect(screen.getByTestId('followup-var-input-BODY_1')).toBeInTheDocument();

        // Sem mídia: bloqueia Concluir
        fireEvent.click(screen.getByTestId('followup-modal-done-btn'));
        expect(toast.error).toHaveBeenCalledWith(expect.stringMatching(/vídeo obrigatório/i));
        expect(onClose).not.toHaveBeenCalled();

        // Preenche mídia, mas falta variável {{1}}
        fireEvent.click(screen.getByText('Simular Upload'));
        fireEvent.click(screen.getByTestId('followup-modal-done-btn'));
        expect(toast.error).toHaveBeenLastCalledWith(expect.stringMatching(/variável obrigatória/i));
        expect(onClose).not.toHaveBeenCalled();

        // Preenche todas as variáveis e conclui com sucesso (usando Campos Mágicos em BODY_0)
        fireEvent.click(screen.getByTestId('followup-var-magic-btn-BODY_0'));
        expect(screen.getByTestId('followup-var-magic-menu-BODY_0')).toBeInTheDocument();
        expect(screen.getByText('Primeiro Nome')).toBeInTheDocument();
        expect(screen.getByText('E-mail')).toBeInTheDocument();
        fireEvent.click(screen.getByText('Primeiro Nome'));
        expect(screen.getByTestId('followup-var-input-BODY_0')).toHaveValue('{{primeiro_nome}}');

        fireEvent.change(screen.getByTestId('followup-var-input-BODY_1'), { target: { value: '20h' } });
        fireEvent.change(screen.getByTestId('followup-var-input-BUTTONS_1'), { target: { value: 'abc' } });
        fireEvent.click(screen.getByTestId('followup-modal-done-btn'));
        expect(onClose).toHaveBeenCalledTimes(1);
    });
});
