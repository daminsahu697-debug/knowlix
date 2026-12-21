import { useState } from 'react';
import { GitCompareArrows, Loader2 } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import BackendNotice from '../components/BackendNotice';
import { useKnowlix } from '../hooks/useKnowlixStore';
import { compareDocuments } from '../services/api';

const DEFAULT_DIMENSIONS = [
  { key: 'research_objectives', title: 'Research Objectives' },
  { key: 'problem_statements', title: 'Problem Statements' },
  { key: 'methodologies', title: 'Methodologies' },
  { key: 'datasets', title: 'Datasets' },
  { key: 'experimental_approaches', title: 'Experimental Approaches' },
  { key: 'results', title: 'Results' },
  { key: 'limitations', title: 'Limitations' },
  { key: 'similarities', title: 'Similarities' },
  { key: 'differences', title: 'Differences' },
  { key: 'research_gaps', title: 'Research Gaps' },
];

export default function DocumentComparisonPage() {
  const { documents, syncWorkspace } = useKnowlix();
  const [selectedIds, setSelectedIds] = useState([]);
  const [comparing, setComparing] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  function toggleDoc(id) {
    setResult(null);
    setError(null);
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  }

  async function handleCompare() {
    if (selectedIds.length < 2 || comparing) return;
    setComparing(true);
    setError(null);
    try {
      const data = await compareDocuments(selectedIds);
      setResult(data);
      await syncWorkspace();
    } catch (err) {
      setError(err.message);
    } finally {
      setComparing(false);
    }
  }

  const comparedDocs =
    result?.documents ||
    selectedIds
      .map((id) => documents.find((d) => d.id === id))
      .filter(Boolean)
      .map((d) => ({ id: d.id, name: d.name }));

  const rows = result?.dimensions || DEFAULT_DIMENSIONS;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Document Comparison"
        description="Select two or more indexed papers to compare evidence side by side."
        actions={
          <button
            type="button"
            onClick={handleCompare}
            disabled={selectedIds.length < 2 || comparing}
            className="kx-btn-primary inline-flex items-center gap-2 rounded-lg px-4 py-2 text-[13px] font-medium disabled:opacity-45"
          >
            {comparing ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Comparing...
              </>
            ) : (
              <>
                <GitCompareArrows className="h-4 w-4" />
                Compare ({selectedIds.length})
              </>
            )}
          </button>
        }
      />

      <section className="kx-surface rounded-xl p-5">
        <p className="mb-3 text-[12px] font-medium text-[var(--text-secondary)]">
          Select papers to compare (2 to 5)
        </p>
        {documents.length === 0 ? (
          <p className="text-[12px] text-[var(--text-muted)]">
            Upload PDF documents in your Research Library first.
          </p>
        ) : (
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {documents.map((doc) => {
              const checked = selectedIds.includes(doc.id);
              return (
                <label
                  key={doc.id}
                  className={`flex cursor-pointer items-center gap-2.5 rounded-lg border px-3 py-2 text-[12px] transition-colors ${
                    checked
                      ? 'border-[#818CF8]/60 bg-[var(--bg-active)] text-[var(--text-primary)]'
                      : 'kx-border text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={!checked && selectedIds.length >= 5}
                    onChange={() => toggleDoc(doc.id)}
                    className="accent-[#6366F1]"
                  />
                  <span className="truncate">{doc.name}</span>
                </label>
              );
            })}
          </div>
        )}

        {error && (
          <div className="mt-4">
            <BackendNotice message={error} />
          </div>
        )}
      </section>

      {result?.explanation && (
        <section className="kx-surface rounded-xl p-5">
          <h2 className="text-[13px] font-medium text-[var(--text-primary)]">
            Synthesis
          </h2>
          <p className="mt-1.5 text-[13px] leading-relaxed text-[var(--text-secondary)]">
            {result.explanation}
          </p>
        </section>
      )}

      <section className="kx-surface overflow-x-auto rounded-xl">
        <table className="w-full text-left text-[12px]">
          <thead>
            <tr className="border-b kx-border text-[11px] font-medium text-[var(--text-muted)]">
              <th className="w-48 px-5 py-3">Dimension</th>
              {comparedDocs.length > 0 ? (
                comparedDocs.map((d) => (
                  <th key={d.id} className="min-w-[220px] px-4 py-3">
                    {d.name}
                  </th>
                ))
              ) : (
                <th className="px-4 py-3">Selected Papers</th>
              )}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-500/10">
            {rows.map((row) => {
              const isSynthesisRow =
                row.key === 'similarities' ||
                row.key === 'differences' ||
                row.key === 'research_gaps';
              return (
                <tr key={row.key} className="align-top">
                  <td className="px-5 py-4 text-[13px] font-medium text-[var(--text-primary)]">
                    {row.title}
                  </td>
                  {comparedDocs.length === 0 ? (
                    <td className="px-4 py-4 text-[var(--text-muted)]">
                      Select 2+ papers and click Compare
                    </td>
                  ) : isSynthesisRow ? (
                    <td
                      colSpan={comparedDocs.length}
                      className="px-4 py-4 leading-relaxed text-[var(--text-secondary)]"
                    >
                      {row.summary || (
                        <span className="text-[var(--text-muted)]">
                          Awaiting comparison
                        </span>
                      )}
                    </td>
                  ) : (
                    comparedDocs.map((d) => (
                      <td
                        key={d.id}
                        className="px-4 py-4 leading-relaxed text-[var(--text-secondary)]"
                      >
                        {row.per_document?.[d.id] || (
                          <span className="text-[var(--text-muted)]">
                            Awaiting comparison
                          </span>
                        )}
                      </td>
                    ))
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>
    </div>
  );
}
