export default function StatCard({ label, value, icon: Icon }) {
  return (
    <div className="kx-surface flex h-full items-center justify-between gap-4 rounded-xl px-5 py-4">
      <div className="min-w-0">
        <p className="text-[12px] font-medium text-[var(--text-secondary)]">
          {label}
        </p>
        <p className="mt-1 text-2xl font-semibold tracking-tight text-[var(--text-primary)] tabular-nums">
          {value}
        </p>
      </div>
      {Icon && (
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border kx-border text-[#818CF8]">
          <Icon className="h-4 w-4" />
        </div>
      )}
    </div>
  );
}
