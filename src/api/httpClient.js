/**
 * Shared HTTP helper supporting same-origin HttpOnly cookie sessions + double-submit CSRF.
 * Falls back to VITE_API_BASE_URL if explicitly configured for cross-origin deployments.
 */

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || '';

const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

export function getCsrfCookie() {
  if (typeof document === 'undefined') return '';
  const pairs = document.cookie ? document.cookie.split('; ') : [];
  for (const pair of pairs) {
    const idx = pair.indexOf('=');
    if (idx > 0 && pair.slice(0, idx) === 'urbasight_csrf') {
      return decodeURIComponent(pair.slice(idx + 1));
    }
  }
  return '';
}

export async function apiFetchJson(
  path,
  { token = null, method = 'GET', body = undefined, headers = {}, ...rest } = {}
) {
  const upperMethod = method.toUpperCase();
  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
  const requestHeaders = { ...headers };

  if (body !== undefined && !isFormData && !requestHeaders['Content-Type']) {
    requestHeaders['Content-Type'] = 'application/json';
  }
  if (token) {
    requestHeaders.Authorization = `Bearer ${token}`;
  }
  if (MUTATING_METHODS.has(upperMethod)) {
    const csrf = getCsrfCookie();
    if (csrf && !requestHeaders['X-CSRF-Token']) {
      requestHeaders['X-CSRF-Token'] = csrf;
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: upperMethod,
    credentials: 'include',
    headers: requestHeaders,
    body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
    ...rest,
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
    error.data = data;
    throw error;
  }

  return data;
}
