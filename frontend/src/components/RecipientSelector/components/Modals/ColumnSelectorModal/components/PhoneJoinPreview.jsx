import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { FiX } from 'react-icons/fi';
import { decomposeAndBuildPhone } from '../../../../../ContactImportModal/phoneUtils';

const buildRowResult = (row, { phoneIdx, dddIdx, ddiIdx, defaultDdi }) => {
    if (phoneIdx === undefined) return null;
    const rawNum = String(row?.[parseInt(phoneIdx, 10)] ?? '').trim().split(/[,;|]+/)[0].trim();
    if (!rawNum) return null;
    const rawDdd = dddIdx !== undefined ? row?.[parseInt(dddIdx, 10)] : '';
    const rawDdi = ddiIdx !== undefined ? row?.[parseInt(ddiIdx, 10)] : '';
    return decomposeAndBuildPhone(rawDdd, rawNum, rawDdi, defaultDdi);
};

const PhoneJoinPreview = ({ csvData, columnMapping = {}, defaultDdi = '55' }) => {
    const [showFullModal, setShowFullModal] = useState(false);

    useEffect(() => {
        if (!showFullModal) return;
        const onKeyDown = (e) => {
            if (e.key === 'Escape') setShowFullModal(false);
        };
        document.addEventListener('keydown', onKeyDown);
        return () => document.removeEventListener('keydown', onKeyDown);
    }, [showFullModal]);

    const phoneIdx = Object.keys(columnMapping).find(k => columnMapping[k] === 'phone');
    const dddIdx = Object.keys(columnMapping).find(k => columnMapping[k] === 'ddd');
    const ddiIdx = Object.keys(columnMapping).find(k => columnMapping[k] === 'ddi');

    if (phoneIdx === undefined || !csvData?.rows?.length) return null;

    const previewRows = csvData.rows.slice(0, 5);

    const extraMappings = Object.entries(columnMapping)
        .filter(([, role]) => role && !['ignore', 'phone', 'ddd', 'ddi'].includes(role))
        .map(([colIdx, role]) => ({
            colIdx: parseInt(colIdx, 10),
            role
        }));

    const renderExtraBadges = (row) => (
        extraMappings.map(({ colIdx, role }) => {
            const val = String(row?.[colIdx] ?? '').trim();
            if (!val) return null;
            const isTag = role === 'tags';
            return (
                <span
                    key={`${colIdx}-${role}`}
                    className={`py-1 px-2.5 rounded-lg border text-[11px] font-sans truncate max-w-[220px] ${
                        isTag
                            ? 'bg-amber-500/10 text-amber-300 border-amber-500/25'
                            : 'bg-blue-500/10 text-blue-300 border-blue-500/25'
                    }`}
                    title={`${isTag ? 'Etiquetas' : role}: ${val}`}
                >
                    <strong className="opacity-75 mr-1">{isTag ? '🏷️' : `${role}:`}</strong>
                    {val}
                </span>
            );
        })
    );

    return (
        <>
            <div className="bg-white/[0.03] rounded-2xl p-4 border border-white/10">
                <div className="flex justify-between items-center mb-3">
                    <p className="text-[10px] uppercase tracking-widest font-bold text-slate-400 flex items-center gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse" />
                        Prévia da Junção:
                    </p>
                    <button
                        type="button"
                        onClick={() => setShowFullModal(true)}
                        className="text-[10px] font-bold text-blue-300 hover:text-blue-200 bg-blue-500/15 px-2.5 py-1 rounded-lg cursor-pointer border border-blue-400/30 transition-colors"
                    >
                        Ver Lista Completa ({csvData.rows.length})
                    </button>
                </div>

                <div className="space-y-1.5">
                    {previewRows.map((row, idx) => {
                        const res = buildRowResult(row, { phoneIdx, dddIdx, ddiIdx, defaultDdi });
                        return (
                            <div key={idx} className="text-xs font-mono text-slate-300 flex flex-wrap items-center gap-2">
                                <span className="w-5 text-[11px] text-slate-500 text-right">{idx + 1}.</span>
                                <span className="py-1 px-2.5 bg-[#0b0f16] rounded-lg border border-white/10 text-emerald-300 font-semibold flex items-center gap-1.5">
                                    {res?.full ? (
                                        <>
                                            <span>{res.flag || '📱'}</span>
                                            <span>{res.full}</span>
                                        </>
                                    ) : (
                                        <span className="text-slate-500 italic">Vazio</span>
                                    )}
                                </span>
                                {renderExtraBadges(row)}
                            </div>
                        );
                    })}
                </div>
            </div>

            {showFullModal && createPortal(
                <div className="fixed inset-0 z-[10030] bg-black/85 backdrop-blur-md flex items-center justify-center p-6">
                    <div className="bg-[#0d1117] w-full max-w-2xl rounded-3xl border border-white/10 shadow-2xl flex flex-col max-h-[85vh]">
                        <div className="px-6 py-4 border-b border-white/10 flex items-center justify-between">
                            <div>
                                <h4 className="text-sm font-bold text-white">Lista Completa de Telefones Montados</h4>
                                <p className="text-[11px] text-slate-400">{csvData.rows.length} linha(s) na planilha</p>
                            </div>
                            <button
                                type="button"
                                onClick={() => setShowFullModal(false)}
                                className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
                            >
                                <FiX size={18} />
                            </button>
                        </div>

                        <div className="p-5 overflow-y-auto premium-scrollbar space-y-1.5">
                            {csvData.rows.map((row, idx) => {
                                const res = buildRowResult(row, { phoneIdx, dddIdx, ddiIdx, defaultDdi });
                                return (
                                    <div key={idx} className="text-xs font-mono text-slate-300 flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-white/[0.02] border border-white/5">
                                        <div className="flex flex-wrap items-center gap-2">
                                            <span className="w-7 text-[11px] text-slate-500 text-right">{idx + 1}.</span>
                                            <span className="text-emerald-300 font-semibold flex items-center gap-1.5">
                                                {res?.full ? (
                                                    <>
                                                        <span>{res.flag || '📱'}</span>
                                                        <span>{res.full}</span>
                                                    </>
                                                ) : (
                                                    <span className="text-slate-500 italic">Vazio / inválido</span>
                                                )}
                                            </span>
                                            {renderExtraBadges(row)}
                                        </div>
                                        {res?.country && (
                                            <span className="text-[10px] text-slate-400 font-sans shrink-0">{res.country}</span>
                                        )}
                                    </div>
                                );
                            })}
                        </div>

                        <div className="px-6 py-4 border-t border-white/10 flex justify-end">
                            <button
                                type="button"
                                onClick={() => setShowFullModal(false)}
                                className="px-5 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-white text-xs font-bold uppercase tracking-wider cursor-pointer"
                            >
                                Fechar
                            </button>
                        </div>
                    </div>
                </div>,
                document.body
            )}
        </>
    );
};

export default PhoneJoinPreview;
