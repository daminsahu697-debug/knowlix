import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import {
  checkBackendHealth,
  deleteChatSessionApi,
  deleteDocumentFromApi,
  fetchChatSessions,
  fetchSystemStatus,
  fetchWorkspaceActivity,
  fetchWorkspaceStats,
  listDocuments,
  uploadDocumentToApi,
} from '../services/api';

const THEME_KEY = 'knowlix_theme_v1';
const INSIGHTS_KEY = 'knowlix_insights_cache_v1';
const KnowlixContext = createContext(null);

function loadInsightsCache() {
  try {
    const raw = localStorage.getItem(INSIGHTS_KEY);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

export function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  const idx = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / Math.pow(1024, idx);
  return `${value >= 10 || idx === 0 ? value.toFixed(0) : value.toFixed(1)} ${units[idx]}`;
}

function normalizeDoc(raw) {
  return {
    id: raw.id,
    name: raw.name,
    fileHash: raw.file_hash || null,
    sizeBytes: raw.size_bytes ?? 0,
    sizeLabel: formatBytes(raw.size_bytes ?? 0),
    pageCount: raw.page_count ?? null,
    extractedChars: raw.extracted_chars ?? 0,
    chunkCount: raw.chunk_count ?? 0,
    embeddedChunks: raw.embedded_chunks ?? raw.chunk_count ?? 0,
    processingDurationMs: raw.processing_duration_ms ?? null,
    embeddingModel: raw.embedding_model ?? null,
    vectorSize: raw.vector_size ?? null,
    uploadedAt: raw.uploaded_at,
    status: raw.status || 'pending_indexing',
    errorMessage: raw.error_message || null,
  };
}

function normalizeSession(raw) {
  return {
    id: raw.id,
    title: raw.title,
    selectedDocIds: raw.selected_doc_ids || [],
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
    messages: (raw.messages || []).map((m) => ({
      id: m.id,
      role: m.role,
      content: m.content,
      citations: m.citations || [],
      verification: m.verification || null,
      followUpQuestions: m.follow_up_questions || [],
      timestamp: m.timestamp,
    })),
  };
}

export function KnowlixProvider({ children }) {
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem(THEME_KEY) || 'dark';
    } catch {
      return 'dark';
    }
  });

  const [documents, setDocuments] = useState([]);
  const [activities, setActivities] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [insightsCache, setInsightsCache] = useState(() => loadInsightsCache());
  const [systemStatus, setSystemStatus] = useState(null);
  const [serverStats, setServerStats] = useState({
    total_documents: 0,
    indexed_chunks: 0,
    research_sessions: 0,
    research_questions: 0,
    questions_answered: 0,
  });

  const [notifications, setNotifications] = useState([]);
  const [globalSearch, setGlobalSearch] = useState('');
  const [loadingWorkspace, setLoadingWorkspace] = useState(false);

  const [backendStatus, setBackendStatus] = useState({
    checking: false,
    reachable: false,
    phase: null,
    vectorDb: null,
    geminiConfigured: false,
    models: null,
    error: null,
    checkedAt: null,
  });

  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'light') {
      root.classList.remove('dark');
      root.classList.add('light');
    } else {
      root.classList.remove('light');
      root.classList.add('dark');
    }
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      // Ignore storage errors
    }
  }, [theme]);

  const syncWorkspace = useCallback(async () => {
    setLoadingWorkspace(true);
    try {
      const [docsRes, statsRes, activityRes, sessionsRes, sysRes] = await Promise.all([
        listDocuments(),
        fetchWorkspaceStats(),
        fetchWorkspaceActivity(15),
        fetchChatSessions(),
        fetchSystemStatus().catch(() => null),
      ]);
      setDocuments((docsRes || []).map(normalizeDoc));
      if (statsRes) setServerStats(statsRes);
      setActivities(activityRes || []);
      setSessions((sessionsRes || []).map(normalizeSession));
      if (sysRes) setSystemStatus(sysRes);
    } catch {
      // Backend connectivity is reflected via backendStatus
    } finally {
      setLoadingWorkspace(false);
    }
  }, []);

  const refreshBackendStatus = useCallback(async () => {
    setBackendStatus((prev) => ({ ...prev, checking: true }));
    const res = await checkBackendHealth();
    setBackendStatus({
      checking: false,
      reachable: res.reachable,
      phase: res.data?.phase || null,
      vectorDb: res.data?.vector_db || null,
      geminiConfigured: Boolean(res.data?.gemini_configured),
      models: res.data?.models || null,
      error: res.error || null,
      checkedAt: new Date().toISOString(),
    });

    if (res.reachable) {
      await syncWorkspace();
      setNotifications([
        {
          id: 'notif_live',
          title: 'Backend connected',
          message: `Qdrant (${res.data?.vector_db?.mode || 'local'}) · Gemini ${res.data?.models?.chat || ''}.`,
          timestamp: new Date().toISOString(),
          read: true,
        },
      ]);
    } else {
      setNotifications([
        {
          id: 'notif_offline',
          title: 'Backend offline',
          message: 'Start the FastAPI server on port 8000 to index PDFs and run RAG queries.',
          timestamp: new Date().toISOString(),
          read: false,
        },
      ]);
    }
    return res;
  }, [syncWorkspace]);

  useEffect(() => {
    refreshBackendStatus();
  }, [refreshBackendStatus]);

  const uploadDocuments = useCallback(
    async (fileList) => {
      const files = Array.from(fileList || []);
      const pdfs = files.filter(
        (file) =>
          file.type === 'application/pdf' ||
          file.name.toLowerCase().endsWith('.pdf')
      );
      const rejected = files.length - pdfs.length;

      const added = [];
      const errors = [];

      for (const file of pdfs) {
        try {
          const uploaded = await uploadDocumentToApi(file);
          added.push(normalizeDoc(uploaded));
        } catch (err) {
          errors.push(`${file.name}: ${err.message}`);
        }
      }

      if (added.length > 0 || errors.length > 0) {
        await syncWorkspace();
      }
      return { added, rejected, errors };
    },
    [syncWorkspace]
  );

  const setInsightResult = useCallback((docId, tabId, data) => {
    setInsightsCache((prev) => {
      const next = {
        ...prev,
        [docId]: {
          ...(prev[docId] || {}),
          [tabId]: data,
        },
      };
      try {
        localStorage.setItem(INSIGHTS_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage quota errors
      }
      return next;
    });
  }, []);

  const removeDocument = useCallback(
    async (docId) => {
      await deleteDocumentFromApi(docId);
      setInsightsCache((prev) => {
        if (!prev[docId]) return prev;
        const next = { ...prev };
        delete next[docId];
        try {
          localStorage.setItem(INSIGHTS_KEY, JSON.stringify(next));
        } catch {
          // Ignore storage errors
        }
        return next;
      });
      await syncWorkspace();
    },
    [syncWorkspace]
  );

  const deleteSession = useCallback(
    async (sessionId) => {
      if (sessionId) {
        await deleteChatSessionApi(sessionId);
      }
      await syncWorkspace();
    },
    [syncWorkspace]
  );

  const markAllNotificationsRead = useCallback(() => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  const stats = useMemo(
    () => ({
      totalDocuments: serverStats.total_documents ?? documents.length,
      indexedChunks: serverStats.indexed_chunks ?? 0,
      researchSessions: serverStats.research_sessions ?? sessions.length,
      researchQuestions: serverStats.research_questions ?? 0,
      questionsAnswered: serverStats.questions_answered ?? 0,
    }),
    [serverStats, documents.length, sessions.length]
  );

  const value = {
    theme,
    toggleTheme,
    documents,
    activities,
    sessions,
    insightsCache,
    setInsightResult,
    systemStatus,
    notifications,
    markAllNotificationsRead,
    globalSearch,
    setGlobalSearch,
    backendStatus,
    refreshBackendStatus,
    loadingWorkspace,
    syncWorkspace,
    uploadDocuments,
    removeDocument,
    deleteSession,
    stats,
  };

  return <KnowlixContext.Provider value={value}>{children}</KnowlixContext.Provider>;
}

export function useKnowlix() {
  const ctx = useContext(KnowlixContext);
  if (!ctx) {
    throw new Error('useKnowlix must be used inside KnowlixProvider');
  }
  return ctx;
}
