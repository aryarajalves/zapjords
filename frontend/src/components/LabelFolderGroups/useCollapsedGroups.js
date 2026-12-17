import { useState } from 'react';

/** Guarda quais grupos (pastas) estão recolhidos num seletor. */
const useCollapsedGroups = () => {
    const [collapsed, setCollapsed] = useState(() => new Set());
    const toggle = (id) => setCollapsed((prev) => {
        const next = new Set(prev);
        if (next.has(id)) next.delete(id); else next.add(id);
        return next;
    });
    return { isCollapsed: (id) => collapsed.has(id), toggle };
};

export default useCollapsedGroups;
