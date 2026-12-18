import React, { useState } from 'react';
import { decomposeAndBuildPhone } from '../../../../../ContactImportModal/phoneUtils';

const MAPPING_BADGE_LABEL = {
    phone: { text: 'Telefone', cls: 'bg-blue-500/20 text-blue-300 border-blue-400/40' },
    ddd: { text: 'DDD', cls: 'bg-cyan-500/20 text-cyan-300 border-cyan-400/40' },
    ddi: { text: 'DDI / País', cls: 'bg-purple-500/20 text-purple-300 border-purple-400/40' },
    tags: { text: 'Etiquetas', cls: 'bg-emerald-500/20 text-emerald-300 border-emerald-400/40' },
};

const SpreadsheetPreviewTable = ({ csvData, columnMapping = {}, defaultDdi = '55' }) => {
    const [showAllRows, setShowAllRows] = useState(false);
    const indices = csvData?.nonEmptyIndices || [];
    const totalRows = csvData?.rows?.length || 0;
    const previewRows = showAllRows ? (csvData?.rows || []) : (csvData?.rows || []).slice(0, 5);

    if (indices.length === 0 || previewRows.length === 0) return null;

    const phoneIdx = Object.keys(columnMapping).find(k => columnMapping[k] === 'phone');
    const dddIdx = Object.keys(columnMapping).find(k => columnMapping[k] === 'ddd');
    const ddiIdx = Object.keys(columnMapping).find(k => columnMapping[k] === 'ddi');

    return (
        <div className="mb-2 rounded-2xl border border-white/10 bg-white/[0.02] overflow-hidden">
            <div className="px-4 py-2.5 border-b border-white/10 flex items-center justify-between gap-3 bg-white/[0.02]">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-300">
                    Prévia da Planilha ({previewRows.length} de {totalRows} linhas)
                </span>
                <div className="flex items-center gap-3">
                    <span className="text-[10px] text-slate-500 hidden sm:inline">
                        Visualização em tempo real do telefone montado
                    </span>
                    {totalRows > 5 && (
                        <button
                            type="button"
                            onClick={() => setShowAllRows(prev => !prev)}
                            className="text-[10px] font-bold text-emerald-300 hover:text-emerald-200 bg-emerald-500/15 px-2.5 py-1 rounded-lg border border-emerald-400/30 cursor-pointer transition-colors"
                        >
                            {showAllRows ? 'Mostrar 5' : `Ver todos (${totalRows})`}
                        </button>
                    )}
                </div>
            </div>

            <div className={`overflow-x-auto ${showAllRows ? 'max-h-72' : 'max-h-48'} premium-scrollbar`}>
                <table className="w-full text-left border-collapse text-xs">
                    <thead>
                        <tr className="border-b border-white/10 bg-[#0b0f16]">
                            <th className="px-3 py-2 font-bold text-emerald-300 whitespace-nowrap border-r border-white/10 sticky left-0 bg-[#0b0f16] z-10">
                                📱 Telefone Final
                            </th>
                            {indices.map(idx => {
                                const header = csvData.headers?.[idx] || `Coluna ${idx + 1}`;
                                const mapped = columnMapping[String(idx)];
                                const badge = mapped && mapped !== 'ignore'
                                    ? (MAPPING_BADGE_LABEL[mapped] || { text: mapped, cls: 'bg-emerald-500/20 text-emerald-300 border-emerald-400/40' })
                                    : null;
                                return (
                                    <th key={idx} className="px-3 py-2 font-semibold text-slate-300 whitespace-nowrap">
                                        <div className="flex items-center gap-1.5">
                                            <span>{header}</span>
                                            {badge && (
                                                <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold border ${badge.cls}`}>
                                                    {badge.text}
                                                </span>
                                            )}
                                        </div>
                                    </th>
                                );
                            })}
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5">
                        {previewRows.map((row, rIdx) => {
                            let phoneResult = null;
                            if (phoneIdx !== undefined) {
                                const rawNum = String(row?.[parseInt(phoneIdx, 10)] ?? '').trim().split(/[,;|]+/)[0].trim();
                                const rawDdd = dddIdx !== undefined ? row?.[parseInt(dddIdx, 10)] : '';
                                const rawDdi = ddiIdx !== undefined ? row?.[parseInt(ddiIdx, 10)] : '';
                                if (rawNum) {
                                    phoneResult = decomposeAndBuildPhone(rawDdd, rawNum, rawDdi, defaultDdi);
                                }
                            }

                            return (
                                <tr key={rIdx} className="hover:bg-white/[0.03]">
                                    <td className="px-3 py-2 font-mono whitespace-nowrap border-r border-white/10 sticky left-0 bg-[#0d1117] z-10">
                                        {phoneResult?.full ? (
                                            <span className="inline-flex items-center gap-1.5 text-emerald-300 font-semibold">
                                                <span>{phoneResult.flag || '📱'}</span>
                                                <span>{phoneResult.full}</span>
                                            </span>
                                        ) : (
                                            <span className="text-slate-600 italic">Selecione Telefone</span>
                                        )}
                                    </td>
                                    {indices.map(idx => {
                                        const val = row?.[idx];
                                        const display = val !== undefined && val !== null && String(val).trim() !== ''
                                            ? String(val)
                                            : '—';
                                        return (
                                            <td key={idx} className="px-3 py-2 text-slate-400 whitespace-nowrap max-w-[180px] truncate">
                                                {display}
                                            </td>
                                        );
                                    })}
                                </tr>
                            );
                        })}
                    </tbody>
                </table>
            </div>
        </div>
    );
};

export default SpreadsheetPreviewTable;
