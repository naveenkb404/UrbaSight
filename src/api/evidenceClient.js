const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://127.0.0.1:8000';

async function evidenceJsonRequest(path, token, { method = 'GET', body = null } = {}) {
  const headers = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (body !== null && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    body: body instanceof FormData ? body : body !== null ? JSON.stringify(body) : undefined,
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const message =
      (data && (typeof data.detail === 'string' ? data.detail : data.detail?.[0]?.msg)) ||
      `Request failed (${response.status})`;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return data;
}

export function uploadProjectEvidence(token, projectId, { file, evidenceType, title, notes }) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('evidence_type', evidenceType || 'progress_photo');
  if (title && title.trim()) formData.append('title', title.trim());
  if (notes && notes.trim()) formData.append('notes', notes.trim());

  return evidenceJsonRequest(`/api/v1/evidence/projects/${projectId}/upload`, token, {
    method: 'POST',
    body: formData,
  });
}

export function listProjectEvidence(token, projectId, { page = 1, pageSize = 50 } = {}) {
  return evidenceJsonRequest(
    `/api/v1/evidence/projects/${projectId}?page=${page}&page_size=${pageSize}`,
    token
  );
}

export function fetchEvidenceDetail(token, evidenceId) {
  return evidenceJsonRequest(`/api/v1/evidence/${evidenceId}`, token);
}

export async function fetchEvidenceFileBlobUrl(token, evidenceId) {
  const headers = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const response = await fetch(`${API_BASE_URL}/api/v1/evidence/${evidenceId}/file`, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    let message = `Unable to load file (${response.status})`;
    try {
      const data = await response.json();
      if (data?.detail) {
        message = typeof data.detail === 'string' ? data.detail : message;
      }
    } catch {
      // ignore non-JSON body
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  const blob = await response.blob();
  return {
    url: URL.createObjectURL(blob),
    mimeType: blob.type,
  };
}

export function archiveEvidenceItem(token, evidenceId) {
  return evidenceJsonRequest(`/api/v1/evidence/${evidenceId}`, token, {
    method: 'DELETE',
  });
}

export function submitEvidenceReview(token, evidenceId, { decision, reviewNotes }) {
  return evidenceJsonRequest(`/api/v1/evidence/${evidenceId}/review`, token, {
    method: 'POST',
    body: {
      decision,
      review_notes: reviewNotes,
    },
  });
}

export function fetchEvidenceReviewHistory(token, evidenceId) {
  return evidenceJsonRequest(`/api/v1/evidence/${evidenceId}/review-history`, token);
}

export function analyzeEvidenceItem(token, evidenceId) {
  return evidenceJsonRequest(`/api/v1/vision-verify/evidence/${evidenceId}/analyze`, token, {
    method: 'POST',
  });
}

export function fetchEvidenceAnalysis(token, evidenceId) {
  return evidenceJsonRequest(`/api/v1/vision-verify/evidence/${evidenceId}/analysis`, token);
}

export function fetchProjectVisionSummary(token, projectId) {
  return evidenceJsonRequest(`/api/v1/vision-verify/projects/${projectId}/summary`, token);
}

export function fetchProjectProgressComparison(token, projectId) {
  return evidenceJsonRequest(
    `/api/v1/vision-verify/projects/${projectId}/progress-comparison`,
    token
  );
}
