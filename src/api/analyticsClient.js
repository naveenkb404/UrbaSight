const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://127.0.0.1:8000';

async function analyticsRequest(path, token) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'GET',
    headers,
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

export function fetchProjectPulseSummary(token) {
  return analyticsRequest('/api/v1/project-pulse/summary', token);
}

export function fetchProjectPulseById(token, projectId) {
  return analyticsRequest(`/api/v1/project-pulse/projects/${projectId}`, token);
}

export function fetchFairCostSummary(token) {
  return analyticsRequest('/api/v1/fair-cost/summary', token);
}

export function fetchFairCostById(token, projectId) {
  return analyticsRequest(`/api/v1/fair-cost/projects/${projectId}`, token);
}

export function fetchPublicProjectPulse(projectId) {
  return analyticsRequest(`/api/v1/project-pulse/public/projects/${encodeURIComponent(projectId)}`, null);
}

export function fetchPublicFairCost(projectId) {
  return analyticsRequest(`/api/v1/fair-cost/public/projects/${encodeURIComponent(projectId)}`, null);
}

function toQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
  });
  const s = qs.toString();
  return s ? `?${s}` : '';
}

export function fetchGeoTemporalSummary(token, params = {}) {
  return analyticsRequest(`/api/v1/geotemporal/summary${toQuery(params)}`, token);
}

export function fetchGeoTemporalDistribution(token, params = {}) {
  return analyticsRequest(`/api/v1/geotemporal/distribution${toQuery(params)}`, token);
}

export function fetchPublicGeoDistribution(params = {}) {
  return analyticsRequest(`/api/v1/geotemporal/public/distribution${toQuery(params)}`, null);
}

export function fetchGeoTemporalClusters(token, params = {}) {
  return analyticsRequest(`/api/v1/geotemporal/clusters${toQuery(params)}`, token);
}

export function fetchGeoTemporalSpatialRisks(token, params = {}) {
  return analyticsRequest(`/api/v1/geotemporal/spatial-risks${toQuery(params)}`, token);
}

export function fetchGeoTemporalTemporalTrends(token, params = {}) {
  return analyticsRequest(`/api/v1/geotemporal/temporal-trends${toQuery(params)}`, token);
}

export function fetchGeoTemporalRegionalComparison(token, params = {}) {
  return analyticsRequest(`/api/v1/geotemporal/regional-comparison${toQuery(params)}`, token);
}

export function fetchProjectGeoTemporal(token, projectId, params = {}) {
  return analyticsRequest(`/api/v1/geotemporal/projects/${projectId}${toQuery(params)}`, token);
}

// Phase 8 — NetworkGuard AI
export function fetchNetworkGuardSummary(token, params = {}) {
  return analyticsRequest(`/api/v1/network-guard/summary${toQuery(params)}`, token);
}

export function fetchNetworkGuardGraph(token, params = {}) {
  return analyticsRequest(`/api/v1/network-guard/network${toQuery(params)}`, token);
}

export function fetchNetworkGuardContractors(token, params = {}) {
  return analyticsRequest(`/api/v1/network-guard/contractors${toQuery(params)}`, token);
}

export function fetchNetworkGuardContractorDetail(token, contractorId) {
  return analyticsRequest(`/api/v1/network-guard/contractors/${contractorId}`, token);
}

export function fetchNetworkGuardAuthorities(token, params = {}) {
  return analyticsRequest(`/api/v1/network-guard/authorities${toQuery(params)}`, token);
}

export function fetchNetworkGuardRelationships(token, params = {}) {
  return analyticsRequest(`/api/v1/network-guard/relationships${toQuery(params)}`, token);
}

export function fetchNetworkGuardFindings(token, params = {}) {
  return analyticsRequest(`/api/v1/network-guard/findings${toQuery(params)}`, token);
}

export function fetchProjectNetworkGuard(token, projectId, params = {}) {
  return analyticsRequest(`/api/v1/network-guard/projects/${projectId}${toQuery(params)}`, token);
}

// Phase 8 — TerraVerify AI
export function fetchPublicTerraLocationSummary() {
  return analyticsRequest('/api/v1/terra-verify/public/location-summary', null);
}

export function fetchTerraVerifySummary(token, params = {}) {
  return analyticsRequest(`/api/v1/terra-verify/summary${toQuery(params)}`, token);
}

export function fetchProjectTerraVerify(token, projectId, params = {}) {
  return analyticsRequest(`/api/v1/terra-verify/projects/${projectId}${toQuery(params)}`, token);
}

export function fetchTerraLocationConsistency(token, params = {}) {
  return analyticsRequest(`/api/v1/terra-verify/location-consistency${toQuery(params)}`, token);
}

export function fetchTerraGeographicAnomalies(token, params = {}) {
  return analyticsRequest(`/api/v1/terra-verify/geographic-anomalies${toQuery(params)}`, token);
}

export function fetchTerraTerrainAnalysis(token, params = {}) {
  return analyticsRequest(`/api/v1/terra-verify/terrain-analysis${toQuery(params)}`, token);
}

export function fetchTerraFindings(token, params = {}) {
  return analyticsRequest(`/api/v1/terra-verify/findings${toQuery(params)}`, token);
}

export function fetchTerraDataSources(token) {
  return analyticsRequest('/api/v1/terra-verify/data-sources', token);
}
