import React, { useState, useMemo } from 'react';
import { FiSearch } from 'react-icons/fi';
import SpreadsheetPreviewTable from './SpreadsheetPreviewTable';
import PhoneJoinPreview from './PhoneJoinPreview';

const Step1ColumnMapping = ({
    csvData,
    columnMapping = {},
    templateVariables = [],
    defaultDdi = '55',
    setDefaultDdi,
    onSelect,
    onUpdatePhoneCols,
    onClear,
    onContinue
}) => {
    const [phoneColSearch, setPhoneColSearch] = useState('');

    const selectedPhoneCols = useMemo(() => {
        const ddiKey = Object.keys(columnMapping).find(k => columnMapping[k] === 'ddi');
        const dddKey = Object.keys(columnMapping).find(k => columnMapping[k] === 'ddd');
        const phoneKey = Object.keys(columnMapping).find(k => columnMapping[k] === 'phone');
        return [ddiKey, dddKey, phoneKey]
            .filter(k => k !== undefined)
            .map(k => parseInt(k, 10));
    }, [columnMapping]);

    const hasDdiColumn = Object.values(columnMapping || {}).includes('ddi');

    const handleTogglePhoneCol = (idx) => {
        if (onUpdatePhoneCols) {
            const exists = selectedPhoneCols.includes(idx);
            const nextOrder = exists
                ? selectedPhoneCols.filter(i => i !== idx)
                : selectedPhoneCols.length >= 3
                    ? [...selectedPhoneCols.slice(0, 2), idx]
                    : [...selectedPhoneCols, idx];
            onUpdatePhoneCols(nextOrder);
        } else {
            onSelect(idx, selectedPhoneCols.includes(idx) ? 'ignore' : 'phone');
        }
    };

    const nonPhoneIndices = (csvData?.nonEmptyIndices || []).filter(
        idx => !selectedPhoneCols.includes(idx)
    );

    return (
        <>
            <div className="px-8 py-5 space-y-4 max-h-[64vh] overflow-y-auto premium-scrollbar bg-[#0d1117]">
                {/* 1. Prévia da planilha no topo */}
                <SpreadsheetPreviewTable
                    csvData={csvData}
                    columnMapping={columnMapping}
                    defaultDdi={defaultDdi}
                />

                {/* 2. Bloco dedicado de Telefone (DDI/País + DDD + Telefone) */}
                <div className="p-4 rounded-2xl bg-white/[0.03] border border-white/10 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                            <div className="text-sm font-bold text-white">
                                Qual(is) coluna(s) formam o número? <span className="text-blue-400">*</span>
                            </div>
                            <p className="text-[11px] text-slate-400 mt-0.5">
                                Para planilhas separadas (ex.: Hotmart), marque na ordem: <strong>1º País/DDI → 2º DDD → 3º Telefone</strong>.
                            </p>
                        </div>
                    </div>

                    <div className="relative">
                        <FiSearch className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" size={13} />
                        <input
                            type="text"
                            autoComplete="off"
                            placeholder="Filtrar colunas..."
                            value={phoneColSearch}
                            onChange={(e) => setPhoneColSearch(e.target.value)}
                            className="w-full pl-8 pr-3 py-2 text-xs border border-white/10 rounded-xl bg-[#0b0f16] text-white placeholder:text-slate-600 outline-none focus:border-blue-500/50"
                        />
                    </div>

                    <div className="max-h-[170px] overflow-y-auto overflow-x-hidden premium-scrollbar grid grid-cols-1 sm:grid-cols-2 gap-2 p-1">
                        {(csvData?.nonEmptyIndices || [])
                            .filter(idx => (csvData.headers?.[idx] || `Coluna ${idx + 1}`).toLowerCase().includes(phoneColSearch.toLowerCase()))
                            .map((idx) => {
                                const header = csvData.headers?.[idx] || `Coluna ${idx + 1}`;
                                const previewVal = csvData.rows?.[0]?.[idx];
                                const selectionIndex = selectedPhoneCols.indexOf(idx);
                                const isSelected = selectionIndex !== -1;
                                return (
                                    <button
                                        key={idx}
                                        type="button"
                                        onClick={() => handleTogglePhoneCol(idx)}
                                        className={`w-full px-3.5 py-2.5 text-left text-xs rounded-xl border transition-all flex items-center justify-between gap-2 cursor-pointer ${
                                            isSelected
                                                ? 'bg-blue-600 border-blue-500 text-white shadow-lg shadow-blue-500/20'
                                                : 'bg-[#0b0f16] border-white/10 text-slate-300 hover:border-blue-400/50'
                                        }`}
                                    >
                                        <div className="min-w-0">
                                            <div className="font-bold truncate">{header}</div>
                                            {previewVal !== undefined && previewVal !== null && String(previewVal).trim() !== '' && (
                                                <div className={`text-[10px] truncate font-mono ${isSelected ? 'text-blue-100' : 'text-slate-500'}`}>
                                                    ex: {String(previewVal)}
                                                </div>
                                            )}
                                        </div>
                                        {isSelected && (
                                            <span className="shrink-0 flex items-center justify-center w-5 h-5 rounded-full bg-white text-blue-600 text-[10px] font-black">
                                                {selectionIndex + 1}
                                            </span>
                                        )}
                                    </button>
                                );
                            })}
                    </div>

                    {!hasDdiColumn && typeof setDefaultDdi === 'function' && (
                        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-white/5">
                            <div>
                                <div className="text-xs font-bold text-purple-200">DDI padrão (opcional)</div>
                                <div className="text-[10px] text-slate-400">
                                    Usado quando não houver coluna de DDI / País (ex.: 55 para Brasil)
                                </div>
                            </div>
                            <input
                                type="text"
                                name="bulk_default_ddi"
                                autoComplete="off"
                                maxLength={4}
                                value={defaultDdi}
                                onChange={(e) => setDefaultDdi(e.target.value.replace(/\D/g, ''))}
                                placeholder="55"
                                className="w-20 px-3 py-1.5 rounded-xl bg-[#0b0f16] border border-purple-400/30 text-xs font-mono text-white text-center focus:outline-none focus:border-purple-400"
                            />
                        </div>
                    )}
                </div>

                {/* 3. Bloco de Etiquetas e Variáveis para as demais colunas */}
                {nonPhoneIndices.length > 0 && (
                    <div className="space-y-2">
                        <div className="text-xs font-bold uppercase tracking-wider text-slate-400 px-1">
                            Etiquetas e Variáveis do Template (opcional)
                        </div>
                        {nonPhoneIndices.map((idx) => {
                            const header = csvData.headers?.[idx] || `Coluna ${idx + 1}`;
                            const previewVal = csvData.rows?.[0]?.[idx];
                            const currentMapping = columnMapping[String(idx)] || 'ignore';

                            const allOptions = [
                                { value: 'ignore', label: 'Ignorar', icon: null, color: 'slate' },
                                { value: 'tags', label: 'Etiquetas', icon: '🏷️', color: 'emerald' },
                                ...templateVariables.map(v => ({ value: v.key, label: v.label, icon: '✦', color: 'emerald' }))
                            ];

                            const takenByOthers = new Set(
                                Object.entries(columnMapping)
                                    .filter(([k, v]) => k !== String(idx) && v !== 'ignore')
                                    .map(([, v]) => v)
                            );

                            return (
                                <div
                                    key={idx}
                                    className="flex items-center gap-4 p-3.5 rounded-2xl bg-white/[0.03] border border-white/5 hover:border-white/10 transition-all duration-200"
                                >
                                    <div className="w-40 shrink-0">
                                        <div className="font-bold text-white text-sm truncate">{header}</div>
                                        {previewVal !== undefined && previewVal !== null && String(previewVal).trim() !== '' && (
                                            <div className="text-[10px] text-slate-600 truncate mt-0.5 font-mono">
                                                ex: {String(previewVal)}
                                            </div>
                                        )}
                                    </div>

                                    <div className="flex flex-wrap gap-2 flex-1">
                                        {allOptions.map(opt => {
                                            const isSelected = currentMapping === opt.value;
                                            const isTaken = takenByOthers.has(opt.value) && opt.value !== 'ignore';
                                            const colorMap = {
                                                slate: isSelected
                                                    ? 'bg-slate-700 border-slate-500 text-slate-200'
                                                    : 'bg-transparent border-slate-800 text-slate-600 hover:border-slate-600 hover:text-slate-400',
                                                emerald: isSelected
                                                    ? 'bg-emerald-500/20 border-emerald-400/60 text-emerald-300 shadow-sm shadow-emerald-500/20'
                                                    : isTaken
                                                    ? 'bg-transparent border-slate-800/50 text-slate-700 cursor-not-allowed'
                                                    : 'bg-transparent border-slate-700 text-slate-500 hover:border-emerald-500/50 hover:text-emerald-400',
                                            };
                                            return (
                                                <button
                                                    key={opt.value}
                                                    type="button"
                                                    onClick={() => !isTaken && onSelect(idx, opt.value)}
                                                    disabled={isTaken}
                                                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-bold transition-all duration-200 cursor-pointer ${
                                                        colorMap[opt.color]
                                                    }`}
                                                >
                                                    {opt.icon && <span className="text-[10px]">{opt.icon}</span>}
                                                    {opt.label}
                                                    {isSelected && (
                                                        <span className="w-1.5 h-1.5 rounded-full bg-current ml-0.5 opacity-70"></span>
                                                    )}
                                                    {isTaken && <span className="opacity-40 text-[9px] ml-0.5">✓</span>}
                                                </button>
                                            );
                                        })}
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                )}

                {/* 4. Prévia da Junção + Ver Lista Completa */}
                <PhoneJoinPreview
                    csvData={csvData}
                    columnMapping={columnMapping}
                    defaultDdi={defaultDdi}
                />
            </div>

            {/* Footer Passo 1 */}
            <div className="px-8 py-6 border-t border-white/5 flex gap-3 bg-[#0d1117]">
                <button
                    type="button"
                    onClick={onClear}
                    className="px-6 py-3 text-slate-500 font-bold hover:text-white transition-all duration-200 uppercase text-xs rounded-xl hover:bg-white/5 cursor-pointer"
                >
                    Limpar Mapeamento
                </button>
                <button
                    type="button"
                    onClick={onContinue}
                    className="flex-1 py-3 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white rounded-xl font-black text-sm uppercase tracking-widest transition-all duration-200 shadow-lg shadow-emerald-900/30 active:scale-[0.98] cursor-pointer"
                >
                    Continuar
                </button>
            </div>
        </>
    );
};

export default Step1ColumnMapping;
