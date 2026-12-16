import React, { useState } from 'react';
import { FiPlus, FiTrash2, FiRefreshCw, FiShield, FiEye, FiEyeOff, FiInfo } from 'react-icons/fi';
import AbVariantTemplateDropdown, { getTemplateVariableLabels } from './AbVariantTemplateDropdown';
import AbTemplateDetailsModal, { getTemplateDetails } from './AbTemplateDetailsModal';
import MediaHeaderUploader from '../common/MediaHeaderUploader';
import TemplatePreview from '../common/TemplatePreview';

const VARIANT_KEYS = ['A', 'B', 'C', 'D'];

const VARIANT_COLORS = {
    A: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
    B: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
    C: 'bg-purple-500/15 text-purple-400 border-purple-500/30',
    D: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
};

const AbTestConfigSection = ({
    templates = [],
    abVariants = [],
    setAbVariants,
    onPrimaryTemplateChange,
    onPrimaryParamChange,
}) => {
    const [openPreviews, setOpenPreviews] = useState({});
    const [detailsKey, setDetailsKey] = useState(null);

    const totalWeight = abVariants.reduce((acc, v) => acc + (Number(v.weight) || 0), 0);
    const isTotalValid = Math.abs(totalWeight - 100) <= 1;

    const handleDivideEqually = () => {
        const count = abVariants.length || 2;
        const base = Math.floor(100 / count);
        const remainder = 100 - base * count;
        setAbVariants(
            abVariants.map((v, idx) => ({
                ...v,
                weight: base + (idx < remainder ? 1 : 0),
            }))
        );
    };

    const handleAddVariant = () => {
        if (abVariants.length >= 4) return;
        const nextKey = VARIANT_KEYS[abVariants.length];
        const nextList = [
            ...abVariants,
            { key: nextKey, template_name: '', language: 'pt_BR', weight: 0, params: {} },
        ];
        const count = nextList.length;
        const base = Math.floor(100 / count);
        const remainder = 100 - base * count;
        setAbVariants(
            nextList.map((v, idx) => ({
                ...v,
                key: VARIANT_KEYS[idx],
                weight: base + (idx < remainder ? 1 : 0),
            }))
        );
    };

    const handleRemoveVariant = (indexToRemove) => {
        if (abVariants.length <= 2) return;
        const filtered = abVariants.filter((_, idx) => idx !== indexToRemove);
        const count = filtered.length;
        const base = Math.floor(100 / count);
        const remainder = 100 - base * count;
        const nextList = filtered.map((v, idx) => ({
            ...v,
            key: VARIANT_KEYS[idx],
            weight: base + (idx < remainder ? 1 : 0),
        }));
        setAbVariants(nextList);
        if (indexToRemove === 0 && onPrimaryTemplateChange && nextList[0]?.template_name) {
            onPrimaryTemplateChange({ target: { value: nextList[0].template_name } });
        }
    };

    const handleVariantTemplateChange = (idx, tplName) => {
        const tplObj = templates.find((t) => t.name === tplName);
        const next = abVariants.map((v, i) =>
            i === idx
                ? {
                      ...v,
                      template_name: tplName,
                      language: tplObj?.language || 'pt_BR',
                      params: {},
                  }
                : v
        );
        setAbVariants(next);
        if (idx === 0 && onPrimaryTemplateChange) {
            onPrimaryTemplateChange({ target: { value: tplName } });
        }
    };

    const handleVariantWeightChange = (idx, rawVal) => {
        const numeric = Math.max(0, Math.min(100, Number(rawVal) || 0));
        setAbVariants(
            abVariants.map((v, i) => (i === idx ? { ...v, weight: numeric } : v))
        );
    };

    const handleVariantParamChange = (idx, paramKey, paramValue) => {
        setAbVariants((prev) =>
            prev.map((v, i) =>
                i === idx
                    ? {
                          ...v,
                          params: {
                              ...(v.params || {}),
                              [paramKey]: paramValue,
                          },
                      }
                    : v
            )
        );
        if (idx === 0 && onPrimaryParamChange) {
            onPrimaryParamChange(paramKey, paramValue);
        }
    };

    const togglePreview = (key) => {
        setOpenPreviews((prev) => ({ ...prev, [key]: !prev[key] }));
    };

    return (
        <div className="space-y-5 mt-4" data-testid="ab-test-config-section">
            {/* Banner de Failover Automático */}
            <div className="flex items-start gap-3 p-3.5 rounded-2xl bg-indigo-500/10 border border-indigo-500/25 text-indigo-200">
                <FiShield className="w-4 h-4 text-indigo-400 flex-shrink-0 mt-0.5" />
                <div className="text-xs leading-relaxed">
                    <span className="font-black text-indigo-300 uppercase tracking-wider">
                        Failover Automático Ativo:
                    </span>{' '}
                    Divida o disparo entre <strong>2 e 4 templates</strong>. Se a Meta pausar ou bloquear algum template
                    (ex.: <code className="text-indigo-300">#132015</code>), os contatos que sofrerem essa falha e o restante
                    da lista migram automaticamente para os templates que continuarem ativos.
                </div>
            </div>

            {/* Cabeçalho das Variantes */}
            <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                    <span className="text-xs font-black uppercase tracking-widest text-slate-400">
                        Variantes ({abVariants.length}/4)
                    </span>
                    <span
                        className={`text-xs font-bold px-2.5 py-1 rounded-full border ${
                            isTotalValid
                                ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                                : 'bg-amber-500/10 text-amber-300 border-amber-500/30'
                        }`}
                    >
                        Soma: {Math.round(totalWeight)}%
                    </span>
                </div>

                <div className="flex items-center gap-2">
                    <button
                        type="button"
                        onClick={handleDivideEqually}
                        className="px-3 py-1.5 rounded-xl bg-white/5 hover:bg-white/10 text-slate-300 border border-white/10 text-xs font-bold flex items-center gap-1.5 transition-all"
                    >
                        <FiRefreshCw className="w-3.5 h-3.5" />
                        Dividir igualmente
                    </button>

                    {abVariants.length < 4 && (
                        <button
                            type="button"
                            onClick={handleAddVariant}
                            data-testid="ab-add-variant-btn"
                            className="px-3 py-1.5 rounded-xl bg-green-500/15 hover:bg-green-500/25 text-green-400 border border-green-500/30 text-xs font-bold flex items-center gap-1.5 transition-all"
                        >
                            <FiPlus className="w-3.5 h-3.5" />
                            Adicionar Variante
                        </button>
                    )}
                </div>
            </div>

            {/* Lista de Variantes */}
            <div className="space-y-3">
                {abVariants.map((variant, idx) => {
                    const key = variant.key || VARIANT_KEYS[idx];
                    const badgeClass = VARIANT_COLORS[key] || VARIANT_COLORS.A;
                    const tplObj = templates.find((t) => t.name === variant.template_name);
                    const headerComp = tplObj?.components?.find((c) => c.type === 'HEADER');
                    const hasMediaHeader =
                        headerComp && ['IMAGE', 'VIDEO', 'DOCUMENT'].includes(headerComp.format);
                    const isPreviewOpen = Boolean(openPreviews[key]);
                    const variantParams = variant.params || {};
                    const details = getTemplateDetails(tplObj, getTemplateVariableLabels);

                    return (
                        <div
                            key={key}
                            data-testid={`ab-variant-row-${key}`}
                            className="p-3.5 rounded-2xl bg-slate-950/60 border border-white/10 space-y-3"
                        >
                            <div className="flex flex-col sm:flex-row sm:flex-wrap sm:items-center gap-2.5">
                                <span
                                    className={`px-2.5 py-1.5 rounded-xl border text-[11px] font-black uppercase tracking-wider text-center sm:w-24 flex-shrink-0 ${badgeClass}`}
                                >
                                    Var. {key}
                                </span>

                                <AbVariantTemplateDropdown
                                    variantKey={key}
                                    value={variant.template_name || ''}
                                    templates={templates}
                                    disabledTemplateNames={abVariants
                                        .filter((_, i) => i !== idx)
                                        .map((v) => v.template_name)
                                        .filter(Boolean)}
                                    onChange={(tplName) => handleVariantTemplateChange(idx, tplName)}
                                />

                                <div className="flex items-center gap-2 flex-shrink-0">
                                    {tplObj && (
                                        <button
                                            type="button"
                                            onClick={() => setDetailsKey(key)}
                                            data-testid={`ab-details-btn-${key}`}
                                            title="Ver variáveis, mídia, categoria e botões do template"
                                            className="px-2.5 py-1.5 rounded-xl border text-[11px] font-bold flex items-center gap-1 transition-all bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-300 border-indigo-500/30"
                                        >
                                            <FiInfo className="w-3.5 h-3.5" />
                                            {details.count > 0 ? `${details.count} ${details.count === 1 ? 'detalhe' : 'detalhes'}` : 'Detalhes'}
                                        </button>
                                    )}

                                    <input
                                        type="number"
                                        min="1"
                                        max="100"
                                        aria-label={`Porcentagem da Variante ${key}`}
                                        value={variant.weight ?? 0}
                                        onChange={(e) => handleVariantWeightChange(idx, e.target.value)}
                                        className="w-16 bg-slate-900 border border-white/10 rounded-xl px-2.5 py-1.5 text-xs text-white text-center font-bold focus:outline-none focus:border-green-500/50"
                                    />
                                    <span className="text-xs font-black text-slate-400">%</span>

                                    {tplObj && (
                                        <button
                                            type="button"
                                            onClick={() => togglePreview(key)}
                                            data-testid={`ab-preview-toggle-${key}`}
                                            title={isPreviewOpen ? 'Ocultar prévia' : 'Ver prévia do template'}
                                            className={`px-2.5 py-1.5 rounded-xl border text-[11px] font-bold flex items-center gap-1 transition-all ${
                                                isPreviewOpen
                                                    ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                                                    : 'bg-white/5 hover:bg-white/10 text-slate-300 border-white/10'
                                            }`}
                                        >
                                            {isPreviewOpen ? (
                                                <FiEyeOff className="w-3.5 h-3.5" />
                                            ) : (
                                                <FiEye className="w-3.5 h-3.5" />
                                            )}
                                            <span className="hidden md:inline">
                                                {isPreviewOpen ? 'Ocultar' : 'Prévia'}
                                            </span>
                                        </button>
                                    )}

                                    {abVariants.length > 2 && (
                                        <button
                                            type="button"
                                            onClick={() => handleRemoveVariant(idx)}
                                            title={`Remover Variante ${key}`}
                                            className="p-1.5 rounded-xl bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/20 transition-all"
                                        >
                                            <FiTrash2 className="w-3.5 h-3.5" />
                                        </button>
                                    )}
                                </div>
                            </div>

                            {/* Upload/Link de mídia do cabeçalho (quando o template possui IMAGE/VIDEO/DOCUMENT) */}
                            {hasMediaHeader && (
                                <div
                                    data-testid={`ab-media-uploader-${key}`}
                                    className="pt-2 border-t border-white/5"
                                >
                                    <MediaHeaderUploader
                                        format={headerComp.format}
                                        templateParams={variantParams}
                                        handleParamChange={(pKey, pVal) =>
                                            handleVariantParamChange(idx, pKey, pVal)
                                        }
                                    />
                                </div>
                            )}

                            {/* Pré-visualização recolhível do template */}
                            {tplObj && isPreviewOpen && (
                                <div
                                    data-testid={`ab-preview-box-${key}`}
                                    className="pt-2 border-t border-white/5"
                                >
                                    <TemplatePreview template={tplObj} params={variantParams} />
                                </div>
                            )}

                            <AbTemplateDetailsModal
                                isOpen={detailsKey === key && Boolean(tplObj)}
                                onClose={() => setDetailsKey(null)}
                                variantKey={key}
                                template={tplObj}
                                details={details}
                            />
                        </div>
                    );
                })}
            </div>
        </div>
    );
};

export default AbTestConfigSection;
