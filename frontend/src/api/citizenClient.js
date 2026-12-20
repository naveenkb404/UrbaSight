import { apiFetchJson } from './httpClient';

export function fetchCitizenDashboard(token = null) {
  return apiFetchJson('/api/v1/citizen/dashboard', { token });
}

export function fetchCitizenPreferences(token = null) {
  return apiFetchJson('/api/v1/citizen/preferences', { token });
}

export function updateCitizenPreferences(token = null, payload) {
  return apiFetchJson('/api/v1/citizen/preferences', {
    token,
    method: 'PUT',
    body: payload,
  });
}

export function fetchCitizenSavedProjects(token = null) {
  return apiFetchJson('/api/v1/citizen/saved-projects', { token });
}

export function saveCitizenProject(token = null, projectId) {
  return apiFetchJson(`/api/v1/citizen/saved-projects/${encodeURIComponent(projectId)}`, {
    token,
    method: 'POST',
  });
}

export function removeCitizenSavedProject(token = null, projectId) {
  return apiFetchJson(`/api/v1/citizen/saved-projects/${encodeURIComponent(projectId)}`, {
    token,
    method: 'DELETE',
  });
}

export function fetchCitizenAlerts(token = null) {
  return apiFetchJson('/api/v1/citizen/alerts', { token });
}

export function markCitizenAlertsRead(token = null) {
  return apiFetchJson('/api/v1/citizen/alerts/mark-read', {
    token,
    method: 'POST',
  });
}
