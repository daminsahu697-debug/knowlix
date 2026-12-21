import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Search, FileText, Loader2 } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import EmptyState from '../components/EmptyState';
import BackendNotice from '../components/BackendNotice';
import { semanticSearch } from '../services/api';

export default function SemanticSearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [query, setQuery] = useState(searchParams.get('q') || '');
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState(null);
  const [hasSearched, setHasSearched] = useState(false);
  const [results, setResults] = useState([]);

  useEffect(() => {
    const paramQ = searchParams.get('q') || '';
    if (paramQ) setQuery(paramQ);
  }, [searchParams]);

  async function handleSearch(e) {
    e.preventDefault();
    const cleaned = query.trim();
    if (!cleaned || searching) return;

    setSearchParams({ q: cleaned });
    setSearching(true);
    setHasSearched(true);
    setSearchError(null);
    setResults([]);

    try {
      const response = await semanticSearch({ query: cleaned, topK: 8 });
      setResults(Array.isArray(response?.results) ? response.results : []);
    } catch (err) {
      setSearchError(err.message);
    } finally {
      setSearching(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Semantic Search"
        description="Search passages across your library using Gemini embeddings and vector similarity."
      />

      <form onSubmit={handleSearch} className="flex flex-col gap-2.5 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask a conceptual question or describe a passage..."
            className="kx-input h-11 w-full rounded-lg pl-10 pr-4 text-[13px]"
            aria-label="Semantic search query"
          />
        </div>
        <button
          type="submit"
          disabled={!query.trim() || searching}
          className="kx-btn-primary inline-flex h-11 items-center justify-center gap-2 rounded-lg px-5 text-[13px] font-medium disabled:opacity-45"
        >
          {searching ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Searching...
            </>
          ) : (
            'Search'
          )}
        </button>
      </form>

      {searchError && <BackendNotice message={searchError} />}

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-[13px] font-medium text-[var(--text-secondary)]">
            Relevant Passages
          </h2>
          {results.length > 0 && (
            <span className="text-[12px] text-[var(--text-muted)] tabular-nums">
              {results.length} matches
            </span>
          )}
        </div>

        {results.length === 0 ? (
          <EmptyState
            icon={FileText}
            title={hasSearched ? 'No matching passages found' : 'No search results yet'}
            description={
              hasSearched
                ? 'Try a different query or verify that PDF documents are indexed in your Research Library.'
                : 'Enter a query above to retrieve the closest passages ranked by cosine similarity.'
            }
          />
        ) : (
          <div className="space-y-3">
            {results.map((item, idx) => (
              <article key={item.chunk_id || idx} className="kx-surface rounded-xl p-5">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-[12px]">
                  <span className="font-medium text-[var(--text-primary)]">
                    {item.document_name}{' '}
                    <span className="font-normal text-[var(--text-muted)]">
                      · Page {item.page_number ?? '—'}
                    </span>
                  </span>
                  {typeof item.score === 'number' && (
                    <span className="text-[11px] font-medium text-[#818CF8] tabular-nums">
                      Score {item.score.toFixed(3)}
                    </span>
                  )}
                </div>
                <p className="text-[13px] leading-relaxed text-[var(--text-secondary)]">
                  {item.passage}
                </p>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
