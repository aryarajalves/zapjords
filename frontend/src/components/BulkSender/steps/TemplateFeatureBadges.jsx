import React from 'react';
import { FiImage, FiVideo, FiFileText, FiMousePointer, FiCode } from 'react-icons/fi';
import { getTemplateFeatures } from '../utils/templateFeatures';

const MEDIA_META = {
    IMAGE: { icon: FiImage, label: 'Imagem no cabeçalho' },
    VIDEO: { icon: FiVideo, label: 'Vídeo no cabeçalho' },
    DOCUMENT: { icon: FiFileText, label: 'Documento no cabeçalho' }
};

const BADGE = 'inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md border text-[9px] font-black shrink-0';

// Ícones que mostram se o template tem mídia, botões e variáveis (detalhes no tooltip)
export default function TemplateFeatureBadges({ template }) {
    const { media, buttons, variables } = getTemplateFeatures(template);
    if (!media && buttons.length === 0 && variables.length === 0) return null;
    const mediaMeta = media ? MEDIA_META[media] : null;
    const MediaIcon = mediaMeta?.icon;

    return (
        <span className="inline-flex items-center gap-1 shrink-0" data-testid="template-feature-badges">
            {mediaMeta && (
                <span title={mediaMeta.label} aria-label={mediaMeta.label} className={`${BADGE} bg-sky-500/10 text-sky-300 border-sky-500/20`}>
                    <MediaIcon size={10} />
                </span>
            )}
            {buttons.length > 0 && (
                <span
                    title={`${buttons.length} botão(ões): ${buttons.join(', ')}`}
                    aria-label={`${buttons.length} botões`}
                    className={`${BADGE} bg-emerald-500/10 text-emerald-300 border-emerald-500/20`}
                >
                    <FiMousePointer size={10} />
                    {buttons.length}
                </span>
            )}
            {variables.length > 0 && (
                <span
                    title={`${variables.length} variável(is): ${variables.join(', ')}`}
                    aria-label={`${variables.length} variáveis`}
                    className={`${BADGE} bg-amber-500/10 text-amber-300 border-amber-500/20`}
                >
                    <FiCode size={10} />
                    {variables.length}
                </span>
            )}
        </span>
    );
}
