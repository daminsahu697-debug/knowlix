import { useNavigate } from 'react-router-dom';
import {
  FileUp,
  Database,
  MessageSquareText,
  GitCompareArrows,
  FileText,
  ArrowRight,
  Clock,
  Activity,
} from 'lucide-react';
import StatCard from '../components/StatCard';
import EmptyState from '../components/EmptyState';
import StatusBadge from '../components/StatusBadge';
import { useKnowlix } from '../hooks/useKnowlixStore';

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

function formatTime(iso) {
  if (!iso) return '';
  return new Date(iso).toLocaleTimeString(undefined, {
    hour: '2-digit',
    minute: '2-digit',
  });
}

export default function OverviewPage() {
  const navigate = useNavigate();
  const { documents, activities, stats } = useKnowlix();

  const recentDocs = documents.slice(0, 5);
  const recentActivities = activities.slice(0, 5);

  const quickActions = [
    { label: 'Upload Document', icon: FileUp, to: '/library' },
    { label: 'Ask AI', icon: MessageSquareText, to: '/chat' },
    { label: 'Compare Papers', icon: GitCompareArrows, to: '/compare' },
  ];

  return (
    <div className="space-y-8">
      {/* A. Compact Welcome Section */}
      <section className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-[22px]">
            Welcome back, Researcher
          </h1>
          <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
            Your research workspace is ready.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => navigate('/library')}
            className="kx-btn-primary inline-flex items-center gap-2 rounded-lg px-4 py-2 text-[13px] font-medium"
          >
            <FileUp className="h-4 w-4" />
            Upload Paper
          </button>
          <button
            type="button"
            onClick={() => navigate('/chat')}
            className="kx-btn-secondary inline-flex items-center gap-2 rounded-lg px-4 py-2 text-[13px] font-medium"
          >
            <MessageSquareText className="h-4 w-4" />
            Start Researching
          </button>
        </div>
      </section>

      {/* B. Statistics — 3 clean cards */}
      <section
        aria-label="Workspace metrics"
        className="grid grid-cols-1 gap-4 sm:grid-cols-3"
      >
        <StatCard
          label="Total Documents"
          value={stats.totalDocuments}
          icon={FileText}
        />
        <StatCard
          label="Indexed Knowledge Chunks"
          value={stats.indexedChunks}
          icon={Database}
        />
        <StatCard
          label="Research Questions"
          value={stats.researchQuestions}
          icon={MessageSquareText}
        />
      </section>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* C. Recent Research */}
        <section className="kx-surface rounded-xl lg:col-span-2">
          <div className="flex items-center justify-between border-b kx-border px-5 py-3.5">
            <h2 className="text-[14px] font-medium text-[var(--text-primary)]">
              Recent Research
            </h2>
            <button
              type="button"
              onClick={() => navigate('/library')}
              className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--accent)] hover:underline"
            >
              View all
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="p-5">
            {recentDocs.length === 0 ? (
              <EmptyState
                compact
                icon={FileText}
                title="No research papers yet"
                description="Upload a PDF in your library to see it listed here."
                action={
                  <button
                    type="button"
                    onClick={() => navigate('/library')}
                    className="kx-btn-secondary inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[12px] font-medium"
                  >
                    <FileUp className="h-3.5 w-3.5" />
                    Upload Paper
                  </button>
                }
              />
            ) : (
              <ul className="divide-y divide-slate-500/10">
                {recentDocs.map((doc) => (
                  <li key={doc.id}>
                    <button
                      type="button"
                      onClick={() => navigate('/library')}
                      className="flex w-full items-center justify-between gap-4 py-3 text-left transition-colors hover:bg-[var(--bg-hover)]"
                    >
                      <div className="flex min-w-0 items-center gap-3">
                        <FileText className="h-4 w-4 shrink-0 text-[#818CF8]" />
                        <span className="truncate text-[13px] font-medium text-[var(--text-primary)]">
                          {doc.name}
                        </span>
                      </div>
                      <div className="flex shrink-0 items-center gap-4">
                        <span className="hidden text-[12px] text-[var(--text-muted)] sm:inline">
                          {formatDate(doc.uploadedAt)}
                        </span>
                        <StatusBadge status={doc.status} />
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        {/* D. Quick Actions */}
        <section className="kx-surface h-fit rounded-xl">
          <div className="border-b kx-border px-5 py-3.5">
            <h2 className="text-[14px] font-medium text-[var(--text-primary)]">
              Quick Actions
            </h2>
          </div>
          <div className="space-y-1.5 p-3">
            {quickActions.map(({ label, icon: Icon, to }) => (
              <button
                key={to}
                type="button"
                onClick={() => navigate(to)}
                className="flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-[13px] font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-hover)]"
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 text-[#818CF8]" />
                  {label}
                </span>
                <ArrowRight className="h-3.5 w-3.5 text-[var(--text-muted)]" />
              </button>
            ))}
          </div>
        </section>
      </div>

      {/* E. Recent Activity */}
      <section className="kx-surface rounded-xl">
        <div className="border-b kx-border px-5 py-3.5">
          <h2 className="text-[14px] font-medium text-[var(--text-primary)]">
            Recent Activity
          </h2>
        </div>

        <div className="p-5">
          {recentActivities.length === 0 ? (
            <div className="flex items-center gap-2.5 py-2 text-[13px] text-[var(--text-muted)]">
              <Activity className="h-4 w-4" />
              <span>No recent activity yet.</span>
            </div>
          ) : (
            <ul className="divide-y divide-slate-500/10">
              {recentActivities.map((item) => (
                <li
                  key={item.id}
                  className="flex items-center justify-between gap-4 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-[13px] text-[var(--text-primary)]">
                      {item.title}
                    </p>
                    {item.detail && (
                      <p className="truncate text-[12px] text-[var(--text-muted)]">
                        {item.detail}
                      </p>
                    )}
                  </div>
                  <span className="inline-flex shrink-0 items-center gap-1 text-[11px] text-[var(--text-muted)]">
                    <Clock className="h-3 w-3" />
                    {formatTime(item.timestamp)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  );
}
