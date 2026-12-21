import { useState } from 'react';
import {
  FileText,
  Lightbulb,
  Compass,
  HelpCircle,
  ShieldCheck,
  Loader2,
} from 'lucide-react';
import PageHeader from '../components/PageHeader';
import BackendNotice from '../components/BackendNotice';
import EmptyState from '../components/EmptyState';
import { useKnowlix } from '../hooks/useKnowlixStore';
import { generateInsight, summarizeDocument } from '../services/api';

const INSIGHT_MODULES = [
  {
    id: 'summary',
    title: 'Summarization',
    description: '9-section structured paper summary (map-reduce for long PDFs).',
    icon: FileText,
  },
  {
    id: 'findings',
    title: 'Key Findings',
    description: 'Extract primary claims and empirical results.',
    icon: Lightbulb,
  },
  {
    id: 'gaps',
    title: 'Research Gaps',
    description: 'Identify limitations and open questions.',
    icon: Compass,
  },
  {
    id: 'followup',
    title: 'Follow-up Questions',
    description: 'Generate next-step research questions.',
    icon: HelpCircle,
  },
  {
    id: 'verification',
    title: 'Answer Verification',
    description: 'Verify claims against cited PDF passages.',
    icon: ShieldCheck,
  },
];

const SUMMARY_LABELS = [
  ['title', 'Research Title'],
  ['objective', 'Research Objective'],
  ['problem_statement', 'Problem Statement'],
  ['methodology', 'Methodology'],
  ['dataset', 'Dataset'],
  ['key_findings', 'Key Findings'],
  ['results', 'Results'],
  ['limitations', 'Limitations'],
  ['future_directions', 'Future Research Directions'],
];

export default function AiInsightsPage() {
  const { documents, syncWorkspace } = useKnowlix();
  const [activeId, setActiveId] = useState(INSIGHT_MODULES[0].id);
  const [selectedDocId, setSelectedDocId] = useState('');
  const [claim, setClaim] = useState('');
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const activeModule =
    INSIGHT_MODULES.find((m) => m.id === activeId) || INSIGHT_MODULES[0];

  async function handleRun() {
    if (!selectedDocId || running) return;
    setRunning(true);
    setError(null);
    setResult(null);
    try {
      const data =
        activeId === 'summary'
          ? await summarizeDocument(selectedDocId)
          : await generateInsight({
              type: activeId,
              documentId: selectedDocId,
              claim: activeId === 'verification' ? claim.trim() : null,
            });
      setResult(data);
      await syncWorkspace();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Insights"
        description="Structured summarization, extraction, and verification grounded in your indexed papers."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedDocId}
              onChange={(e) => {
                setSelectedDocId(e.target.value);
                setResult(null);
              }}
              aria-label="Select document"
              className="kx-input h-9 rounded-lg px-3 text-[13px]"
            >
              <option value="">Select a paper...</option>
              {documents.map((doc) => (
                <option key={doc.id} value={doc.id}>
                  {doc.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={handleRun}
              disabled={!selectedDocId || running}
              className="kx-btn-primary inline-flex h-9 items-center gap-1.5 rounded-lg px-4 text-[13px] font-medium disabled:opacity-45"
            >
              {running ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Analyzing...
                </>
              ) : (
                'Run Analysis'
              )}
            </button>
          </div>
        }
      />

      <div className="flex flex-wrap gap-1 border-b kx-border pb-px">
        {INSIGHT_MODULES.map((mod) => {
          const Icon = mod.icon;
          const isActive = mod.id === activeId;
          return (
            <button
              key={mod.id}
              type="button"
              onClick={() => {
                setActiveId(mod.id);
                setError(null);
                setResult(null);
              }}
              className={`inline-flex items-center gap-2 border-b-2 px-3 py-2.5 text-[13px] font-medium transition-colors ${
                isActive
                  ? 'border-[#818CF8] text-[var(--text-primary)]'
                  : 'border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {mod.title}
            </button>
          );
        })}
      </div>

      {activeId === 'verification' && (
        <input
          type="text"
          value={claim}
          onChange={(e) => setClaim(e.target.value)}
          placeholder="Optional: paste a specific claim to verify against the selected paper..."
          className="kx-input h-10 w-full rounded-lg px-3.5 text-[13px]"
        />
      )}

      {error && <BackendNotice message={error} />}

      <section className="kx-surface rounded-xl p-6">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-[15px] font-medium text-[var(--text-primary)]">
              {activeModule.title}
            </h2>
            <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
              {activeModule.description}
            </p>
          </div>
          {result?.strategy && (
            <span className="rounded-full border kx-border px-2.5 py-0.5 text-[11px] font-mono text-[var(--text-secondary)]">
              {result.strategy}
            </span>
          )}
        </div>

        <div className="mt-6">
          {running ? (
            <div className="flex items-center gap-2.5 py-6 text-[13px] text-[var(--text-secondary)]">
              <Loader2 className="h-4 w-4 animate-spin text-[#818CF8]" />
              Running Gemini analysis against document evidence...
            </div>
          ) : result?.sections ? (
            <dl className="divide-y divide-slate-500/10">
              {SUMMARY_LABELS.map(([key, label]) => (
                <div key={key} className="grid grid-cols-1 gap-1.5 py-3.5 sm:grid-cols-4 sm:gap-4">
                  <dt className="text-[12px] font-medium text-[var(--text-muted)]">
                    {label}
                  </dt>
                  <dd className="text-[13px] leading-relaxed text-[var(--text-primary)] sm:col-span-3">
                    {result.sections[key]}
                  </dd>
                </div>
              ))}
            </dl>
          ) : result ? (
            <div className="space-y-4">
              <div className="whitespace-pre-wrap text-[13px] leading-relaxed text-[var(--text-primary)]">
                {result.content}
              </div>
              <p className="border-t kx-border pt-3 text-[11px] text-[var(--text-muted)]">
                Generated with {result.model} from{' '}
                {result.metadata?.passages_used ?? result.citations?.length ?? 0} retrieved passage(s).
              </p>
            </div>
          ) : (
            <EmptyState
              icon={activeModule.icon}
              title={`No ${activeModule.title.toLowerCase()} generated yet`}
              description="Select an indexed paper above and click Run Analysis."
            />
          )}
        </div>
      </section>
    </div>
  );
}
