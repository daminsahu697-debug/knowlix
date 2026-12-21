export default function Logo({ compact = false }) {
  return (
    <div className="inline-flex items-center gap-2 select-none">
      <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-indigo-400/25 bg-indigo-500/10">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          className="h-4 w-4"
          aria-hidden="true"
        >
          <path
            d="M6 7L12 12L18 7M12 12L6 17M12 12L18 17M6 7V17M18 7V17"
            stroke="#818CF8"
            strokeWidth="1.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="6" cy="7" r="1.7" fill="#818CF8" />
          <circle cx="18" cy="7" r="1.7" fill="#6366F1" />
          <circle cx="12" cy="12" r="2" fill="#F8FAFC" />
          <circle cx="6" cy="17" r="1.7" fill="#6366F1" />
          <circle cx="18" cy="17" r="1.7" fill="#818CF8" />
        </svg>
      </div>

      {!compact && (
        <span className="text-[14px] font-semibold tracking-[0.08em] text-[var(--text-primary)]">
          KNOWLIX
        </span>
      )}
    </div>
  );
}
