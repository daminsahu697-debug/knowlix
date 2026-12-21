import { useMemo, useRef, useState } from 'react';
import {
  FileUp,
  Search,
  FileText,
  Trash2,
  X,
  AlertCircle,
  CheckCircle2,
  Loader2,
} from 'lucide-react';
import PageHeader from '../components/PageHeader';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import { useKnowlix } from '../hooks/useKnowlixStore';

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export default function ResearchLibraryPage() {
  const { documents, uploadDocuments, removeDocument } = useKnowlix();
  const fileInputRef = useRef(null);

  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedDocId, setSelectedDocId] = useState(null);
  const [feedback, setFeedback] = useState(null);

  const filteredDocs = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return documents;
    return documents.filter((doc) => doc.name.toLowerCase().includes(q));
  }, [documents, searchQuery]);

  const selectedDoc = useMemo(
    () => documents.find((doc) => doc.id === selectedDocId) || null,
    [documents, selectedDocId]
  );

  async function handleFiles(files) {
    if (uploading || !files?.length) return;
    setUploading(true);
    setFeedback(null);
    try {
      const result = await uploadDocuments(files);
      if (result.added.length > 0 && result.errors.length === 0 && result.rejected === 0) {
        setFeedback({
          type: 'success',
          text: `Indexed ${result.added.length} PDF ${result.added.length === 1 ? 'paper' : 'papers'} in your vector library.`,
        });
        setSelectedDocId(result.added[0].id);
      } else if (result.errors.length > 0) {
        setFeedback({
          type: 'error',
          text: result.errors.join(' | '),
        });
      } else if (result.rejected > 0 && result.added.length === 0) {
        setFeedback({
          type: 'error',
          text: 'Only PDF documents (.pdf) are supported.',
        });
      }
    } finally {
      setUploading(false);
    }
  }

  function onDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    handleFiles(event.dataTransfer.files);
  }

  async function handleDelete(docId) {
    setDeletingId(docId);
    setFeedback(null);
    try {
      await removeDocument(docId);
      if (selectedDocId === docId) setSelectedDocId(null);
    } catch (err) {
      setFeedback({ type: 'error', text: err.message });
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Research Library"
        description="Upload, parse, and index PDF research papers for semantic retrieval."
        actions={
          <button
            type="button"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="kx-btn-primary inline-flex items-center gap-2 rounded-lg px-4 py-2 text-[13px] font-medium disabled:opacity-60"
          >
            {uploading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Indexing...
              </>
            ) : (
              <>
                <FileUp className="h-4 w-4" />
                Upload PDF
              </>
            )}
          </button>
        }
      />

      {/* Upload Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={onDrop}
        onClick={() => !uploading && fileInputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (!uploading && (e.key === 'Enter' || e.key === ' ')) {
            e.preventDefault();
            fileInputRef.current?.click();
          }
        }}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-6 py-8 text-center transition-colors ${
          isDragging
            ? 'border-[#818CF8] bg-indigo-500/10'
            : 'border-slate-500/30 hover:border-[#818CF8]/60 hover:bg-[var(--bg-hover)]'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          multiple
          className="hidden"
          onChange={(e) => {
            if (e.target.files?.length) {
              handleFiles(e.target.files);
              e.target.value = '';
            }
          }}
        />
        {uploading ? (
          <>
            <Loader2 className="mb-2.5 h-5 w-5 animate-spin text-[#818CF8]" />
            <p className="text-[13px] font-medium text-[var(--text-primary)]">
              Extracting text, generating Gemini embeddings, and indexing chunks...
            </p>
          </>
        ) : (
          <>
            <FileUp className="mb-2.5 h-5 w-5 text-[#818CF8]" />
            <p className="text-[13px] font-medium text-[var(--text-primary)]">
              Drop PDF files here, or click to browse
            </p>
            <p className="mt-1 text-[12px] text-[var(--text-muted)]">
              Parsed with PyMuPDF · Embedded via Gemini · Persisted in vector storage
            </p>
          </>
        )}
      </div>

      {feedback && (
        <div
          className={`flex items-center justify-between gap-3 rounded-lg border px-3.5 py-2.5 text-[12px] ${
            feedback.type === 'success'
              ? 'border-emerald-400/25 text-emerald-300'
              : 'border-rose-400/25 text-rose-300'
          }`}
        >
          <span className="flex items-center gap-2">
            {feedback.type === 'success' ? (
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
            ) : (
              <AlertCircle className="h-3.5 w-3.5 shrink-0" />
            )}
            {feedback.text}
          </span>
          <button
            type="button"
            onClick={() => setFeedback(null)}
            className="opacity-70 hover:opacity-100"
            aria-label="Dismiss"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Document List + Details Panel */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section
          className={`kx-surface rounded-xl ${
            selectedDoc ? 'lg:col-span-2' : 'lg:col-span-3'
          }`}
        >
          <div className="flex flex-col gap-3 border-b kx-border px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
            <h2 className="text-[14px] font-medium text-[var(--text-primary)]">
              Documents ({filteredDocs.length})
            </h2>
            <div className="relative w-full sm:w-64">
              <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter documents..."
                className="kx-input h-8.5 w-full rounded-lg pl-8.5 pr-3 text-[12px]"
              />
            </div>
          </div>

          <div className="p-5">
            {documents.length === 0 ? (
              <EmptyState
                compact
                icon={FileText}
                title="No documents uploaded"
                description="Upload a PDF above to parse and index it."
              />
            ) : filteredDocs.length === 0 ? (
              <EmptyState
                compact
                icon={Search}
                title="No matching documents"
                description={`Nothing matched "${searchQuery}".`}
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-[13px]">
                  <thead>
                    <tr className="border-b kx-border text-[11px] font-medium text-[var(--text-muted)]">
                      <th className="pb-2.5 pr-4">Name</th>
                      <th className="pb-2.5 pr-4">Size</th>
                      <th className="pb-2.5 pr-4">Pages</th>
                      <th className="pb-2.5 pr-4">Chunks</th>
                      <th className="pb-2.5 pr-4">Uploaded</th>
                      <th className="pb-2.5 pr-4">Status</th>
                      <th className="pb-2.5 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-500/10">
                    {filteredDocs.map((doc) => {
                      const isSelected = selectedDocId === doc.id;
                      return (
                        <tr
                          key={doc.id}
                          onClick={() => setSelectedDocId(doc.id)}
                          className={`cursor-pointer transition-colors ${
                            isSelected
                              ? 'bg-[var(--bg-active)]'
                              : 'hover:bg-[var(--bg-hover)]'
                          }`}
                        >
                          <td className="py-3 pr-4">
                            <div className="flex items-center gap-2.5">
                              <FileText className="h-4 w-4 shrink-0 text-[#818CF8]" />
                              <span className="max-w-[220px] truncate font-medium text-[var(--text-primary)]">
                                {doc.name}
                              </span>
                            </div>
                          </td>
                          <td className="py-3 pr-4 text-[12px] text-[var(--text-secondary)] whitespace-nowrap tabular-nums">
                            {doc.sizeLabel}
                          </td>
                          <td className="py-3 pr-4 text-[12px] text-[var(--text-secondary)] whitespace-nowrap tabular-nums">
                            {doc.pageCount ?? '—'}
                          </td>
                          <td className="py-3 pr-4 text-[12px] text-[var(--text-secondary)] whitespace-nowrap tabular-nums">
                            {doc.chunkCount}
                          </td>
                          <td className="py-3 pr-4 text-[12px] text-[var(--text-secondary)] whitespace-nowrap">
                            {formatDate(doc.uploadedAt)}
                          </td>
                          <td className="py-3 pr-4">
                            <StatusBadge status={doc.status} />
                          </td>
                          <td className="py-3 text-right">
                            <button
                              type="button"
                              disabled={deletingId === doc.id}
                              onClick={(e) => {
                                e.stopPropagation();
                                handleDelete(doc.id);
                              }}
                              className="inline-flex h-7 w-7 items-center justify-center rounded-md text-[var(--text-muted)] transition-colors hover:bg-rose-500/10 hover:text-rose-400 disabled:opacity-40"
                              aria-label={`Delete ${doc.name}`}
                            >
                              {deletingId === doc.id ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              ) : (
                                <Trash2 className="h-3.5 w-3.5" />
                              )}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>

        {selectedDoc && (
          <aside className="kx-surface h-fit rounded-xl p-5">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-[11px] font-medium text-[var(--text-muted)]">
                  Document Info
                </p>
                <h3 className="mt-0.5 break-all text-[14px] font-medium text-[var(--text-primary)]">
                  {selectedDoc.name}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedDocId(null)}
                className="rounded-md p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
                aria-label="Close document details"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <dl className="mt-4 space-y-2.5 border-y kx-border py-4 text-[12px]">
              <div className="flex justify-between gap-2">
                <dt className="text-[var(--text-muted)]">Status</dt>
                <dd><StatusBadge status={selectedDoc.status} /></dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-[var(--text-muted)]">File size</dt>
                <dd className="text-[var(--text-primary)] tabular-nums">{selectedDoc.sizeLabel}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-[var(--text-muted)]">Pages</dt>
                <dd className="text-[var(--text-primary)] tabular-nums">
                  {selectedDoc.pageCount ?? '—'}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-[var(--text-muted)]">Indexed chunks</dt>
                <dd className="text-[var(--text-primary)] tabular-nums">
                  {selectedDoc.chunkCount}
                </dd>
              </div>
              {selectedDoc.vectorSize && (
                <div className="flex justify-between gap-2">
                  <dt className="text-[var(--text-muted)]">Embedding dim</dt>
                  <dd className="font-mono text-[var(--text-primary)] tabular-nums">
                    {selectedDoc.vectorSize}
                  </dd>
                </div>
              )}
              {selectedDoc.extractedChars > 0 && (
                <div className="flex justify-between gap-2">
                  <dt className="text-[var(--text-muted)]">Extracted chars</dt>
                  <dd className="text-[var(--text-primary)] tabular-nums">
                    {selectedDoc.extractedChars.toLocaleString()}
                  </dd>
                </div>
              )}
              {selectedDoc.processingDurationMs != null && (
                <div className="flex justify-between gap-2">
                  <dt className="text-[var(--text-muted)]">Processing time</dt>
                  <dd className="text-[var(--text-primary)] tabular-nums">
                    {(selectedDoc.processingDurationMs / 1000).toFixed(2)}s
                  </dd>
                </div>
              )}
              <div className="flex justify-between gap-2">
                <dt className="text-[var(--text-muted)]">Uploaded</dt>
                <dd className="text-[var(--text-primary)]">{formatDate(selectedDoc.uploadedAt)}</dd>
              </div>
            </dl>

            {selectedDoc.errorMessage && (
              <p className="mt-3 text-[12px] text-rose-300">
                {selectedDoc.errorMessage}
              </p>
            )}

            <button
              type="button"
              disabled={deletingId === selectedDoc.id}
              onClick={() => handleDelete(selectedDoc.id)}
              className="mt-4 inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-rose-500/25 px-3 py-2 text-[12px] font-medium text-rose-300 transition-colors hover:bg-rose-500/10 disabled:opacity-50"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete Document
            </button>
          </aside>
        )}
      </div>
    </div>
  );
}
