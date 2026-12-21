import { Info } from 'lucide-react';

export default function BackendNotice({ title, message }) {
  return (
    <div className="flex items-start gap-2.5 rounded-lg border kx-border px-3.5 py-2.5 text-[12px] text-[var(--text-secondary)]">
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
      <p className="min-w-0 leading-relaxed">
        {title && (
          <span className="mr-1.5 font-medium text-[var(--text-primary)]">
            {title}:
          </span>
        )}
        {message}
      </p>
    </div>
  );
}
