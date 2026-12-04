import React, { useCallback, useId, useLayoutEffect, useRef, useState } from 'react';
import ReactDOM from 'react-dom';

const MARGIN = 8;
const WIDTH = 320;

// Conteúdo do tooltip de um escopo. Os textos vêm do catálogo do backend
// (core/mcp_scopes.py, rota /api-keys/mcp/scopes): fonte única, sem cópia no frontend.
export const ScopeDetails = ({ scope, escopo }) => {
    if (!scope) {
        return <div className="font-mono">{escopo}</div>;
    }
    const avisos = scope.avisos || [];
    return (
        <div className="space-y-2">
            <div className="flex items-center gap-1.5 flex-wrap">
                <span className="font-bold text-white text-[13px]">{scope.nome || scope.escopo}</span>
                <span className={`text-[9px] font-bold uppercase px-1 rounded ${scope.escrita ? 'bg-amber-500/25 text-amber-300' : 'bg-sky-500/20 text-sky-300'}`}>
                    {scope.escrita ? 'escrita' : 'leitura'}
                </span>
                {scope.sensivel && <span className="text-[9px] font-bold uppercase px-1 rounded bg-red-500/25 text-red-300">LGPD</span>}
                {scope.custo && <span className="text-[9px] font-bold uppercase px-1 rounded bg-orange-500/25 text-orange-300">custo</span>}
            </div>
            <div className="font-mono text-[10px] text-indigo-300">{scope.escopo}</div>
            <p className="text-gray-200 leading-relaxed">{scope.detalhe || scope.descricao}</p>
            {scope.ferramentas?.length > 0 && (
                <div>
                    <div className="text-[10px] font-bold uppercase tracking-wide text-gray-400 mb-1">Ferramentas liberadas</div>
                    <div className="flex flex-wrap gap-1">
                        {scope.ferramentas.map((f) => (
                            <span key={f} className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-white/10 text-gray-200">{f}</span>
                        ))}
                    </div>
                </div>
            )}
            {avisos.length > 0 && (
                <ul className="space-y-1 border-t border-white/10 pt-2">
                    {avisos.map((a) => (
                        <li key={a} className="text-amber-300 leading-snug">⚠ {a}</li>
                    ))}
                </ul>
            )}
        </div>
    );
};

// Tooltip escuro renderizado em portal (não é cortado pelo overflow do modal).
// Abre com hover e com foco de teclado; posiciona abaixo ou acima conforme o espaço.
const McpScopeTooltip = ({ scope, escopo, children, className = '' }) => {
    const [open, setOpen] = useState(false);
    const [pos, setPos] = useState(null);
    const anchorRef = useRef(null);
    const tipRef = useRef(null);
    const tipId = useId();

    const place = useCallback(() => {
        const anchor = anchorRef.current;
        if (!anchor) return;
        const r = anchor.getBoundingClientRect();
        const tipH = tipRef.current?.offsetHeight || 0;
        const vw = window.innerWidth;
        const vh = window.innerHeight;
        const width = Math.min(WIDTH, vw - MARGIN * 2);
        const left = Math.min(Math.max(MARGIN, r.left + r.width / 2 - width / 2), vw - width - MARGIN);
        const below = r.bottom + MARGIN;
        const above = r.top - MARGIN - tipH;
        const top = below + tipH > vh - MARGIN && above >= MARGIN ? above : below;
        setPos({ top, left, width });
    }, []);

    useLayoutEffect(() => {
        if (!open) return undefined;
        place();
        window.addEventListener('scroll', place, true);
        window.addEventListener('resize', place);
        return () => {
            window.removeEventListener('scroll', place, true);
            window.removeEventListener('resize', place);
        };
    }, [open, place]);

    // Reposiciona depois de medir a altura real do tooltip
    useLayoutEffect(() => {
        if (open && tipRef.current) place();
    }, [open, pos?.width, place]);

    const show = () => setOpen(true);
    const hide = () => setOpen(false);

    return (
        <span
            ref={anchorRef}
            className={className}
            onMouseEnter={show}
            onMouseLeave={hide}
            onFocus={show}
            onBlur={hide}
            onKeyDown={(e) => { if (e.key === 'Escape') hide(); }}
            aria-describedby={open ? tipId : undefined}
        >
            {children}
            {open && ReactDOM.createPortal(
                <div
                    ref={tipRef}
                    id={tipId}
                    role="tooltip"
                    style={{ position: 'fixed', top: pos?.top ?? -9999, left: pos?.left ?? -9999, width: pos?.width ?? WIDTH }}
                    className="z-[300] pointer-events-none bg-gray-900/95 dark:bg-[#0b1220]/95 backdrop-blur border border-white/10 text-xs text-gray-100 rounded-xl shadow-2xl p-3"
                >
                    <ScopeDetails scope={scope} escopo={escopo} />
                </div>,
                document.body,
            )}
        </span>
    );
};

export default McpScopeTooltip;
