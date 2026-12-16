import React from 'react';
import { toast } from 'react-hot-toast';
import TemplateSelectionSection from './TemplateSelectionSection';
import AbTestConfigSection from './AbTestConfigSection';

const ConfigurationStep = ({
    selectedTemplate,
    templates,
    isLoadingTemplates,
    templateSearch,
    setTemplateSearch,
    isTemplateDropdownOpen,
    setIsTemplateDropdownOpen,
    handleTemplateChange,
    selectedTemplateObj,
    templateParams,
    handleParamChange,
    openExpansion,
    chatwootLabels,
    selectedChatwootLabels,
    setSelectedChatwootLabels,
    abTestEnabled,
    setAbTestEnabled,
    abVariants,
    setAbVariants,
    abortOnUtilityToMarketing = true,
    setAbortOnUtilityToMarketing,
    setStep
}) => {
    const validAbVariantsCount = (abVariants || []).filter((v) => v && v.template_name).length;

    const isUtilityCategory = (cat) => {
        const c = String(cat || '').toUpperCase();
        return c === 'UTILITY' || c === 'UTILIDADE';
    };

    const hasAnyUtilityTemplate = abTestEnabled
        ? (abVariants || []).some((v) => {
              const tObj = templates?.find((t) => t.name === v?.template_name);
              return isUtilityCategory(tObj?.category);
          })
        : isUtilityCategory(selectedTemplateObj?.category);

    const handleToggleAbTest = () => {
        const nextEnabled = !abTestEnabled;
        setAbTestEnabled(nextEnabled);
        if (nextEnabled && selectedTemplate && abVariants?.[0] && !abVariants[0].template_name) {
            const tplObj = templates.find((t) => t.name === selectedTemplate);
            setAbVariants((prev) =>
                prev.map((v, idx) =>
                    idx === 0
                        ? { ...v, template_name: selectedTemplate, language: tplObj?.language || 'pt_BR' }
                        : v
                )
            );
        }
    };

    const handleAdvance = () => {
        if (abTestEnabled) {
            if (validAbVariantsCount < 2) {
                toast.error('Selecione pelo menos 2 templates para iniciar o Teste A/B.');
                return;
            }
            const chosenNames = (abVariants || [])
                .map((v) => String(v?.template_name || '').trim().toLowerCase())
                .filter(Boolean);
            if (new Set(chosenNames).size !== chosenNames.length) {
                toast.error('Não é permitido repetir o mesmo template em variantes diferentes do Teste A/B.');
                return;
            }
            for (const v of abVariants || []) {
                if (!v?.template_name) continue;
                const vTplObj = templates.find((t) => t.name === v.template_name);
                const vHeader = vTplObj?.components?.find((c) => c.type === 'HEADER');
                const vNeedsMedia = vHeader && ['IMAGE', 'VIDEO', 'DOCUMENT'].includes(vHeader.format);
                const vMediaVal = v.params?.HEADER_0;
                if (vNeedsMedia && !vMediaVal) {
                    const mediaLabel =
                        vHeader.format === 'IMAGE' ? 'Imagem' : vHeader.format === 'VIDEO' ? 'Vídeo' : 'Documento';
                    toast.error(`A Variante ${v.key} (${v.template_name}) exige uma ${mediaLabel} no cabeçalho.`);
                    return;
                }
            }
            const firstTplName = abVariants.find((v) => v.template_name)?.template_name;
            if (firstTplName && firstTplName !== selectedTemplate && handleTemplateChange) {
                handleTemplateChange({ target: { value: firstTplName } });
            }
            setStep(2);
            return;
        }
        // Verifica se o template tem cabeçalho de mídia obrigatório
        const headerComp = selectedTemplateObj?.components?.find(c => c.type === 'HEADER');
        const needsMedia = headerComp && ['IMAGE', 'VIDEO', 'DOCUMENT'].includes(headerComp.format);

        if (needsMedia && !templateParams['HEADER_0']) {
            const mediaLabel = headerComp.format === 'IMAGE' ? 'Imagem' : headerComp.format === 'VIDEO' ? 'Vídeo' : 'Documento';
            const mediaIcon = headerComp.format === 'IMAGE' ? '🖼️' : headerComp.format === 'VIDEO' ? '🎬' : '📄';

            toast.custom((t) => (
                <div className={`${t.visible ? 'animate-in fade-in slide-in-from-bottom-4' : 'animate-out fade-out'} max-w-sm w-full bg-slate-900 border border-amber-500/30 rounded-2xl shadow-2xl shadow-black/40 p-5 flex gap-4`}>
                    <div className="flex-shrink-0 w-12 h-12 bg-amber-500/10 rounded-xl flex items-center justify-center text-2xl">
                        {mediaIcon}
                    </div>
                    <div className="flex-1 space-y-1">
                        <p className="text-sm font-black text-white">Mídia do Cabeçalho Pendente</p>
                        <p className="text-xs text-slate-400 leading-relaxed">
                            Este template exige uma <span className="text-amber-400 font-bold">{mediaLabel}</span> no cabeçalho.
                            Faça o upload ou cole o link antes de avançar.
                        </p>
                    </div>
                </div>
            ), {
                duration: 5000,
                position: 'top-right'
            });
            return;
        }

        setStep(2);
    };

    return (
        <div className="max-w-4xl mx-auto space-y-10">
            {/* Template Selection Column */}
            <section className="bg-slate-900/60 backdrop-blur-md rounded-[2.5rem] p-10 shadow-2xl border border-white/5 h-fit relative group/conf z-50">
                <div className="absolute -top-12 -left-12 w-32 h-32 bg-green-500/5 blur-3xl rounded-full transition-all group-hover/conf:scale-150"></div>
                
                <div className="flex flex-col sm:flex-row sm:items-center justify-between mb-10 gap-4 relative z-10">
                    <h2 className="text-2xl font-black text-white flex items-center gap-4">
                        <span className="p-3 bg-green-500/10 text-green-400 rounded-2xl border border-green-500/20 shadow-xl shadow-green-500/10">01</span>
                        Configuração do Template
                    </h2>

                    <button
                        type="button"
                        onClick={handleToggleAbTest}
                        data-testid="toggle-ab-test-btn"
                        className={`px-4 py-2.5 rounded-2xl border text-xs font-black uppercase tracking-wider flex items-center gap-2.5 transition-all ${
                            abTestEnabled
                                ? 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40 shadow-lg shadow-indigo-500/10'
                                : 'bg-white/5 hover:bg-white/10 text-slate-300 border-white/10'
                        }`}
                    >
                        <span>🧪</span>
                        <span>{abTestEnabled ? 'Teste A/B Ativado' : 'Ativar Teste A/B'}</span>
                        <span
                            className={`w-8 h-4 rounded-full relative transition-colors ${
                                abTestEnabled ? 'bg-indigo-500' : 'bg-slate-700'
                            }`}
                        >
                            <span
                                className={`absolute top-0.5 w-3 h-3 rounded-full bg-white transition-all ${
                                    abTestEnabled ? 'left-4' : 'left-0.5'
                                }`}
                            />
                        </span>
                    </button>
                </div>

                {abTestEnabled ? (
                    <AbTestConfigSection
                        templates={templates}
                        abVariants={abVariants}
                        setAbVariants={setAbVariants}
                        onPrimaryTemplateChange={handleTemplateChange}
                        onPrimaryParamChange={handleParamChange}
                    />
                ) : (
                    <TemplateSelectionSection 
                        selectedTemplate={selectedTemplate}
                        templates={templates}
                        isLoadingTemplates={isLoadingTemplates}
                        templateSearch={templateSearch}
                        setTemplateSearch={setTemplateSearch}
                        isTemplateDropdownOpen={isTemplateDropdownOpen}
                        setIsTemplateDropdownOpen={setIsTemplateDropdownOpen}
                        handleTemplateChange={handleTemplateChange}
                        selectedTemplateObj={selectedTemplateObj}
                        templateParams={templateParams}
                        handleParamChange={handleParamChange}
                        openExpansion={openExpansion}
                    />
                )}
                {hasAnyUtilityTemplate && setAbortOnUtilityToMarketing && (
                    <div
                        data-testid="utility-guard-toggle-card"
                        className="mt-6 p-4 rounded-2xl bg-amber-500/10 border border-amber-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                    >
                        <div className="space-y-0.5">
                            <p className="text-xs font-black text-amber-300 uppercase tracking-wider flex items-center gap-1.5">
                                <span>🛡️</span> Proteção Utilidade → Marketing
                            </p>
                            <p className="text-[11px] text-slate-300 leading-relaxed">
                                {abTestEnabled
                                    ? 'Se a Meta reclassificar algum template de Utilidade para Marketing durante o disparo, apenas esse template será pausado e o restante migrará para os demais ativos (aborta se nenhum restar). Templates escolhidos como Marketing não são afetados.'
                                    : 'Se a Meta reclassificar este template de Utilidade para Marketing antes ou durante o disparo, o envio será abortado automaticamente para proteger seu orçamento.'}
                            </p>
                        </div>
                        <button
                            type="button"
                            data-testid="utility-guard-toggle-btn"
                            onClick={() => setAbortOnUtilityToMarketing(!abortOnUtilityToMarketing)}
                            className={`px-4 py-2 rounded-xl border text-[11px] font-black uppercase tracking-wider flex items-center gap-2 flex-shrink-0 transition-all ${
                                abortOnUtilityToMarketing
                                    ? 'bg-amber-500/20 text-amber-200 border-amber-400/50'
                                    : 'bg-slate-900/70 text-slate-400 border-white/10'
                            }`}
                        >
                            <span>{abortOnUtilityToMarketing ? 'Ativada' : 'Desativada'}</span>
                            <span
                                className={`w-8 h-4 rounded-full relative transition-colors ${
                                    abortOnUtilityToMarketing ? 'bg-amber-500' : 'bg-slate-700'
                                }`}
                            >
                                <span
                                    className={`absolute top-0.5 w-3 h-3 rounded-full bg-white transition-all ${
                                        abortOnUtilityToMarketing ? 'left-4' : 'left-0.5'
                                    }`}
                                />
                            </span>
                        </button>
                    </div>
                )}
            </section>

            <button 
                id="bulk-advance-btn"
                onClick={handleAdvance}
                disabled={abTestEnabled ? validAbVariantsCount < 2 : !selectedTemplate}
                className="w-full py-8 bg-gradient-to-r from-green-600 to-emerald-500 hover:from-green-500 hover:to-emerald-400 text-white rounded-[2.5rem] font-black text-lg uppercase tracking-[0.4em] shadow-2xl shadow-green-900/40 transition-all active:scale-95 flex items-center justify-center gap-6 group disabled:opacity-30 disabled:cursor-not-allowed"
            >
                Avançar para Contatos
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="4" className="group-hover:translate-x-3 transition-transform"><path d="M5 12h14M12 5l7 7-7 7" /></svg>
            </button>
        </div>
    );
};

export default ConfigurationStep;

