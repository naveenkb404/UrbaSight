import { apiFetchJson } from './httpClient';

// Notice: No browser storage (sessionStorage/localStorage) is used for JWT tokens.
// Authentication persists via server-managed HttpOnly cookies + double-submit CSRF.
export function getStoredToken() {
  return null;
}

export function setStoredToken() {
  // Intentionally no-op: browser session tokens are managed solely via HttpOnly cookies.
}

export function loginRequest(email, password) {
  return apiFetchJson('/api/v1/auth/login', {
    method: 'POST',
    body: { email, password },
  });
}

export function registerCitizenRequest(fullName, email, password) {
  return apiFetchJson('/api/v1/auth/register', {
    method: 'POST',
    body: { full_name: fullName, email, password },
  });
}

export function fetchCurrentUserRequest(token = null) {
  return apiFetchJson('/api/v1/auth/me', {
    method: 'GET',
    token,
  });
}

export function logoutRequest(token = null) {
  return apiFetchJson('/api/v1/auth/logout', {
    method: 'POST',
    token,
  });
}

export function logoutAllSessionsRequest(token = null) {
  return apiFetchJson('/api/v1/auth/logout-all', {
    method: 'POST',
    token,
  });
}

export function fetchMySessionsRequest(token = null) {
  return apiFetchJson('/api/v1/auth/sessions', {
    method: 'GET',
    token,
  });
}

export function revokeSessionRequest(sessionId, token = null) {
  return apiFetchJson(`/api/v1/auth/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE',
    token,
  });
}

export function listUsersRequest(token = null) {
  return apiFetchJson('/api/v1/auth/users', {
    method: 'GET',
    token,
  });
}

export function createOfficialAccountRequest(token, payload) {
  return apiFetchJson('/api/v1/auth/official-accounts', {
    method: 'POST',
    token,
    body: payload,
  });
}

export function updateUserStatusRequest(token, userId, payload) {
  return apiFetchJson(`/api/v1/auth/users/${userId}/status`, {
    method: 'PATCH',
    token,
    body: payload,
  });
}
