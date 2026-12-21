export default function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  compact = false,
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-xl border border-dashed kx-border text-center ${
        compact ? 'px-5 py-8' : 'px-6 py-12'
      }`}
    >
      {Icon && (
        <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg border kx-border text-[var(--text-muted)]">
          <Icon className="h-4 w-4" />
        </div>
      )}
      <h3 className="text-[13px] font-medium text-[var(--text-primary)]">
        {title}
      </h3>
      {description && (
        <p className="mt-1 max-w-sm text-[12px] leading-relaxed text-[var(--text-secondary)]">
          {description}
        </p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
