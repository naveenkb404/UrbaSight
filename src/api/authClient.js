const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://127.0.0.1:8000';

const AUTH_TOKEN_STORAGE_KEY = 'urbasight_access_token';

export function getStoredToken() {
  try {
    return window.sessionStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token) {
  try {
    if (token) {
      window.sessionStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token);
    } else {
      window.sessionStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in restricted browser contexts
  }
}

async function apiRequest(path, options = {}) {
  const { token, body, headers = {}, ...rest } = options;

  const requestHeaders = {
    'Content-Type': 'application/json',
    ...headers,
  };

  if (token) {
    requestHeaders.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: requestHeaders,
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

export function loginRequest(email, password) {
  return apiRequest('/api/v1/auth/login', {
    method: 'POST',
    body: { email, password },
  });
}

export function registerCitizenRequest(fullName, email, password) {
  return apiRequest('/api/v1/auth/register', {
    method: 'POST',
    body: { full_name: fullName, email, password },
  });
}

export function fetchCurrentUserRequest(token) {
  return apiRequest('/api/v1/auth/me', {
    method: 'GET',
    token,
  });
}

export function logoutRequest(token) {
  return apiRequest('/api/v1/auth/logout', {
    method: 'POST',
    token,
  });
}

export function listUsersRequest(token) {
  return apiRequest('/api/v1/auth/users', {
    method: 'GET',
    token,
  });
}

export function createOfficialAccountRequest(token, payload) {
  return apiRequest('/api/v1/auth/official-accounts', {
    method: 'POST',
    token,
    body: payload,
  });
}

export function updateUserStatusRequest(token, userId, payload) {
  return apiRequest(`/api/v1/auth/users/${userId}/status`, {
    method: 'PATCH',
    token,
    body: payload,
  });
}
