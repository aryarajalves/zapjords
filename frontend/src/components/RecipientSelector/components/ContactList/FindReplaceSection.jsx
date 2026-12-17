import React, { useState, useMemo } from 'react';
import { FiSearch, FiCheck, FiArrowRight } from 'react-icons/fi';
import { toast } from 'react-hot-toast';

const PREVIEW_LIMIT = 5;

// Dobra um caractere (minúscula, sem acento) mantendo 1 caractere por posição
const foldChar = (ch) => ch.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').charAt(0) || ch;
const foldString = (str) => Array.from(str).map(foldChar).join('');
const isWordChar = (ch) => Boolean(ch) && /[\p{L}\p{N}]/u.test(ch);

/**
 * Substitui `term` por `replacement` dentro de `value`.
 * - ignoreCase: ignora maiúsculas e acentos
 * - wholeWord: só troca quando o termo é uma palavra inteira
 * Retorna o valor novo (ou o mesmo, se nada casou).
 */
export const replaceInValue = (value, term, replacement, { ignoreCase = true, wholeWord = false } = {}) => {
    if (value === null || value === undefined || !term) return value;
    const chars = Array.from(String(value));
    const termChars = Array.from(term);
    const hay = ignoreCase ? chars.map(foldChar) : chars;
    const needle = ignoreCase ? termChars.map(foldChar) : termChars;

    let out = '';
    let i = 0;
    let changed = false;
    while (i < chars.length) {
        let match = i + needle.length <= chars.length;
        for (let k = 0; match && k < needle.length; k++) {
            if (hay[i + k] !== needle[k]) match = false;
        }
        if (match && wholeWord && (isWordChar(chars[i - 1]) || isWordChar(chars[i + needle.length]))) {
            match = false;
        }
        if (match) {
            out += replacement;
            i += needle.length;
            changed = true;
        } else {
            out += chars[i];
            i++;
        }
    }
    if (!changed) return value;
    // Evita espaços duplicados/sobrando quando a palavra é apagada
    return out.replace(/\s{2,}/g, ' ').trim();
};

export const valueContainsTerm = (value, term, opts) => {
    if (value === null || value === undefined || !term) return false;
    return replaceInValue(value, term, '\u0000', opts) !== value;
};

const FindReplaceSection = ({ contacts = [], varKey, setContacts, onDone }) => {
    const [term, setTerm] = useState('');
    const [replacement, setReplacement] = useState('');
    const [ignoreCase, setIgnoreCase] = useState(true);
    const [wholeWord, setWholeWord] = useState(false);

    const opts = useMemo(() => ({ ignoreCase, wholeWord }), [ignoreCase, wholeWord]);
    const trimmedTerm = term.trim();

    const affected = useMemo(() => {
        if (!trimmedTerm) return [];
        return contacts
            .filter(c => valueContainsTerm(c.vars?.[varKey], trimmedTerm, opts))
            .map(c => ({
                phone: c.phone,
                before: String(c.vars?.[varKey] ?? ''),
                after: replaceInValue(c.vars?.[varKey], trimmedTerm, replacement, opts)
            }));
    }, [contacts, varKey, trimmedTerm, replacement, opts]);

    const becomeEmpty = affected.filter(a => a.after.trim() === '').length;

    const handleReplace = () => {
        if (!trimmedTerm) return toast.error('Digite a palavra que quer procurar');
        if (affected.length === 0) return toast.error(`Nenhum valor contém "${trimmedTerm}"`);
        const targets = new Set(affected.map(a => a.phone));
        setContacts(prev => prev.map(c => {
            if (!targets.has(c.phone)) return c;
            return { ...c, vars: { ...c.vars, [varKey]: replaceInValue(c.vars?.[varKey], trimmedTerm, replacement, opts) } };
        }));
        toast.success(`"${trimmedTerm}" substituído em ${affected.length} contato${affected.length > 1 ? 's' : ''}!`);
        if (onDone) onDone();
    };

    const inputClass = 'flex-1 min-w-0 bg-black/50 border border-white/10 rounded-xl px-3 py-2.5 text-xs font-bold text-white focus:outline-none focus:border-emerald-500 transition';

    return (
        <div className="space-y-3 pt-2 border-t border-white/5">
            <div className="text-xs font-black uppercase text-slate-300 tracking-wider flex items-center gap-1.5">
                <FiSearch size={14} className="text-emerald-400" />
                3. Localizar e Substituir
            </div>
            <div className="flex items-center gap-2">
                <input
                    type="text"
                    value={term}
                    onChange={(e) => setTerm(e.target.value)}
                    placeholder="Procurar (ex: ❤️, Sr., teste)"
                    aria-label="Procurar"
                    className={inputClass}
                />
                <FiArrowRight className="text-slate-500 shrink-0" size={14} />
                <input
                    type="text"
                    value={replacement}
                    onChange={(e) => setReplacement(e.target.value)}
                    placeholder="Substituir por (vazio = apagar)"
                    aria-label="Substituir por"
                    className={inputClass}
                />
            </div>
            <div className="flex items-center gap-4 text-[11px] text-slate-400">
                <label className="flex items-center gap-1.5 cursor-pointer">
                    <input type="checkbox" checked={ignoreCase} onChange={(e) => setIgnoreCase(e.target.checked)} className="rounded border-white/10 bg-slate-800 text-emerald-500 focus:ring-emerald-500" />
                    Ignorar maiúsculas e acentos
                </label>
                <label className="flex items-center gap-1.5 cursor-pointer">
                    <input type="checkbox" checked={wholeWord} onChange={(e) => setWholeWord(e.target.checked)} className="rounded border-white/10 bg-slate-800 text-emerald-500 focus:ring-emerald-500" />
                    Só palavra inteira
                </label>
            </div>

            {trimmedTerm && (
                <div className="bg-black/30 border border-white/5 rounded-2xl p-3 space-y-1.5">
                    <div className="text-[11px] font-bold text-slate-300">
                        {affected.length === 0
                            ? `Nenhum valor contém "${trimmedTerm}"`
                            : `${affected.length} valor${affected.length > 1 ? 'es' : ''} contém "${trimmedTerm}"`}
                    </div>
                    {affected.slice(0, PREVIEW_LIMIT).map(a => (
                        <div key={a.phone} className="flex items-center gap-2 text-[11px] font-mono">
                            <span className="text-slate-500 shrink-0">{a.phone}</span>
                            <span className="text-rose-300 truncate">{a.before}</span>
                            <FiArrowRight className="text-slate-600 shrink-0" size={11} />
                            <span className={`truncate ${a.after ? 'text-emerald-300' : 'text-rose-400 italic'}`}>{a.after || '(vazio)'}</span>
                        </div>
                    ))}
                    {affected.length > PREVIEW_LIMIT && (
                        <div className="text-[10px] text-slate-500">e mais {affected.length - PREVIEW_LIMIT}...</div>
                    )}
                    {becomeEmpty > 0 && (
                        <div className="text-[10.5px] text-amber-300">
                            ⚠️ {becomeEmpty} ficarão vazios e vão bloquear o disparo até serem preenchidos.
                        </div>
                    )}
                </div>
            )}

            <button
                type="button"
                onClick={handleReplace}
                disabled={affected.length === 0}
                className="w-full py-2.5 px-4 bg-emerald-500/15 hover:bg-emerald-500/25 disabled:opacity-30 disabled:cursor-not-allowed text-emerald-300 border border-emerald-500/30 rounded-xl text-xs font-black uppercase tracking-wider transition active:scale-95 flex items-center justify-between cursor-pointer"
            >
                <span>Substituir em {affected.length}</span>
                <FiCheck size={14} />
            </button>
        </div>
    );
};

export default FindReplaceSection;
