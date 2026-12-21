import { RefreshCw } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import StatusBadge from '../components/StatusBadge';
import { useKnowlix } from '../hooks/useKnowlixStore';
import { API_BASE_URL } from '../services/api';

export default function SettingsPage() {
  const {
    theme,
    toggleTheme,
    backendStatus,
    systemStatus,
    refreshBackendStatus,
    stats,
  } = useKnowlix();

  return (
    <div className="max-w-3xl space-y-6">
      <PageHeader
        title="Settings"
        description="Workspace preferences, backend connectivity, and RAG configuration."
      />

      <section className="kx-surface divide-y divide-slate-500/10 rounded-xl">
        {/* Theme */}
        <div className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-[14px] font-medium text-[var(--text-primary)]">
              Appearance
            </h2>
            <p className="mt-0.5 text-[12px] text-[var(--text-secondary)]">
              Current theme: {theme === 'dark' ? 'Dark' : 'Light'}
            </p>
          </div>
          <button
            type="button"
            onClick={toggleTheme}
            className="kx-btn-secondary rounded-lg px-3.5 py-2 text-[12px] font-medium"
          >
            Switch to {theme === 'dark' ? 'Light' : 'Dark'}
          </button>
        </div>

        {/* Backend Endpoint */}
        <div className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <div className="flex items-center gap-2.5">
              <h2 className="text-[14px] font-medium text-[var(--text-primary)]">
                FastAPI Backend
              </h2>
              <StatusBadge
                status={backendStatus.reachable ? 'online' : 'offline'}
              />
            </div>
            <p className="mt-0.5 truncate font-mono text-[12px] text-[var(--text-muted)]">
              {API_BASE_URL}
            </p>
          </div>
          <button
            type="button"
            onClick={refreshBackendStatus}
            disabled={backendStatus.checking}
            className="kx-btn-secondary inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3.5 py-2 text-[12px] font-medium disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${backendStatus.checking ? 'animate-spin' : ''}`}
            />
            {backendStatus.checking ? 'Checking...' : 'Test Connection'}
          </button>
        </div>

        {/* Vector DB & Models */}
        <div className="p-5">
          <h2 className="text-[14px] font-medium text-[var(--text-primary)]">
            Vector Database & Models
          </h2>
          <dl className="mt-3 space-y-2 text-[12px]">
            <div className="flex justify-between gap-4">
              <dt className="text-[var(--text-muted)]">Vector Backend</dt>
              <dd className="font-mono text-[var(--text-primary)]">
                {systemStatus?.qdrant?.mode || backendStatus.vectorDb?.mode || '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-[var(--text-muted)]">Collection</dt>
              <dd className="font-mono text-[var(--text-primary)]">
                {systemStatus?.qdrant?.collection_name || '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-[var(--text-muted)]">Embedding Dim</dt>
              <dd className="font-mono text-[var(--text-primary)]">
                {systemStatus?.qdrant?.vector_size ?? 'Created dynamically on first upload'}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-[var(--text-muted)]">Gemini Configured</dt>
              <dd className="text-[var(--text-primary)]">
                {backendStatus.reachable
                  ? backendStatus.geminiConfigured
                    ? 'Yes'
                    : 'No'
                  : '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-[var(--text-muted)]">Chat / Embed Models</dt>
              <dd className="font-mono text-[var(--text-primary)]">
                {backendStatus.models
                  ? `${backendStatus.models.chat} · ${backendStatus.models.embedding}`
                  : '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-[var(--text-muted)]">RAG Parameters</dt>
              <dd className="font-mono text-[var(--text-primary)]">
                {systemStatus?.rag_config
                  ? `top_k=${systemStatus.rag_config.top_k} · chunk=${systemStatus.rag_config.chunk_size}/${systemStatus.rag_config.chunk_overlap}`
                  : '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-[var(--text-muted)]">Indexed Data</dt>
              <dd className="text-[var(--text-primary)] tabular-nums">
                {stats.totalDocuments} documents · {stats.indexedChunks} chunks
              </dd>
            </div>
          </dl>
        </div>

        {/* Security & Scope */}
        <div className="p-5">
          <h2 className="text-[14px] font-medium text-[var(--text-primary)]">
            Security & Scope
          </h2>
          <p className="mt-1 text-[12px] leading-relaxed text-[var(--text-secondary)]">
            API keys (<code className="font-mono text-[var(--text-primary)]">GEMINI_API_KEY</code>) stay strictly server-side in{' '}
            <code className="font-mono text-[var(--text-primary)]">backend/.env</code>. Single-user local MVP — authentication and multi-user isolation are not yet implemented.
          </p>
        </div>
      </section>
    </div>
  );
}
