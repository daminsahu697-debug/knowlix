import { useEffect, useMemo, useState } from 'react';
import {
  Plus,
  Send,
  Copy,
  Check,
  MessageSquareText,
  BookOpen,
  Trash2,
  Loader2,
  ShieldCheck,
  AlertTriangle,
} from 'lucide-react';
import PageHeader from '../components/PageHeader';
import EmptyState from '../components/EmptyState';
import { useKnowlix } from '../hooks/useKnowlixStore';
import { sendChatQuery } from '../services/api';

const SUGGESTED_QUESTIONS = [
  'Summarize the main objective and contribution.',
  'What datasets and metrics are used?',
  'List the key limitations mentioned by the authors.',
  'Compare the methodologies across these papers.',
];

function VerificationPill({ verification }) {
  if (!verification?.status) return null;
  const s = verification.status;
  const styles =
    s === 'Grounded'
      ? 'border-emerald-400/25 text-emerald-300'
      : s === 'Citation validation failed'
        ? 'border-rose-400/25 text-rose-300'
        : 'border-amber-400/25 text-amber-300';
  const Icon = s === 'Grounded' ? ShieldCheck : AlertTriangle;

  return (
    <span
      title={`${verification.explanation} (${verification.disclaimer})`}
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${styles}`}
    >
      <Icon className="h-3 w-3" />
      {s}
    </span>
  );
}

export default function ResearchChatPage() {
  const { documents, sessions, deleteSession, syncWorkspace } = useKnowlix();

  const [activeSessionId, setActiveSessionId] = useState(null);
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [highlightedChunkId, setHighlightedChunkId] = useState(null);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(null);
  const [copiedId, setCopiedId] = useState(null);

  useEffect(() => {
    if (!activeSessionId && sessions.length > 0) {
      setActiveSessionId(sessions[0].id);
    }
  }, [sessions, activeSessionId]);

  const activeSession = useMemo(
    () => sessions.find((s) => s.id === activeSessionId) || null,
    [sessions, activeSessionId]
  );

  const displayedMessages = activeSession ? activeSession.messages : [];

  const lastAssistant = useMemo(() => {
    for (let i = displayedMessages.length - 1; i >= 0; i -= 1) {
      if (displayedMessages[i].role === 'assistant') {
        return displayedMessages[i];
      }
    }
    return null;
  }, [displayedMessages]);

  const activeCitations = lastAssistant?.citations || [];
  const followUps = lastAssistant?.followUpQuestions || [];

  function toggleDocSelection(docId) {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  }

  function handleNewSession() {
    setActiveSessionId(null);
    setHighlightedChunkId(null);
    setError(null);
  }

  async function handleCopy(id, text) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      // Clipboard API unavailable
    }
  }

  async function submitQuestion(text) {
    const question = text.trim();
    if (!question || sending) return;

    setInput('');
    setSending(true);
    setError(null);
    setHighlightedChunkId(null);

    try {
      const response = await sendChatQuery({
        question,
        documentIds: selectedDocIds,
        sessionId: activeSessionId,
      });
      await syncWorkspace();
      setActiveSessionId(response.session_id);
    } catch (err) {
      setError(err.message);
      setInput(question);
    } finally {
      setSending(false);
    }
  }

  async function handleSend(e) {
    e.preventDefault();
    await submitQuestion(input);
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Research Chat"
        description="Ask questions grounded in your indexed documents with verified page citations."
        actions={
          <button
            type="button"
            onClick={handleNewSession}
            className="kx-btn-primary inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-[13px] font-medium"
          >
            <Plus className="h-4 w-4" />
            New Chat
          </button>
        }
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Conversation Sidebar */}
        <aside className="kx-surface flex flex-col rounded-xl p-3 lg:col-span-3 lg:h-[620px]">
          <p className="px-2 pb-2 text-[11px] font-medium text-[var(--text-muted)]">
            Conversations
          </p>
          <div className="kx-scroll flex-1 space-y-0.5 overflow-y-auto">
            {sessions.length === 0 ? (
              <p className="px-2 py-2 text-[12px] text-[var(--text-muted)]">
                No conversations yet.
              </p>
            ) : (
              sessions.map((sess) => {
                const isActive = sess.id === activeSessionId;
                return (
                  <div
                    key={sess.id}
                    className={`group flex items-center justify-between gap-1 rounded-lg px-2.5 py-2 text-[12px] transition-colors ${
                      isActive
                        ? 'bg-[var(--bg-active)] text-[var(--text-primary)]'
                        : 'text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => {
                        setActiveSessionId(sess.id);
                        setHighlightedChunkId(null);
                        setError(null);
                      }}
                      className="flex min-w-0 flex-1 items-center gap-2 text-left"
                    >
                      <MessageSquareText className="h-3.5 w-3.5 shrink-0 text-[#818CF8]" />
                      <span className="truncate">{sess.title}</span>
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await deleteSession(sess.id);
                        if (activeSessionId === sess.id) setActiveSessionId(null);
                      }}
                      className="rounded p-1 text-[var(--text-muted)] opacity-0 hover:text-rose-400 group-hover:opacity-100"
                      aria-label="Delete conversation"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                );
              })
            )}
          </div>

          <div className="mt-3 border-t kx-border pt-3">
            <p className="mb-1.5 px-2 text-[11px] font-medium text-[var(--text-muted)]">
              Scope ({selectedDocIds.length === 0 ? 'All papers' : `${selectedDocIds.length} selected`})
            </p>
            {documents.length === 0 ? (
              <p className="px-2 text-[12px] text-[var(--text-muted)]">
                No papers indexed.
              </p>
            ) : (
              <div className="kx-scroll max-h-36 space-y-0.5 overflow-y-auto px-1">
                {documents.map((doc) => (
                  <label
                    key={doc.id}
                    className="flex cursor-pointer items-center gap-2 rounded-md px-1.5 py-1 text-[12px] text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]"
                  >
                    <input
                      type="checkbox"
                      checked={selectedDocIds.includes(doc.id)}
                      onChange={() => toggleDocSelection(doc.id)}
                      className="accent-[#6366F1]"
                    />
                    <span className="truncate">{doc.name}</span>
                  </label>
                ))}
              </div>
            )}
          </div>
        </aside>

        {/* Main Chat Panel */}
        <section className="kx-surface flex flex-col rounded-xl lg:col-span-6 lg:h-[620px]">
          <div className="flex items-center justify-between border-b kx-border px-4 py-3">
            <h2 className="truncate text-[13px] font-medium text-[var(--text-primary)]">
              {activeSession?.title || 'New Conversation'}
            </h2>
            <span className="text-[11px] text-[var(--text-muted)]">
              {selectedDocIds.length === 0
                ? 'All indexed papers'
                : `${selectedDocIds.length} scoped`}
            </span>
          </div>

          <div className="kx-scroll flex-1 space-y-4 overflow-y-auto p-5">
            {displayedMessages.length === 0 && !sending ? (
              <div className="space-y-5 py-2">
                <EmptyState
                  compact
                  icon={MessageSquareText}
                  title="Ask a question about your research"
                  description="Every answer is generated strictly from retrieved Qdrant passages and verified for citation validity."
                />
                <div className="space-y-1.5">
                  <p className="text-[11px] font-medium text-[var(--text-muted)]">
                    Suggested questions
                  </p>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {SUGGESTED_QUESTIONS.map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => setInput(q)}
                        className="rounded-lg border kx-border px-3 py-2 text-left text-[12px] text-[var(--text-secondary)] transition-colors hover:border-[#818CF8]/50 hover:text-[var(--text-primary)]"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              displayedMessages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex flex-col ${
                    msg.role === 'user' ? 'items-end' : 'items-start'
                  }`}
                >
                  <div
                    className={`max-w-[90%] rounded-xl px-3.5 py-2.5 text-[13px] leading-relaxed ${
                      msg.role === 'user'
                        ? 'bg-[#6366F1] text-white'
                        : 'border kx-border text-[var(--text-primary)]'
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{msg.content}</p>
                    {msg.role === 'assistant' && msg.citations?.length > 0 && (
                      <div className="mt-2.5 flex flex-wrap gap-1.5">
                        {msg.citations.slice(0, 5).map((c, idx) => (
                          <button
                            key={c.chunk_id || idx}
                            type="button"
                            onClick={() => setHighlightedChunkId(c.chunk_id)}
                            className="rounded-md border kx-border px-1.5 py-0.5 text-[10px] text-[#818CF8] hover:bg-[var(--bg-active)]"
                          >
                            Source {c.source_index ?? idx + 1} · p.{c.page_number ?? '—'}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2 px-1">
                    {msg.role === 'assistant' && (
                      <VerificationPill verification={msg.verification} />
                    )}
                    <button
                      type="button"
                      onClick={() => handleCopy(msg.id, msg.content)}
                      className="inline-flex items-center gap-1 text-[11px] text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    >
                      {copiedId === msg.id ? (
                        <>
                          <Check className="h-3 w-3 text-emerald-400" />
                          Copied
                        </>
                      ) : (
                        <>
                          <Copy className="h-3 w-3" />
                          Copy
                        </>
                      )}
                    </button>
                  </div>
                </div>
              ))
            )}

            {followUps.length > 0 && !sending && (
              <div className="pt-2">
                <p className="mb-1.5 text-[11px] font-medium text-[var(--text-muted)]">
                  Follow-up questions
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {followUps.map((fq) => (
                    <button
                      key={fq}
                      type="button"
                      onClick={() => submitQuestion(fq)}
                      className="rounded-lg border kx-border px-2.5 py-1.5 text-left text-[11px] text-[var(--text-secondary)] transition-colors hover:border-[#818CF8]/50 hover:text-[var(--text-primary)]"
                    >
                      {fq}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {sending && (
              <div className="flex items-center gap-2 text-[12px] text-[var(--text-secondary)]">
                <Loader2 className="h-4 w-4 animate-spin text-[#818CF8]" />
                Retrieving passages, generating answer, and verifying citations...
              </div>
            )}

            {error && (
              <div className="rounded-lg border border-rose-400/25 px-3.5 py-2.5 text-[12px] text-rose-300">
                {error}
              </div>
            )}
          </div>

          <form onSubmit={handleSend} className="border-t kx-border p-3">
            <div className="flex items-end gap-2">
              <textarea
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSend(e);
                  }
                }}
                placeholder="Ask a research question..."
                className="kx-input max-h-28 min-h-[38px] flex-1 resize-none rounded-lg px-3 py-2 text-[13px]"
              />
              <button
                type="submit"
                disabled={!input.trim() || sending}
                className="kx-btn-primary inline-flex h-[38px] shrink-0 items-center justify-center rounded-lg px-3.5 text-[13px] font-medium disabled:opacity-45"
                aria-label="Send message"
              >
                {sending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Send className="h-4 w-4" />
                )}
              </button>
            </div>
          </form>
        </section>

        {/* Source Citations Panel */}
        <aside className="kx-surface flex flex-col rounded-xl p-4 lg:col-span-3 lg:h-[620px]">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-[#818CF8]" />
              <h2 className="text-[13px] font-medium text-[var(--text-primary)]">
                Citations
              </h2>
            </div>
            {activeCitations.length > 0 && (
              <span className="text-[11px] text-[var(--text-muted)] tabular-nums">
                {activeCitations.length}
              </span>
            )}
          </div>

          <div className="kx-scroll flex-1 space-y-2.5 overflow-y-auto">
            {activeCitations.length === 0 ? (
              <EmptyState
                compact
                title="No sources yet"
                description="Click a source badge under any answer to inspect its exact passage."
              />
            ) : (
              activeCitations.map((c, idx) => {
                const isSelected = highlightedChunkId === c.chunk_id;
                return (
                  <article
                    key={c.chunk_id || idx}
                    onClick={() => setHighlightedChunkId(c.chunk_id)}
                    className={`cursor-pointer rounded-lg border p-3 text-[12px] transition-colors ${
                      isSelected
                        ? 'border-[#818CF8] bg-[var(--bg-active)]'
                        : 'kx-border hover:border-slate-500/40'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="font-medium text-[var(--text-primary)]">
                        [{c.source_index ?? idx + 1}] {c.document_name}
                      </p>
                      <span className="shrink-0 text-[11px] text-[#818CF8] tabular-nums">
                        p.{c.page_number ?? '—'}
                      </span>
                    </div>
                    <p className="mt-1.5 leading-relaxed text-[var(--text-secondary)]">
                      {c.passage}
                    </p>
                    <p className="mt-1.5 text-[10px] text-[var(--text-muted)] tabular-nums">
                      Score {Number(c.score).toFixed(3)} · {c.chunk_id}
                    </p>
                  </article>
                );
              })
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
