export const COLUMN_COLORS = {
  blue: {
    label: 'Azul',
    dot: 'bg-blue-500',
    border: 'border-t-blue-500',
    badge: 'bg-blue-500/15 text-blue-400 border-blue-500/30',
  },
  amber: {
    label: 'Âmbar',
    dot: 'bg-amber-500',
    border: 'border-t-amber-500',
    badge: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  },
  rose: {
    label: 'Rosa / Bug',
    dot: 'bg-rose-500',
    border: 'border-t-rose-500',
    badge: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  },
  emerald: {
    label: 'Verde',
    dot: 'bg-emerald-500',
    border: 'border-t-emerald-500',
    badge: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  },
  purple: {
    label: 'Roxo',
    dot: 'bg-purple-500',
    border: 'border-t-purple-500',
    badge: 'bg-purple-500/15 text-purple-400 border-purple-500/30',
  },
  indigo: {
    label: 'Índigo',
    dot: 'bg-indigo-500',
    border: 'border-t-indigo-500',
    badge: 'bg-indigo-500/15 text-indigo-400 border-indigo-500/30',
  },
  cyan: {
    label: 'Ciano',
    dot: 'bg-cyan-500',
    border: 'border-t-cyan-500',
    badge: 'bg-cyan-500/15 text-cyan-400 border-cyan-500/30',
  },
  slate: {
    label: 'Cinza',
    dot: 'bg-slate-400',
    border: 'border-t-slate-400',
    badge: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  },
};

export const PRIORITIES = {
  low: { label: 'Baixa', badge: 'bg-slate-500/15 text-slate-300 border-slate-500/30', ring: '' },
  medium: { label: 'Média', badge: 'bg-blue-500/15 text-blue-400 border-blue-500/30', ring: '' },
  high: { label: 'Alta', badge: 'bg-amber-500/15 text-amber-400 border-amber-500/30', ring: 'border-l-4 border-l-amber-500' },
  urgent: { label: 'Urgente', badge: 'bg-rose-500/20 text-rose-400 border-rose-500/40', ring: 'border-l-4 border-l-rose-500' },
};

export const LABEL_COLORS = [
  { id: 'blue', label: 'Azul', cls: 'bg-blue-500/20 text-blue-300 border-blue-500/30' },
  { id: 'emerald', label: 'Verde', cls: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30' },
  { id: 'amber', label: 'Amarelo', cls: 'bg-amber-500/20 text-amber-300 border-amber-500/30' },
  { id: 'rose', label: 'Vermelho', cls: 'bg-rose-500/20 text-rose-300 border-rose-500/30' },
  { id: 'purple', label: 'Roxo', cls: 'bg-purple-500/20 text-purple-300 border-purple-500/30' },
  { id: 'cyan', label: 'Ciano', cls: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/30' },
];

export function formatMinutes(minutes) {
  const total = Math.max(0, Number(minutes || 0));
  if (total === 0) return '0m';
  const h = Math.floor(total / 60);
  const m = total % 60;
  if (h > 0 && m > 0) return `${h}h ${m}m`;
  if (h > 0) return `${h}h`;
  return `${m}m`;
}

export function formatSeconds(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds || 0)));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const pad = (n) => String(n).padStart(2, '0');
  if (h > 0) return `${pad(h)}:${pad(m)}:${pad(s)}`;
  return `${pad(m)}:${pad(s)}`;
}

export function getCardLiveSeconds(card, nowMs = Date.now()) {
  const base = Number(card?.tracked_seconds || 0);
  if (!card?.timer_started_at) return base;
  const startedMs = Date.parse(card.timer_started_at);
  if (Number.isNaN(startedMs)) return base;
  return base + Math.max(0, Math.floor((nowMs - startedMs) / 1000));
}

export function getBrazilTodayIso() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Sao_Paulo' }).format(new Date());
}

export function getDueDateStatus(dueDate) {
  if (!dueDate) return null;
  const today = getBrazilTodayIso();
  const [y, m, d] = dueDate.split('-');
  const formatted = y && m && d ? `${d}/${m}` : dueDate;
  if (dueDate < today) {
    return { status: 'overdue', label: `Atrasada (${formatted})`, cls: 'bg-rose-500/20 text-rose-400 border-rose-500/40' };
  }
  if (dueDate === today) {
    return { status: 'today', label: `Hoje (${formatted})`, cls: 'bg-amber-500/20 text-amber-400 border-amber-500/40' };
  }
  return { status: 'upcoming', label: formatted, cls: 'bg-slate-700/60 text-slate-300 border-slate-600/50' };
}

export function isSafeHttpUrl(url) {
  if (!url || typeof url !== 'string') return false;
  const clean = url.trim();
  return /^https?:\/\//i.test(clean) || clean.startsWith('/static/uploads/');
}

export function formatBrasiliaDateTime(isoString) {
  if (!isoString || typeof isoString !== 'string') return '';
  const trimmed = isoString.trim();
  const hasTz = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(trimmed);
  const normalized = trimmed.includes('T') && !hasTz ? `${trimmed}Z` : trimmed;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return '';
  return new Intl.DateTimeFormat('pt-BR', {
    timeZone: 'America/Sao_Paulo',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}
