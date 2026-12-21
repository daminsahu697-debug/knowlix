/**
 * Centralized KNOWLIX API Client (v1)
 *
 * Uses VITE_API_BASE_URL (default http://localhost:8000).
 * Secret API keys never enter frontend code.
 */

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

async function requestJson(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: {
        Accept: 'application/json',
        ...(options.body instanceof FormData
          ? {}
          : { 'Content-Type': 'application/json' }),
        ...(options.headers || {}),
      },
    });
  } catch {
    const err = new Error(
      `Cannot reach the KNOWLIX backend at ${API_BASE_URL}. Ensure FastAPI is running.`
    );
    err.code = 'BACKEND_UNREACHABLE';
    throw err;
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const detail = data?.detail || `Request failed with HTTP ${response.status}`;
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  }

  return data;
}

export async function checkBackendHealth(signal) {
  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 3500);
    const activeSignal = signal || controller.signal;

    const response = await fetch(`${API_BASE_URL}/health`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal: activeSignal,
    });
    clearTimeout(timeoutId);

    if (!response.ok) {
      return {
        reachable: false,
        error: `Backend responded with HTTP ${response.status}`,
      };
    }

    const data = await response.json();
    return { reachable: true, data };
  } catch {
    return {
      reachable: false,
      error: `FastAPI backend is unreachable at ${API_BASE_URL}`,
    };
  }
}

export async function fetchSystemStatus() {
  return requestJson('/api/v1/status');
}

export async function listDocuments() {
  return requestJson('/api/v1/documents');
}

export async function uploadDocumentToApi(file) {
  const formData = new FormData();
  formData.append('file', file);
  return requestJson('/api/v1/documents/upload', {
    method: 'POST',
    body: formData,
  });
}

export async function deleteDocumentFromApi(docId) {
  return requestJson(`/api/v1/documents/${encodeURIComponent(docId)}`, {
    method: 'DELETE',
  });
}

export async function fetchWorkspaceStats() {
  return requestJson('/api/v1/stats');
}

export async function fetchWorkspaceActivity(limit = 15) {
  return requestJson(`/api/v1/activity?limit=${limit}`);
}

export async function fetchChatSessions() {
  return requestJson('/api/v1/conversations');
}

export async function deleteChatSessionApi(sessionId) {
  return requestJson(`/api/v1/conversations/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE',
  });
}

export async function sendChatQuery({
  question,
  documentIds = [],
  sessionId = null,
  topK = null,
}) {
  return requestJson('/api/v1/chat', {
    method: 'POST',
    body: JSON.stringify({
      question,
      document_ids: documentIds,
      conversation_id: sessionId,
      top_k: topK,
    }),
  });
}

export async function semanticSearch({ query, documentIds = null, topK = null }) {
  return requestJson('/api/v1/search', {
    method: 'POST',
    body: JSON.stringify({
      query,
      document_ids: documentIds,
      top_k: topK,
    }),
  });
}

export async function summarizeDocument(documentId) {
  return requestJson('/api/v1/summarize', {
    method: 'POST',
    body: JSON.stringify({ document_id: documentId }),
  });
}

export async function compareDocuments(documentIds) {
  return requestJson('/api/v1/compare', {
    method: 'POST',
    body: JSON.stringify({
      document_ids: documentIds,
    }),
  });
}

export async function generateInsight({ type, documentId, claim = null }) {
  return requestJson('/api/v1/insights', {
    method: 'POST',
    body: JSON.stringify({
      type,
      document_id: documentId,
      claim: claim || null,
    }),
  });
}

export async function fetchEvaluationResults() {
  return requestJson('/api/v1/evaluation/results');
}
