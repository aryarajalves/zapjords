import React from 'react';
import TemplatePreview from '../../../BulkSender/common/TemplatePreview';
import MediaHeaderUploader from '../../../BulkSender/common/MediaHeaderUploader';
import TemplateSelectorDropdown from '../../TemplateSelectorDropdown';
import ButtonActionsSection from '../../../BulkSender/steps/ButtonActionsSection';
import AbTestConfigSection from '../../../BulkSender/steps/AbTestConfigSection';
import { extractAbCombinedVariables } from '../../../BulkSender/hooks/bulkSender/templateUtils';
import {
  extractTemplateButtons,
  extractTemplateVariables,
  getHeaderFormat
} from '../utils/templateParamUtils';

export default function ViewMessageModalEditMode({
  templates,
  selectedTemplateName,
  setSelectedTemplateName,
  selectedTemplateObj,
  templateParams,
  setTemplateParams,
  handleParamChange,
  buttonActions,
  setButtonActions,
  abTestEnabled = false,
  setAbTestEnabled,
  abVariants = [],
  setAbVariants,
  abortOnUtilityToMarketing = true,
  setAbortOnUtilityToMarketing,
  funnels
}) {
  const headerFormat = getHeaderFormat(selectedTemplateObj);
  const templateVars = abTestEnabled
    ? extractAbCombinedVariables(abVariants, templates).filter((v) => v.key !== 'HEADER_0')
    : extractTemplateVariables(selectedTemplateObj);
  const templateButtons = extractTemplateButtons(selectedTemplateObj);
  const hasAnyUtilityTemplate = abTestEnabled
    ? (abVariants || []).some((v) => {
        if (!v?.template_name) return false;
        const tpl = (templates || []).find((t) => t.name === v.template_name);
        return String(tpl?.category || '').toUpperCase() === 'UTILITY';
      })
    : String(selectedTemplateObj?.category || '').toUpperCase() === 'UTILITY';

  return (
    <div className="space-y-6">
      {/* Toggle Teste A/B na Edição do Disparo Recorrente */}
      {setAbTestEnabled && (
        <div className="flex flex-wrap items-center justify-between gap-3 p-4 rounded-2xl bg-slate-950/60 border border-white/10">
          <div>
            <p className="text-xs font-black text-white uppercase tracking-wider flex items-center gap-1.5">
              <span>🧪</span> Teste A/B com Failover Automático
            </p>
            <p className="text-[11px] text-slate-400">
              Alterne entre 2 e 4 templates nesta recorrência para evitar interrupção se a Meta pausar algum.
            </p>
          </div>
          <button
            type="button"
            data-testid="recurring-edit-ab-toggle"
            onClick={() => setAbTestEnabled(!abTestEnabled)}
            className={`px-4 py-2 rounded-xl border text-xs font-black uppercase tracking-wider transition-all ${
              abTestEnabled
                ? 'bg-indigo-500/20 text-indigo-300 border-indigo-400/50'
                : 'bg-white/5 text-slate-300 border-white/10 hover:bg-white/10'
            }`}
          >
            {abTestEnabled ? 'Ativado' : 'Ativar Teste A/B'}
          </button>
        </div>
      )}

      {/* Seleção de Template Único ou Variantes A/B */}
      {abTestEnabled ? (
        <AbTestConfigSection
          templates={templates}
          abVariants={abVariants}
          setAbVariants={setAbVariants}
          onPrimaryTemplateChange={(e) => setSelectedTemplateName(e.target.value)}
          onPrimaryParamChange={handleParamChange}
        />
      ) : (
        <TemplateSelectorDropdown 
          templates={templates}
          selectedTemplateName={selectedTemplateName}
          onSelect={(name) => {
            setSelectedTemplateName(name);
            setTemplateParams({});
          }}
        />
      )}

      {/* Proteção Utilidade -> Marketing (apenas quando houver template de Utilidade) */}
      {hasAnyUtilityTemplate && setAbortOnUtilityToMarketing && (
        <div
          data-testid="recurring-edit-utility-guard-card"
          className={`flex flex-wrap items-center justify-between gap-3 p-4 rounded-2xl border transition-colors ${
            abortOnUtilityToMarketing
              ? 'bg-emerald-500/10 border-emerald-500/30'
              : 'bg-slate-900/60 border-white/10'
          }`}
        >
          <div className="space-y-0.5">
            <p className={`text-xs font-black uppercase tracking-wider flex items-center gap-1.5 ${
              abortOnUtilityToMarketing ? 'text-emerald-300' : 'text-slate-300'
            }`}>
              <span>🛡️</span> Proteção Utilidade → Marketing
            </p>
            <p className="text-[11px] text-slate-300">
              Aborta/pausa templates de Utilidade automaticamente caso a Meta reclassifique para Marketing.
            </p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={Boolean(abortOnUtilityToMarketing)}
            data-testid="recurring-edit-utility-guard-toggle"
            onClick={() => setAbortOnUtilityToMarketing(!abortOnUtilityToMarketing)}
            className={`px-4 py-2 rounded-xl border text-xs font-black uppercase tracking-wider flex items-center gap-2.5 flex-shrink-0 transition-all cursor-pointer ${
              abortOnUtilityToMarketing
                ? 'bg-emerald-500/20 text-emerald-200 border-emerald-400/50'
                : 'bg-slate-950/80 text-slate-400 border-white/10 hover:text-slate-200'
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${abortOnUtilityToMarketing ? 'bg-emerald-400' : 'bg-slate-500'}`} />
            <span>{abortOnUtilityToMarketing ? 'Ativada' : 'Desativada'}</span>
            <span
              className={`w-9 h-5 rounded-full relative transition-colors ${
                abortOnUtilityToMarketing ? 'bg-emerald-500' : 'bg-slate-700'
              }`}
            >
              <span
                className={`absolute top-0.5 w-4 h-4 rounded-full bg-white shadow transition-all ${
                  abortOnUtilityToMarketing ? 'left-[18px]' : 'left-0.5'
                }`}
              />
            </span>
          </button>
        </div>
      )}

      {/* Inputs de Mídia e Variáveis do Template */}
      {(selectedTemplateObj || abTestEnabled) && (
        <div className="space-y-6 pt-4 border-t border-white/5">
          {/* Cabeçalho de Mídia se aplicável (modo simples; no Teste A/B cada variante tem seu próprio MediaHeaderUploader) */}
          {!abTestEnabled && ['IMAGE', 'VIDEO', 'DOCUMENT'].includes(headerFormat) && (
            <MediaHeaderUploader
              format={headerFormat}
              templateParams={templateParams}
              handleParamChange={handleParamChange}
            />
          )}

          {/* Variáveis do Corpo */}
          {templateVars.length > 0 && (
            <div className="p-5 bg-slate-800/40 border border-white/5 rounded-3xl space-y-4">
              <label className="block text-[9px] font-black text-slate-500 uppercase tracking-widest">
                Variáveis Dinâmicas do Corpo
              </label>
              <div className="grid grid-cols-1 gap-4">
                {templateVars.map(v => {
                  const currentValue = templateParams[v.key] || '';
                  const isDynamic = ['{{nome}}', '{{name}}', '{{telefone}}', '{{phone}}', '{{primeiro_nome}}', '{{first_name}}'].includes(currentValue);
                  const selectValue = isDynamic 
                    ? (['{{nome}}', '{{name}}'].includes(currentValue) 
                        ? '{{nome}}' 
                        : (['{{primeiro_nome}}', '{{first_name}}'].includes(currentValue) ? '{{primeiro_nome}}' : '{{telefone}}'))
                    : (currentValue ? 'custom' : '');

                  return (
                    <div key={v.key} className="space-y-2 bg-black/20 p-4 rounded-2xl border border-white/5">
                      <div className="flex items-center justify-between">
                        <span className="text-[10px] font-black text-purple-400 uppercase tracking-wider pl-1">{v.label}</span>
                        <span className="text-[7px] font-bold text-slate-600 uppercase tracking-widest">Parâmetro de Corpo</span>
                      </div>
                      <div className="flex flex-col md:flex-row gap-3">
                        <div className="flex-1">
                          <select
                            value={selectValue}
                            onChange={(e) => {
                              const val = e.target.value;
                              if (val === 'custom') {
                                handleParamChange(v.key, '');
                              } else {
                                handleParamChange(v.key, val);
                              }
                            }}
                            className="w-full bg-slate-950 border border-white/10 rounded-xl px-4 py-3 text-xs font-bold text-white outline-none cursor-pointer focus:border-purple-500/50 shadow-inner"
                          >
                            <option value="">-- Mapear dinamicamente... --</option>
                            <option value="{{nome}}">Nome do Contato ({"{{nome}}"})</option>
                            <option value="{{primeiro_nome}}">Primeiro Nome do Contato ({"{{primeiro_nome}}"})</option>
                            <option value="{{telefone}}">Telefone do Contato ({"{{telefone}}"})</option>
                            <option value="custom">Texto Fixo / Personalizado</option>
                          </select>
                        </div>
                        {selectValue === 'custom' && (
                          <div className="flex-1 animate-in slide-in-from-right duration-200">
                            <input 
                              type="text"
                              value={isDynamic ? '' : currentValue}
                              onChange={(e) => handleParamChange(v.key, e.target.value)}
                              placeholder="Digite o texto personalizado fixo..."
                              className="w-full bg-slate-950 border border-white/10 rounded-xl px-4 py-3 text-xs text-white placeholder-slate-600 outline-none focus:border-purple-500/50 shadow-inner"
                            />
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Configuração de Ações de Botões se o template possuir botões */}
          {templateButtons.length > 0 && (
            <div className="pt-4 border-t border-white/5">
              <ButtonActionsSection 
                templateButtons={templateButtons} 
                buttonActions={buttonActions} 
                setButtonActions={setButtonActions} 
                funnels={funnels} 
              />
            </div>
          )}

          {/* Pré-visualização ao vivo */}
          <div className="space-y-3">
            <label className="block text-[10px] font-black text-slate-500 uppercase tracking-widest px-1">
              Visualização em Tempo Real
            </label>
            <TemplatePreview template={selectedTemplateObj} params={templateParams} />
          </div>
        </div>
      )}
    </div>
  );
}
