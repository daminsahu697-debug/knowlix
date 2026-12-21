import { useEffect, useState } from 'react';
import {
  FileText,
  Lightbulb,
  Compass,
  HelpCircle,
  ShieldCheck,
  Loader2,
  Check,
  RefreshCw,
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

const SELECTED_DOC_KEY = 'knowlix_insights_selected_doc_v1';

export default function AiInsightsPage() {
  const { documents, insightsCache, setInsightResult, syncWorkspace } = useKnowlix();
  const [activeId, setActiveId] = useState(INSIGHT_MODULES[0].id);
  const [selectedDocId, setSelectedDocId] = useState(() => {
    try {
      return localStorage.getItem(SELECTED_DOC_KEY) || '';
    } catch {
      return '';
    }
  });
  const [claim, setClaim] = useState('');
  const [runningAll, setRunningAll] = useState(false);
  const [runningTabs, setRunningTabs] = useState({});
  const [tabErrors, setTabErrors] = useState({});

  useEffect(() => {
    if (!selectedDocId && documents.length > 0) {
      setSelectedDocId(documents[0].id);
    }
  }, [documents, selectedDocId]);

  useEffect(() => {
    try {
      if (selectedDocId) {
        localStorage.setItem(SELECTED_DOC_KEY, selectedDocId);
      }
    } catch {
      // Ignore storage errors
    }
  }, [selectedDocId]);

  const activeModule =
    INSIGHT_MODULES.find((m) => m.id === activeId) || INSIGHT_MODULES[0];

  const docResults = selectedDocId ? insightsCache[selectedDocId] || {} : {};
  const activeResult = docResults[activeId] || null;
  const activeError = tabErrors[activeId] || null;
  const isTabRunning = Boolean(runningTabs[activeId]);

  const completedCount = INSIGHT_MODULES.filter((m) => Boolean(docResults[m.id])).length;
  const allComplete = completedCount === INSIGHT_MODULES.length;

  async function runSingleModule(docId, tabId, customClaim = null) {
    setRunningTabs((prev) => ({ ...prev, [tabId]: true }));
    setTabErrors((prev) => ({ ...prev, [tabId]: null }));
    try {
      const data =
        tabId === 'summary'
          ? await summarizeDocument(docId)
          : await generateInsight({
              type: tabId,
              documentId: docId,
              claim: tabId === 'verification' && customClaim ? customClaim : null,
            });
      setInsightResult(docId, tabId, data);
      return { ok: true };
    } catch (err) {
      setTabErrors((prev) => ({ ...prev, [tabId]: err.message }));
      return { ok: false, error: err.message };
    } finally {
      setRunningTabs((prev) => ({ ...prev, [tabId]: false }));
    }
  }

  async function handleRunAll() {
    if (!selectedDocId || runningAll) return;
    setRunningAll(true);
    setTabErrors({});
    try {
      for (const mod of INSIGHT_MODULES) {
        const customClaim = mod.id === 'verification' ? claim.trim() : null;
        await runSingleModule(selectedDocId, mod.id, customClaim);
      }
      await syncWorkspace();
    } finally {
      setRunningAll(false);
    }
  }

  async function handleVerifyClaim() {
    if (!selectedDocId || isTabRunning) return;
    await runSingleModule(selectedDocId, 'verification', claim.trim() || null);
    await syncWorkspace();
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
                setTabErrors({});
              }}
              aria-label="Select document"
              className="kx-input h-9 max-w-[320px] rounded-lg px-3 text-[13px]"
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
              onClick={handleRunAll}
              disabled={!selectedDocId || runningAll}
              className="kx-btn-primary inline-flex h-9 items-center gap-1.5 rounded-lg px-4 text-[13px] font-medium disabled:opacity-45"
            >
              {runningAll ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Analyzing ({completedCount}/{INSIGHT_MODULES.length})
                </>
              ) : allComplete ? (
                <>
                  <RefreshCw className="h-3.5 w-3.5" />
                  Re-run All
                </>
              ) : (
                'Run Full Analysis'
              )}
            </button>
          </div>
        }
      />

      <div className="flex flex-wrap gap-1 border-b kx-border pb-px">
        {INSIGHT_MODULES.map((mod) => {
          const Icon = mod.icon;
          const isActive = mod.id === activeId;
          const isDone = Boolean(docResults[mod.id]);
          const isBusy = Boolean(runningTabs[mod.id]);
          return (
            <button
              key={mod.id}
              type="button"
              onClick={() => setActiveId(mod.id)}
              className={`inline-flex items-center gap-2 border-b-2 px-3 py-2.5 text-[13px] font-medium transition-colors ${
                isActive
                  ? 'border-[#818CF8] text-[var(--text-primary)]'
                  : 'border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{mod.title}</span>
              {isBusy ? (
                <Loader2 className="h-3 w-3 animate-spin text-[#818CF8]" />
              ) : isDone ? (
                <Check className="h-3 w-3 text-emerald-400" />
              ) : null}
            </button>
          );
        })}
      </div>

      {activeId === 'verification' && (
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            type="text"
            value={claim}
            onChange={(e) => setClaim(e.target.value)}
            placeholder="Optional: paste a specific claim to verify against the selected paper..."
            className="kx-input h-10 flex-1 rounded-lg px-3.5 text-[13px]"
          />
          <button
            type="button"
            onClick={handleVerifyClaim}
            disabled={!selectedDocId || isTabRunning || runningAll}
            className="kx-btn-secondary inline-flex h-10 items-center justify-center gap-1.5 rounded-lg px-4 text-[13px] font-medium disabled:opacity-45"
          >
            {isTabRunning ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Verifying...
              </>
            ) : (
              'Verify Claim'
            )}
          </button>
        </div>
      )}

      {activeError && <BackendNotice message={activeError} />}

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
          {activeResult?.strategy && (
            <span className="rounded-full border kx-border px-2.5 py-0.5 text-[11px] font-mono text-[var(--text-secondary)]">
              {activeResult.strategy}
            </span>
          )}
        </div>

        <div className="mt-6">
          {isTabRunning && !activeResult ? (
            <div className="flex items-center gap-2.5 py-6 text-[13px] text-[var(--text-secondary)]">
              <Loader2 className="h-4 w-4 animate-spin text-[#818CF8]" />
              Generating {activeModule.title.toLowerCase()}...
            </div>
          ) : activeResult?.sections ? (
            <dl className="divide-y divide-slate-500/10">
              {SUMMARY_LABELS.map(([key, label]) => (
                <div key={key} className="grid grid-cols-1 gap-1.5 py-3.5 sm:grid-cols-4 sm:gap-4">
                  <dt className="text-[12px] font-medium text-[var(--text-muted)]">
                    {label}
                  </dt>
                  <dd className="text-[13px] leading-relaxed text-[var(--text-primary)] sm:col-span-3">
                    {activeResult.sections[key]}
                  </dd>
                </div>
              ))}
            </dl>
          ) : activeResult ? (
            <div className="space-y-4">
              <div className="whitespace-pre-wrap text-[13px] leading-relaxed text-[var(--text-primary)]">
                {activeResult.content}
              </div>
              <p className="border-t kx-border pt-3 text-[11px] text-[var(--text-muted)]">
                Generated with {activeResult.model} from{' '}
                {activeResult.metadata?.passages_used ?? activeResult.citations?.length ?? 0} retrieved passage(s).
                Saved locally — switching tabs keeps this result.
              </p>
            </div>
          ) : (
            <EmptyState
              icon={activeModule.icon}
              title={`No ${activeModule.title.toLowerCase()} generated yet`}
              description="Click Run Full Analysis above to generate all 5 sections at once and keep them saved while you switch tabs."
            />
          )}
        </div>
      </section>
    </div>
  );
}
