import { apiFetchJson } from './httpClient';

function phase9Request(path, token = null, { method = 'GET', body = undefined } = {}) {
  return apiFetchJson(path, {
    method,
    token,
    body: body === null ? undefined : body,
  });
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
