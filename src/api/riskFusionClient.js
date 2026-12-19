const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://127.0.0.1:8000';

async function phase9Request(path, token, { method = 'GET', body = null } = {}) {
  const headers = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (body !== null) {
    headers['Content-Type'] = 'application/json';
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    body: body !== null ? JSON.stringify(body) : undefined,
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

function toQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
  });
  const s = qs.toString();
  return s ? `?${s}` : '';
}

// Risk Fusion Engine endpoints
export function fetchRiskFusionSummary(token) {
  return phase9Request('/api/v1/risk-fusion/summary', token);
}

export function fetchRiskFusionPortfolio(token, params = {}) {
  return phase9Request(`/api/v1/risk-fusion/portfolio${toQuery(params)}`, token);
}

export function fetchProjectRiskFusion(token, projectId) {
  return phase9Request(`/api/v1/risk-fusion/projects/${projectId}`, token);
}

export function refreshProjectRiskFusion(token, projectId) {
  return phase9Request(`/api/v1/risk-fusion/projects/${projectId}/refresh`, token, {
    method: 'POST',
  });
}

export function fetchProjectRiskHistory(token, projectId) {
  return phase9Request(`/api/v1/risk-fusion/projects/${projectId}/history`, token);
}

export function fetchRiskDimensionsConfig(token) {
  return phase9Request('/api/v1/risk-fusion/dimensions', token);
}

export function fetchRiskCorrelations(token, params = {}) {
  return phase9Request(`/api/v1/risk-fusion/correlations${toQuery(params)}`, token);
}

// ExplainAudit AI endpoints
export function fetchExplainAuditDossier(token, projectId) {
  return phase9Request(`/api/v1/explain-audit/projects/${projectId}`, token);
}

export function fetchExplainAuditExplanation(token, projectId) {
  return phase9Request(`/api/v1/explain-audit/projects/${projectId}/explanation`, token);
}

export function fetchExplainAuditRecommendations(token, projectId) {
  return phase9Request(`/api/v1/explain-audit/projects/${projectId}/recommendations`, token);
}

export function fetchExplainAuditTimeline(token, projectId) {
  return phase9Request(`/api/v1/explain-audit/projects/${projectId}/timeline`, token);
}

export function fetchExplainAuditReviews(token, projectId) {
  return phase9Request(`/api/v1/explain-audit/projects/${projectId}/reviews`, token);
}

export function createExplainAuditReview(token, projectId, payload) {
  return phase9Request(`/api/v1/explain-audit/projects/${projectId}/reviews`, token, {
    method: 'POST',
    body: payload,
  });
}

export function updateExplainAuditReview(token, reviewId, payload) {
  return phase9Request(`/api/v1/explain-audit/reviews/${reviewId}`, token, {
    method: 'PATCH',
    body: payload,
  });
}
