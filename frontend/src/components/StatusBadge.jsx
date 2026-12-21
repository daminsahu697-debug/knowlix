const STATUS_MAP = {
  pending_indexing: {
    label: 'Pending',
    dot: 'bg-amber-400',
    classes: 'text-[var(--text-secondary)] border-slate-500/20',
  },
  processing: {
    label: 'Processing',
    dot: 'bg-indigo-400',
    classes: 'text-indigo-300 border-indigo-400/25',
  },
  indexed: {
    label: 'Indexed',
    dot: 'bg-emerald-400',
    classes: 'text-emerald-300 border-emerald-400/25',
  },
  failed: {
    label: 'Failed',
    dot: 'bg-rose-400',
    classes: 'text-rose-300 border-rose-400/25',
  },
  phase2: {
    label: 'Backend Pending',
    dot: 'bg-slate-400',
    classes: 'text-[var(--text-secondary)] border-slate-500/20',
  },
  online: {
    label: 'Connected',
    dot: 'bg-emerald-400',
    classes: 'text-emerald-300 border-emerald-400/25',
  },
  offline: {
    label: 'Offline',
    dot: 'bg-slate-400',
    classes: 'text-[var(--text-secondary)] border-slate-500/20',
  },
};

export default function StatusBadge({ status = 'pending_indexing', label }) {
  const cfg = STATUS_MAP[status] || STATUS_MAP.pending_indexing;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${cfg.classes}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
      {label || cfg.label}
    </span>
  );
}
