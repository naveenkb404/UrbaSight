const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://127.0.0.1:8000';

async function citizenRequest(path, { token, method = 'GET', body } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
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

export function fetchCitizenDashboard(token) {
  return citizenRequest('/api/v1/citizen/dashboard', { token });
}

export function fetchCitizenPreferences(token) {
  return citizenRequest('/api/v1/citizen/preferences', { token });
}

export function updateCitizenPreferences(token, payload) {
  return citizenRequest('/api/v1/citizen/preferences', {
    token,
    method: 'PUT',
    body: payload,
  });
}

export function fetchCitizenSavedProjects(token) {
  return citizenRequest('/api/v1/citizen/saved-projects', { token });
}

export function saveCitizenProject(token, projectId) {
  return citizenRequest(`/api/v1/citizen/saved-projects/${encodeURIComponent(projectId)}`, {
    token,
    method: 'POST',
  });
}

export function removeCitizenSavedProject(token, projectId) {
  return citizenRequest(`/api/v1/citizen/saved-projects/${encodeURIComponent(projectId)}`, {
    token,
    method: 'DELETE',
  });
}

export function fetchCitizenAlerts(token) {
  return citizenRequest('/api/v1/citizen/alerts', { token });
}

export function markCitizenAlertsRead(token) {
  return citizenRequest('/api/v1/citizen/alerts/mark-read', {
    token,
    method: 'POST',
  });
}
